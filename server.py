"""GearRadar HTTP server, REST API, and background feed monitor."""

from __future__ import annotations

import json
import mimetypes
import os
import threading
import time
import urllib.parse
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from analysis import run_full_analysis
from db import (
    DEFAULT_DB_PATH,
    clear_all_data,
    get_connection,
    get_settings,
    init_db,
    reset_to_demo_data,
    update_settings,
)
from monitor import (
    build_ebay_sold_url,
    build_platform_links,
    build_tradein_links,
    check_watch_feed,
    parse_ebay_sold_text,
    parse_listing_text,
    record_listing_and_alert,
    summarize_sold_comps,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
DB_LOCK = threading.Lock()


def _rows_to_dicts(rows: list[Any]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


class GearRadarState:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path
        init_db(self.db_path, seed_demo=True)

    def conn(self):
        return get_connection(self.db_path)


def build_dashboard_payload(
    state: GearRadarState,
    sim_monthly_savings: float | None = None,
    sim_private_discount_pct: float = 0.0,
    sim_instant_tradein: bool = False,
) -> dict[str, Any]:
    with DB_LOCK:
        conn = state.conn()
        try:
            settings = get_settings(conn)
            inventory = _rows_to_dicts(
                conn.execute("SELECT * FROM inventory_items ORDER BY id DESC").fetchall()
            )
            wishlist = _rows_to_dicts(
                conn.execute("SELECT * FROM wishlist_items ORDER BY priority ASC, id ASC").fetchall()
            )
            watches = _rows_to_dicts(
                conn.execute("SELECT * FROM watches ORDER BY id DESC").fetchall()
            )
            listings = _rows_to_dicts(
                conn.execute("SELECT * FROM listings ORDER BY first_seen_at DESC").fetchall()
            )
            price_history = _rows_to_dicts(
                conn.execute("SELECT * FROM price_history ORDER BY recorded_at ASC").fetchall()
            )
            alerts = _rows_to_dicts(
                conn.execute("SELECT * FROM alerts ORDER BY created_at DESC LIMIT 40").fetchall()
            )
            sold_comps = _rows_to_dicts(
                conn.execute("SELECT * FROM sold_comps ORDER BY id DESC").fetchall()
            )
        finally:
            conn.close()

    for w in watches:
        w["platform_links"] = build_platform_links(
            w["query"], w.get("min_price"), w.get("max_price")
        )

    analysis = run_full_analysis(
        inventory=inventory,
        wishlist=wishlist,
        listings=listings,
        settings=settings,
        sim_monthly_savings=sim_monthly_savings,
        sim_private_discount_pct=sim_private_discount_pct,
        sim_instant_tradein=sim_instant_tradein,
        sold_comps=sold_comps,
    )

    for inv_item in analysis["inventory"]:
        inv_item["tradein_links"] = build_tradein_links(inv_item["name"])
        inv_item["ebay_sold_url"] = build_ebay_sold_url(inv_item["name"])

    for wish_item in analysis["wishlist"]:
        wish_item["ebay_sold_url"] = build_ebay_sold_url(wish_item["name"])

    return {
        "settings": settings,
        "watches": watches,
        "price_history": price_history,
        "alerts": alerts,
        "sold_comps": sold_comps,
        "unread_alerts": sum(1 for a in alerts if not a["is_read"]),
        **analysis,
    }


def make_handler(state: GearRadarState):
    class RequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Keep console clean

        def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def _serve_static(self, rel_path: str) -> None:
            clean = rel_path.lstrip("/") or "index.html"
            target = (STATIC_DIR / clean).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                target = STATIC_DIR / "index.html"
            content = target.read_bytes()
            ctype, _ = mimetypes.guess_type(str(target))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path == "/api/dashboard":
                sim_savings = (
                    float(qs["sim_monthly_savings"][0])
                    if "sim_monthly_savings" in qs and qs["sim_monthly_savings"][0] != ""
                    else None
                )
                sim_disc = (
                    float(qs["sim_private_discount_pct"][0])
                    if "sim_private_discount_pct" in qs
                    else 0.0
                )
                sim_trade = qs.get("sim_instant_tradein", ["false"])[0].lower() == "true"
                payload = build_dashboard_payload(
                    state,
                    sim_monthly_savings=sim_savings,
                    sim_private_discount_pct=sim_disc,
                    sim_instant_tradein=sim_trade,
                )
                self._send_json(payload)
                return

            if path == "/api/export":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        data = {
                            "exported_at": datetime.now().isoformat(timespec="seconds"),
                            "settings": get_settings(conn),
                            "inventory": _rows_to_dicts(conn.execute("SELECT * FROM inventory_items").fetchall()),
                            "wishlist": _rows_to_dicts(conn.execute("SELECT * FROM wishlist_items").fetchall()),
                            "watches": _rows_to_dicts(conn.execute("SELECT * FROM watches").fetchall()),
                            "listings": _rows_to_dicts(conn.execute("SELECT * FROM listings").fetchall()),
                            "sold_comps": _rows_to_dicts(conn.execute("SELECT * FROM sold_comps").fetchall()),
                            "price_history": _rows_to_dicts(conn.execute("SELECT * FROM price_history").fetchall()),
                        }
                    finally:
                        conn.close()
                self._send_json(data)
                return

            if path == "/api/health":
                self._send_json({"ok": True, "time": datetime.now().isoformat(timespec="seconds")})
                return

            if path.startswith("/api/"):
                self._send_json({"error": "Endpoint nicht gefunden"}, status=HTTPStatus.NOT_FOUND)
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json({"error": f"Ungültiges JSON: {exc}"}, status=HTTPStatus.BAD_REQUEST)
                return

            now_iso = datetime.now().isoformat(timespec="seconds")

            if path == "/api/parse-listing":
                raw_text = str(body.get("text") or "")
                self._send_json(parse_listing_text(raw_text))
                return

            if path == "/api/settings":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        updated = update_settings(conn, body)
                    finally:
                        conn.close()
                self._send_json(updated)
                return

            if path == "/api/demo/clear":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        clear_all_data(conn)
                    finally:
                        conn.close()
                self._send_json({"ok": True})
                return

            if path == "/api/demo/reset":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        reset_to_demo_data(conn)
                    finally:
                        conn.close()
                self._send_json({"ok": True})
                return

            if path == "/api/import":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        clear_all_data(conn)
                        if isinstance(body.get("settings"), dict):
                            update_settings(conn, {**body["settings"], "is_demo": False})
                        for row in body.get("inventory") or []:
                            conn.execute(
                                """
                                INSERT INTO inventory_items (
                                    id, name, brand, category, condition, purchase_price,
                                    estimated_private_price, estimated_tradein_price, sold_price,
                                    selling_channel, status, usage_frequency, is_legacy_model,
                                    expected_days_to_sell, listed_at, sold_at, notes, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    row.get("id"),
                                    row.get("name", "Unbenannt"),
                                    row.get("brand", ""),
                                    row.get("category", "Kamera"),
                                    row.get("condition", "Sehr gut"),
                                    float(row.get("purchase_price") or 0),
                                    float(row.get("estimated_private_price") or 0),
                                    float(row.get("estimated_tradein_price") or 0),
                                    row.get("sold_price"),
                                    row.get("selling_channel", "Unentschieden"),
                                    row.get("status", "geplant"),
                                    row.get("usage_frequency", "selten"),
                                    1 if row.get("is_legacy_model") else 0,
                                    int(row.get("expected_days_to_sell") or 21),
                                    row.get("listed_at"),
                                    row.get("sold_at"),
                                    row.get("notes", ""),
                                    row.get("created_at") or now_iso,
                                ),
                            )
                        for row in body.get("wishlist") or []:
                            linked = row.get("linked_inventory_ids") or []
                            linked_str = linked if isinstance(linked, str) else json.dumps(linked)
                            conn.execute(
                                """
                                INSERT INTO wishlist_items (
                                    id, name, brand, category, priority, target_price, market_avg_price,
                                    new_price, preferred_condition, max_shutter_count, linked_inventory_ids,
                                    status, purchased_price, purchased_at, notes, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    row.get("id"),
                                    row.get("name", "Wunsch-Gear"),
                                    row.get("brand", ""),
                                    row.get("category", "Kamera"),
                                    int(row.get("priority") or 2),
                                    float(row.get("target_price") or 0),
                                    float(row.get("market_avg_price") or 0),
                                    float(row.get("new_price") or 0),
                                    row.get("preferred_condition", "Sehr gut"),
                                    row.get("max_shutter_count"),
                                    linked_str,
                                    row.get("status", "aktiv"),
                                    row.get("purchased_price"),
                                    row.get("purchased_at"),
                                    row.get("notes", ""),
                                    row.get("created_at") or now_iso,
                                ),
                            )
                        for row in body.get("watches") or []:
                            conn.execute(
                                """
                                INSERT INTO watches (
                                    id, wishlist_item_id, query, platform, feed_url, max_price, min_price,
                                    exclude_keywords, active, last_checked_at, last_status, last_message, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    row.get("id"),
                                    row.get("wishlist_item_id"),
                                    row.get("query", ""),
                                    row.get("platform", "Alle"),
                                    row.get("feed_url", ""),
                                    row.get("max_price"),
                                    float(row.get("min_price") or 50),
                                    row.get("exclude_keywords", ""),
                                    1 if row.get("active", 1) else 0,
                                    row.get("last_checked_at"),
                                    row.get("last_status", "neu"),
                                    row.get("last_message", ""),
                                    row.get("created_at") or now_iso,
                                ),
                            )
                        for row in body.get("listings") or []:
                            conn.execute(
                                """
                                INSERT INTO listings (
                                    id, watch_id, wishlist_item_id, title, platform, seller_type,
                                    price, shipping, condition, shutter_count, location, url,
                                    external_id, status, is_alert, notes, first_seen_at, last_seen_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    row.get("id"),
                                    row.get("watch_id"),
                                    row.get("wishlist_item_id"),
                                    row.get("title", "Angebot"),
                                    row.get("platform", "Kleinanzeigen"),
                                    row.get("seller_type", "Privat"),
                                    float(row.get("price") or 0),
                                    float(row.get("shipping") or 0),
                                    row.get("condition", "Sehr gut"),
                                    row.get("shutter_count"),
                                    row.get("location", ""),
                                    row.get("url", ""),
                                    row.get("external_id", ""),
                                    row.get("status", "neu"),
                                    1 if row.get("is_alert") else 0,
                                    row.get("notes", ""),
                                    row.get("first_seen_at") or now_iso,
                                    row.get("last_seen_at") or now_iso,
                                ),
                            )
                        for row in body.get("sold_comps") or []:
                            conn.execute(
                                """
                                INSERT INTO sold_comps (
                                    id, target_type, target_id, query, title, sold_price,
                                    shipping, sold_date, url, source, included, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    row.get("id"),
                                    row.get("target_type", "wishlist"),
                                    row.get("target_id"),
                                    row.get("query", ""),
                                    row.get("title", ""),
                                    float(row.get("sold_price") or 0),
                                    float(row.get("shipping") or 0),
                                    row.get("sold_date", ""),
                                    row.get("url", ""),
                                    row.get("source", "eBay Verkauft"),
                                    1 if row.get("included", 1) else 0,
                                    row.get("created_at") or now_iso,
                                ),
                            )
                        conn.commit()
                    finally:
                        conn.close()
                self._send_json({"ok": True})
                return

            if path == "/api/inventory":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        status = body.get("status") or "geplant"
                        listed_at = now_iso if status == "inseriert" else body.get("listed_at")
                        sold_at = now_iso if status == "verkauft" else body.get("sold_at")
                        cur = conn.execute(
                            """
                            INSERT INTO inventory_items (
                                name, brand, category, condition, purchase_price,
                                estimated_private_price, estimated_tradein_price, sold_price,
                                selling_channel, status, usage_frequency, is_legacy_model,
                                expected_days_to_sell, listed_at, sold_at, notes, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                body.get("name", "Unbenannt"),
                                body.get("brand", ""),
                                body.get("category", "Kamera"),
                                body.get("condition", "Sehr gut"),
                                float(body.get("purchase_price") or 0),
                                float(body.get("estimated_private_price") or 0),
                                float(body.get("estimated_tradein_price") or 0),
                                float(body["sold_price"]) if body.get("sold_price") not in (None, "") else None,
                                body.get("selling_channel", "Unentschieden"),
                                status,
                                body.get("usage_frequency", "selten"),
                                1 if body.get("is_legacy_model") else 0,
                                int(body.get("expected_days_to_sell") or 21),
                                listed_at,
                                sold_at,
                                body.get("notes", ""),
                                now_iso,
                            ),
                        )
                        new_id = cur.lastrowid
                        conn.commit()
                    finally:
                        conn.close()
                self._send_json({"id": new_id}, status=HTTPStatus.CREATED)
                return

            if path == "/api/wishlist":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        linked = body.get("linked_inventory_ids") or []
                        if not isinstance(linked, list):
                            linked = []
                        cur = conn.execute(
                            """
                            INSERT INTO wishlist_items (
                                name, brand, category, priority, target_price, market_avg_price,
                                new_price, preferred_condition, max_shutter_count, linked_inventory_ids,
                                status, notes, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                body.get("name", "Wunsch-Gear"),
                                body.get("brand", ""),
                                body.get("category", "Kamera"),
                                int(body.get("priority") or 2),
                                float(body.get("target_price") or 0),
                                float(body.get("market_avg_price") or 0),
                                float(body.get("new_price") or 0),
                                body.get("preferred_condition", "Sehr gut"),
                                int(body["max_shutter_count"])
                                if body.get("max_shutter_count") not in (None, "")
                                else None,
                                json.dumps([int(x) for x in linked]),
                                body.get("status", "aktiv"),
                                body.get("notes", ""),
                                now_iso,
                            ),
                        )
                        new_id = cur.lastrowid
                        if body.get("auto_create_watch", True):
                            conn.execute(
                                """
                                INSERT INTO watches (
                                    wishlist_item_id, query, platform, max_price, min_price,
                                    active, last_status, last_message, created_at
                                ) VALUES (?, ?, 'Alle', ?, ?, 1, 'neu', 'Automatisch aus Wunschliste erstellt', ?)
                                """,
                                (
                                    new_id,
                                    body.get("name", ""),
                                    float(body.get("target_price") or 0) * 1.05,
                                    max(50.0, float(body.get("target_price") or 0) * 0.5),
                                    now_iso,
                                ),
                            )
                        conn.commit()
                    finally:
                        conn.close()
                self._send_json({"id": new_id}, status=HTTPStatus.CREATED)
                return

            if path == "/api/watches":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        cur = conn.execute(
                            """
                            INSERT INTO watches (
                                wishlist_item_id, query, platform, feed_url, max_price, min_price,
                                exclude_keywords, active, last_status, last_message, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'neu', 'Bereit zur Prüfung', ?)
                            """,
                            (
                                int(body["wishlist_item_id"])
                                if body.get("wishlist_item_id") not in (None, "")
                                else None,
                                body.get("query", "").strip(),
                                body.get("platform", "Alle"),
                                body.get("feed_url", "").strip(),
                                float(body["max_price"])
                                if body.get("max_price") not in (None, "")
                                else None,
                                float(body.get("min_price") or 50),
                                body.get("exclude_keywords", "defekt, bastler, ovp, karton"),
                                1 if body.get("active", True) else 0,
                                now_iso,
                            ),
                        )
                        new_id = cur.lastrowid
                        conn.commit()
                    finally:
                        conn.close()
                self._send_json({"id": new_id}, status=HTTPStatus.CREATED)
                return

            if path.startswith("/api/watches/") and path.endswith("/check"):
                watch_id = int(path.split("/")[3])
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        res = check_watch_feed(conn, watch_id)
                    finally:
                        conn.close()
                self._send_json(res)
                return

            if path == "/api/watches/check-all":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        active_watches = conn.execute(
                            "SELECT id FROM watches WHERE active = 1"
                        ).fetchall()
                        results = [check_watch_feed(conn, int(w["id"])) for w in active_watches]
                    finally:
                        conn.close()
                self._send_json({"checked": len(results), "results": results})
                return

            if path == "/api/listings":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        listing_id, created = record_listing_and_alert(conn, body)
                    finally:
                        conn.close()
                self._send_json({"id": listing_id, "created": created}, status=HTTPStatus.CREATED)
                return

            if path == "/api/ebay-sold/import":
                query = str(body.get("query") or "").strip() or "eBay Verkauft Import"
                target_type = body.get("target_type") or "wishlist"
                target_id = int(body["target_id"]) if body.get("target_id") not in (None, "") else None
                min_price = float(body["min_price"]) if body.get("min_price") not in (None, "") else None
                excludes = str(body.get("exclude_keywords") or "")
                replace_existing = bool(body.get("replace_existing", False))

                parsed_items = parse_ebay_sold_text(
                    str(body.get("text") or ""),
                    min_price=min_price,
                    exclude_keywords=excludes,
                )

                with DB_LOCK:
                    conn = state.conn()
                    try:
                        if replace_existing and target_id is not None and parsed_items:
                            conn.execute(
                                "DELETE FROM sold_comps WHERE target_type = ? AND target_id = ?",
                                (target_type, target_id),
                            )
                        for it in parsed_items:
                            conn.execute(
                                """
                                INSERT INTO sold_comps (
                                    target_type, target_id, query, title, sold_price,
                                    shipping, sold_date, url, source, included, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'eBay Verkauft', 1, ?)
                                """,
                                (
                                    target_type,
                                    target_id,
                                    query,
                                    it["title"],
                                    it["sold_price"],
                                    it.get("shipping", 0.0),
                                    it.get("sold_date", ""),
                                    it.get("url", ""),
                                    now_iso,
                                ),
                            )
                        conn.commit()
                    finally:
                        conn.close()
                stats = summarize_sold_comps(parsed_items)
                self._send_json({"ok": True, "count": len(parsed_items), "stats": stats, "items": parsed_items})
                return

            if path == "/api/alerts/read-all":
                with DB_LOCK:
                    conn = state.conn()
                    try:
                        conn.execute("UPDATE alerts SET is_read = 1")
                        conn.commit()
                    finally:
                        conn.close()
                self._send_json({"ok": True})
                return

            self._send_json({"error": "Endpoint nicht gefunden"}, status=HTTPStatus.NOT_FOUND)

        def do_PUT(self) -> None:  # noqa: N802
            self._handle_update()

        def do_PATCH(self) -> None:  # noqa: N802
            self._handle_update()

        def _handle_update(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) != 3 or parts[0] != "api" or not parts[2].isdigit():
                self._send_json({"error": "Ungültiger Pfad"}, status=HTTPStatus.BAD_REQUEST)
                return

            resource, item_id = parts[1], int(parts[2])
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            now_iso = datetime.now().isoformat(timespec="seconds")

            with DB_LOCK:
                conn = state.conn()
                try:
                    if resource == "inventory":
                        existing = conn.execute(
                            "SELECT * FROM inventory_items WHERE id = ?", (item_id,)
                        ).fetchone()
                        if not existing:
                            self._send_json({"error": "Nicht gefunden"}, status=HTTPStatus.NOT_FOUND)
                            return
                        new_status = body.get("status", existing["status"])
                        listed_at = existing["listed_at"]
                        sold_at = existing["sold_at"]
                        if new_status == "inseriert" and not listed_at:
                            listed_at = now_iso
                        if new_status == "verkauft" and not sold_at:
                            sold_at = now_iso
                        sold_price = (
                            float(body["sold_price"])
                            if body.get("sold_price") not in (None, "")
                            else existing["sold_price"]
                        )
                        conn.execute(
                            """
                            UPDATE inventory_items
                            SET name = ?, brand = ?, category = ?, condition = ?,
                                purchase_price = ?, estimated_private_price = ?,
                                estimated_tradein_price = ?, sold_price = ?,
                                selling_channel = ?, status = ?, usage_frequency = ?,
                                is_legacy_model = ?, expected_days_to_sell = ?,
                                listed_at = ?, sold_at = ?, notes = ?
                            WHERE id = ?
                            """,
                            (
                                body.get("name", existing["name"]),
                                body.get("brand", existing["brand"]),
                                body.get("category", existing["category"]),
                                body.get("condition", existing["condition"]),
                                float(body.get("purchase_price", existing["purchase_price"]) or 0),
                                float(body.get("estimated_private_price", existing["estimated_private_price"]) or 0),
                                float(body.get("estimated_tradein_price", existing["estimated_tradein_price"]) or 0),
                                sold_price,
                                body.get("selling_channel", existing["selling_channel"]),
                                new_status,
                                body.get("usage_frequency", existing["usage_frequency"]),
                                1 if body.get("is_legacy_model", existing["is_legacy_model"]) else 0,
                                int(body.get("expected_days_to_sell", existing["expected_days_to_sell"]) or 21),
                                listed_at,
                                sold_at,
                                body.get("notes", existing["notes"]),
                                item_id,
                            ),
                        )
                        if body.get("add_to_budget") and new_status == "verkauft" and sold_price:
                            settings = get_settings(conn)
                            update_settings(
                                conn,
                                {"current_budget": round(float(settings["current_budget"]) + sold_price, 2)},
                            )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    if resource == "wishlist":
                        existing = conn.execute(
                            "SELECT * FROM wishlist_items WHERE id = ?", (item_id,)
                        ).fetchone()
                        if not existing:
                            self._send_json({"error": "Nicht gefunden"}, status=HTTPStatus.NOT_FOUND)
                            return
                        linked = body.get("linked_inventory_ids")
                        linked_str = (
                            json.dumps([int(x) for x in linked])
                            if isinstance(linked, list)
                            else existing["linked_inventory_ids"]
                        )
                        new_status = body.get("status", existing["status"])
                        purchased_price = (
                            float(body["purchased_price"])
                            if body.get("purchased_price") not in (None, "")
                            else existing["purchased_price"]
                        )
                        purchased_at = existing["purchased_at"]
                        if new_status == "gekauft" and not purchased_at:
                            purchased_at = now_iso
                        conn.execute(
                            """
                            UPDATE wishlist_items
                            SET name = ?, brand = ?, category = ?, priority = ?,
                                target_price = ?, market_avg_price = ?, new_price = ?,
                                preferred_condition = ?, max_shutter_count = ?,
                                linked_inventory_ids = ?, status = ?,
                                purchased_price = ?, purchased_at = ?, notes = ?
                            WHERE id = ?
                            """,
                            (
                                body.get("name", existing["name"]),
                                body.get("brand", existing["brand"]),
                                body.get("category", existing["category"]),
                                int(body.get("priority", existing["priority"]) or 2),
                                float(body.get("target_price", existing["target_price"]) or 0),
                                float(body.get("market_avg_price", existing["market_avg_price"]) or 0),
                                float(body.get("new_price", existing["new_price"]) or 0),
                                body.get("preferred_condition", existing["preferred_condition"]),
                                int(body["max_shutter_count"])
                                if body.get("max_shutter_count") not in (None, "")
                                else (
                                    None
                                    if "max_shutter_count" in body
                                    else existing["max_shutter_count"]
                                ),
                                linked_str,
                                new_status,
                                purchased_price,
                                purchased_at,
                                body.get("notes", existing["notes"]),
                                item_id,
                            ),
                        )
                        if body.get("deduct_from_budget") and new_status == "gekauft" and purchased_price:
                            settings = get_settings(conn)
                            update_settings(
                                conn,
                                {
                                    "current_budget": round(
                                        max(0.0, float(settings["current_budget"]) - purchased_price), 2
                                    )
                                },
                            )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    if resource == "watches":
                        existing = conn.execute("SELECT * FROM watches WHERE id = ?", (item_id,)).fetchone()
                        if not existing:
                            self._send_json({"error": "Nicht gefunden"}, status=HTTPStatus.NOT_FOUND)
                            return
                        conn.execute(
                            """
                            UPDATE watches
                            SET wishlist_item_id = ?, query = ?, platform = ?, feed_url = ?,
                                max_price = ?, min_price = ?, exclude_keywords = ?, active = ?
                            WHERE id = ?
                            """,
                            (
                                int(body["wishlist_item_id"])
                                if body.get("wishlist_item_id") not in (None, "")
                                else (
                                    None
                                    if "wishlist_item_id" in body
                                    else existing["wishlist_item_id"]
                                ),
                                body.get("query", existing["query"]),
                                body.get("platform", existing["platform"]),
                                body.get("feed_url", existing["feed_url"]),
                                float(body["max_price"])
                                if body.get("max_price") not in (None, "")
                                else existing["max_price"],
                                float(body.get("min_price", existing["min_price"]) or 0),
                                body.get("exclude_keywords", existing["exclude_keywords"]),
                                1 if body.get("active", existing["active"]) else 0,
                                item_id,
                            ),
                        )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    if resource == "listings":
                        existing = conn.execute("SELECT * FROM listings WHERE id = ?", (item_id,)).fetchone()
                        if not existing:
                            self._send_json({"error": "Nicht gefunden"}, status=HTTPStatus.NOT_FOUND)
                            return
                        new_price = float(body.get("price", existing["price"]) or 0)
                        old_price = float(existing["price"])
                        conn.execute(
                            """
                            UPDATE listings
                            SET title = ?, platform = ?, seller_type = ?, price = ?,
                                shipping = ?, condition = ?, shutter_count = ?,
                                location = ?, url = ?, status = ?, notes = ?, last_seen_at = ?
                            WHERE id = ?
                            """,
                            (
                                body.get("title", existing["title"]),
                                body.get("platform", existing["platform"]),
                                body.get("seller_type", existing["seller_type"]),
                                new_price,
                                float(body.get("shipping", existing["shipping"]) or 0),
                                body.get("condition", existing["condition"]),
                                int(body["shutter_count"])
                                if body.get("shutter_count") not in (None, "")
                                else existing["shutter_count"],
                                body.get("location", existing["location"]),
                                body.get("url", existing["url"]),
                                body.get("status", existing["status"]),
                                body.get("notes", existing["notes"]),
                                now_iso,
                                item_id,
                            ),
                        )
                        if abs(new_price - old_price) >= 1.0:
                            conn.execute(
                                """
                                INSERT INTO price_history (listing_id, wishlist_item_id, watch_id, price, source, recorded_at)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    item_id,
                                    existing["wishlist_item_id"],
                                    existing["watch_id"],
                                    new_price,
                                    body.get("platform", existing["platform"]),
                                    now_iso,
                                ),
                            )
                            if new_price < old_price:
                                conn.execute(
                                    """
                                    INSERT INTO alerts (type, title, message, related_id, is_read, created_at)
                                    VALUES ('price_drop', ?, ?, ?, 0, ?)
                                    """,
                                    (
                                        f"Preissturz (-{old_price - new_price:.0f} €): {existing['title']}",
                                        f"Preis aktualisiert von {old_price:.0f} € auf {new_price:.0f} €.",
                                        item_id,
                                        now_iso,
                                    ),
                                )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    if resource == "alerts":
                        conn.execute(
                            "UPDATE alerts SET is_read = ? WHERE id = ?",
                            (1 if body.get("is_read", True) else 0, item_id),
                        )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    if resource == "sold-comps":
                        conn.execute(
                            "UPDATE sold_comps SET included = ? WHERE id = ?",
                            (1 if body.get("included", True) else 0, item_id),
                        )
                        conn.commit()
                        self._send_json({"ok": True})
                        return

                    self._send_json({"error": "Unbekannte Ressource"}, status=HTTPStatus.NOT_FOUND)
                finally:
                    conn.close()

        def do_DELETE(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) != 3 or parts[0] != "api" or not parts[2].isdigit():
                self._send_json({"error": "Ungültiger Pfad"}, status=HTTPStatus.BAD_REQUEST)
                return
            resource, item_id = parts[1], int(parts[2])
            table_map = {
                "inventory": "inventory_items",
                "wishlist": "wishlist_items",
                "watches": "watches",
                "listings": "listings",
                "alerts": "alerts",
                "sold-comps": "sold_comps",
            }
            table = table_map.get(resource)
            if not table:
                self._send_json({"error": "Unbekannte Ressource"}, status=HTTPStatus.NOT_FOUND)
                return

            with DB_LOCK:
                conn = state.conn()
                try:
                    conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))
                    conn.commit()
                finally:
                    conn.close()
            self._send_json({"ok": True})

    return RequestHandler


def _background_monitor_loop(state: GearRadarState, stop_event: threading.Event) -> None:
    while not stop_event.is_set():
        interval_min = 30
        try:
            with DB_LOCK:
                conn = state.conn()
                try:
                    settings = get_settings(conn)
                    interval_min = max(5, int(settings.get("monitor_interval_min", 30)))
                    watches = conn.execute(
                        "SELECT id, feed_url FROM watches WHERE active = 1 AND COALESCE(feed_url, '') != ''"
                    ).fetchall()
                    for w in watches:
                        check_watch_feed(conn, int(w["id"]))
                finally:
                    conn.close()
        except Exception:
            pass
        stop_event.wait(interval_min * 60)


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    state = GearRadarState()
    stop_event = threading.Event()
    monitor_thread = threading.Thread(
        target=_background_monitor_loop, args=(state, stop_event), daemon=True
    )
    monitor_thread.start()

    server = ThreadingHTTPServer((host, port), make_handler(state))
    print(f"GearRadar läuft auf http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("GEARRADAR_PORT", "8765"))
    host = os.environ.get("GEARRADAR_HOST", "127.0.0.1")
    run_server(host=host, port=port)
