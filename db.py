"""SQLite database initialization, schema, and seed data for GearRadar."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "gearradar.db"
DEFAULT_SAVE_PATH = Path(__file__).resolve().parent / "static" / "default-save.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "current_budget": 0.0,
    "monthly_savings": 100.0,
    "safety_buffer": 0.0,
    "private_fee_pct": 0.0,
    "private_price_realization": 1.0,
    "warranty_risk_premium_pct": 10.0,
    "monitor_interval_min": 30,
    "is_demo": False,
}


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | str | None = None, seed_demo: bool = True) -> Path:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    conn = get_connection(path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Kamera',
                condition TEXT NOT NULL DEFAULT 'Sehr gut',
                purchase_price REAL DEFAULT 0,
                estimated_private_price REAL NOT NULL DEFAULT 0,
                estimated_tradein_price REAL NOT NULL DEFAULT 0,
                sold_price REAL,
                selling_channel TEXT NOT NULL DEFAULT 'Unentschieden',
                status TEXT NOT NULL DEFAULT 'geplant',
                usage_frequency TEXT NOT NULL DEFAULT 'selten',
                is_legacy_model INTEGER NOT NULL DEFAULT 0,
                expected_days_to_sell INTEGER NOT NULL DEFAULT 21,
                listed_at TEXT,
                sold_at TEXT,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS wishlist_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Kamera',
                priority INTEGER NOT NULL DEFAULT 2,
                target_price REAL NOT NULL DEFAULT 0,
                market_avg_price REAL NOT NULL DEFAULT 0,
                new_price REAL DEFAULT 0,
                preferred_condition TEXT NOT NULL DEFAULT 'Sehr gut',
                max_shutter_count INTEGER,
                financing_months INTEGER NOT NULL DEFAULT 0,
                dealer_price REAL NOT NULL DEFAULT 0,
                linked_inventory_ids TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'aktiv',
                purchased_price REAL,
                purchased_at TEXT,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS watches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                wishlist_item_id INTEGER REFERENCES wishlist_items(id) ON DELETE SET NULL,
                query TEXT NOT NULL,
                platform TEXT NOT NULL DEFAULT 'Alle',
                feed_url TEXT DEFAULT '',
                max_price REAL,
                min_price REAL DEFAULT 50,
                exclude_keywords TEXT DEFAULT 'defekt, bastler, ovp, karton, ersatzteil',
                active INTEGER NOT NULL DEFAULT 1,
                last_checked_at TEXT,
                last_status TEXT DEFAULT 'neu',
                last_message TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                watch_id INTEGER REFERENCES watches(id) ON DELETE SET NULL,
                wishlist_item_id INTEGER REFERENCES wishlist_items(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                platform TEXT NOT NULL DEFAULT 'Kleinanzeigen',
                seller_type TEXT NOT NULL DEFAULT 'Privat',
                price REAL NOT NULL,
                shipping REAL NOT NULL DEFAULT 0,
                condition TEXT DEFAULT 'Sehr gut',
                shutter_count INTEGER,
                location TEXT DEFAULT '',
                url TEXT DEFAULT '',
                external_id TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'neu',
                is_alert INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER REFERENCES listings(id) ON DELETE CASCADE,
                wishlist_item_id INTEGER REFERENCES wishlist_items(id) ON DELETE CASCADE,
                watch_id INTEGER REFERENCES watches(id) ON DELETE CASCADE,
                price REAL NOT NULL,
                source TEXT DEFAULT '',
                recorded_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                related_id INTEGER,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sold_comps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_type TEXT NOT NULL DEFAULT 'wishlist',
                target_id INTEGER,
                query TEXT NOT NULL,
                title TEXT NOT NULL,
                sold_price REAL NOT NULL,
                shipping REAL NOT NULL DEFAULT 0,
                sold_date TEXT DEFAULT '',
                url TEXT DEFAULT '',
                source TEXT NOT NULL DEFAULT 'eBay Verkauft',
                included INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            """
        )

        wish_cols = {r["name"] for r in conn.execute("PRAGMA table_info(wishlist_items)").fetchall()}
        if "financing_months" not in wish_cols:
            conn.execute("ALTER TABLE wishlist_items ADD COLUMN financing_months INTEGER NOT NULL DEFAULT 0")
        if "dealer_price" not in wish_cols:
            conn.execute("ALTER TABLE wishlist_items ADD COLUMN dealer_price REAL NOT NULL DEFAULT 0")

        conn.execute(
            "DELETE FROM settings WHERE key IN ('ebay_fetch_mode', 'serpapi_api_key')"
        )
        for key, val in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(val)),
            )

        if seed_demo:
            count_inv = conn.execute("SELECT COUNT(*) FROM inventory_items").fetchone()[0]
            count_wish = conn.execute("SELECT COUNT(*) FROM wishlist_items").fetchone()[0]
            if count_inv == 0 and count_wish == 0:
                _seed_demo_data(conn)

        conn.commit()
    finally:
        conn.close()
    return path


def import_state(conn: sqlite3.Connection, body: dict[str, Any]) -> None:
    """Replace current database contents with a backup JSON dict."""
    now_iso = datetime.now().isoformat(timespec="seconds")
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
                new_price, preferred_condition, max_shutter_count, financing_months,
                dealer_price, linked_inventory_ids, status, purchased_price, purchased_at,
                notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                int(row.get("financing_months") or 0),
                float(row.get("dealer_price") or 0),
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
    for row in body.get("price_history") or []:
        conn.execute(
            """
            INSERT INTO price_history (
                id, listing_id, wishlist_item_id, watch_id, price, source, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row.get("id"),
                row.get("listing_id"),
                row.get("wishlist_item_id"),
                row.get("watch_id"),
                float(row.get("price") or 0),
                row.get("source", ""),
                row.get("recorded_at") or now_iso,
            ),
        )
    for row in body.get("alerts") or []:
        conn.execute(
            """
            INSERT INTO alerts (
                id, type, title, message, related_id, is_read, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row.get("id"),
                row.get("type", "info"),
                row.get("title", ""),
                row.get("message", ""),
                row.get("related_id"),
                1 if row.get("is_read") else 0,
                row.get("created_at") or now_iso,
            ),
        )
    conn.commit()


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    if DEFAULT_SAVE_PATH.exists():
        data = json.loads(DEFAULT_SAVE_PATH.read_text(encoding="utf-8"))
        import_state(conn, data)


def get_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    result = dict(DEFAULT_SETTINGS)
    for row in rows:
        if row["key"] not in DEFAULT_SETTINGS:
            continue
        try:
            result[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError:
            result[row["key"]] = row["value"]
    return result


def update_settings(conn: sqlite3.Connection, updates: dict[str, Any]) -> dict[str, Any]:
    current = get_settings(conn)
    for key, val in updates.items():
        if key in DEFAULT_SETTINGS:
            current[key] = val
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(val)),
            )
    conn.commit()
    return current


def clear_all_data(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM alerts;
        DELETE FROM sold_comps;
        DELETE FROM price_history;
        DELETE FROM listings;
        DELETE FROM watches;
        DELETE FROM wishlist_items;
        DELETE FROM inventory_items;
        """
    )
    update_settings(conn, {"is_demo": False, "current_budget": 0.0})
    conn.commit()


def reset_to_demo_data(conn: sqlite3.Connection) -> None:
    clear_all_data(conn)
    for key, val in DEFAULT_SETTINGS.items():
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, json.dumps(val)),
        )
    _seed_demo_data(conn)
    conn.commit()
