"""Used-market monitoring, feed polling, search-link builder, and quick-paste parser."""

from __future__ import annotations

import json
import re
import sqlite3
import statistics
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any


def build_platform_links(
    query: str,
    min_price: float | None = None,
    max_price: float | None = None,
) -> list[dict[str, str]]:
    q_enc = urllib.parse.quote_plus(query.strip())
    q_slug = urllib.parse.quote(query.strip().lower().replace(" ", "-"))
    min_p = int(min_price) if min_price else ""
    max_p = int(max_price) if max_price else ""

    ka_price_part = f"preis:{min_p}:{max_p}/" if (min_p or max_p) else ""
    ka_url = f"https://www.kleinanzeigen.de/s-foto/{ka_price_part}{q_slug}/k0c245"

    ebay_params = {
        "_nkw": query.strip(),
        "LH_ItemCondition": "3000",  # Gebraucht
        "_sop": "10",  # Neueste zuerst
    }
    if min_p:
        ebay_params["_udlo"] = str(min_p)
    if max_p:
        ebay_params["_udhi"] = str(max_p)
    ebay_url = "https://www.ebay.de/sch/i.html?" + urllib.parse.urlencode(ebay_params)

    ebay_sold_params = {
        "_nkw": query.strip(),
        "LH_ItemCondition": "3000",
        "LH_Sold": "1",
        "LH_Complete": "1",
    }
    ebay_sold_url = "https://www.ebay.de/sch/i.html?" + urllib.parse.urlencode(ebay_sold_params)

    mpb_url = f"https://www.mpb.com/de-de/suchen?q={q_enc}"
    calumet_url = f"https://www.calumetphoto.de/search?q={q_enc}"
    dslr_url = f"https://www.google.com/search?q={urllib.parse.quote_plus('site:dslr-forum.de ' + query.strip())}"

    return [
        {"platform": "Kleinanzeigen", "label": "Kleinanzeigen (Foto)", "url": ka_url},
        {"platform": "MPB", "label": "MPB DE (12 Mon. Garantie)", "url": mpb_url},
        {"platform": "eBay.de", "label": "eBay.de Gebraucht (Neu)", "url": ebay_url},
        {"platform": "eBay Verkauft", "label": "eBay Verkauft (Marktwert)", "url": ebay_sold_url},
        {"platform": "Calumet", "label": "Calumet Gebraucht", "url": calumet_url},
        {"platform": "DSLR-Forum", "label": "DSLR-Forum Biete", "url": dslr_url},
    ]


def build_tradein_links(query: str) -> list[dict[str, str]]:
    """Build quick quote-check links for German camera buyback portals."""
    q_enc = urllib.parse.quote_plus(query.strip())
    return [
        {"portal": "MPB", "label": "MPB Ankauf ↗", "url": f"https://www.mpb.com/de-de/suchen?q={q_enc}"},
        {"portal": "Calumet", "label": "Calumet Ankauf ↗", "url": f"https://www.calumetphoto.de/ankauf"},
        {"portal": "Rebuy", "label": "Rebuy Ankauf ↗", "url": f"https://www.rebuy.de/verkaufen/suche?q={q_enc}"},
    ]


def _parse_german_number(raw: str) -> float | None:
    cleaned = raw.strip().replace(" ", "")
    # Handle 1.540,50 or 1.540 or 1540,- or 1540,00
    cleaned = cleaned.replace(",-", "").replace(".-", "")
    if "." in cleaned and "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "." in cleaned:
        # e.g. 1.540 -> thousand separator if 3 digits after dot
        parts = cleaned.split(".")
        if len(parts[-1]) == 3 and len(parts[0]) >= 1:
            cleaned = "".join(parts)
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_price_from_text(text: str) -> float | None:
    patterns = [
        r"(?:VB\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?|\d+(?:,\d{1,2}|,-)?)\s*(?:€|EUR|Euro)",
        r"(?:€|EUR)\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?|\d+(?:,\d{1,2}|,-)?)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = _parse_german_number(m.group(1))
            if val is not None and val > 0:
                return round(val, 2)
    return None


def extract_shutter_count(text: str) -> int | None:
    m = re.search(
        r"(\d{1,3}(?:[.,]\d{3})*|\d+)\s*(k)?\s*(?:Auslösungen|Ausloesungen|Klicks|Clicks|Shutter(?:\s*Count)?|Bilder)",
        text,
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    raw_num = m.group(1).replace(".", "").replace(",", "")
    try:
        val = int(raw_num)
        if m.group(2) and m.group(2).lower() == "k":
            val *= 1000
        return val
    except ValueError:
        return None


def parse_listing_text(raw_text: str) -> dict[str, Any]:
    """Parse pasted listing text or URL into structured fields."""
    text = raw_text.strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    url_match = re.search(r"https?://[^\s<>\"']+", text)
    url = url_match.group(0) if url_match else ""

    lower = text.lower()
    platform = "Sonstige"
    if "kleinanzeigen" in lower:
        platform = "Kleinanzeigen"
    elif "mpb.com" in lower or "mpb" in lower:
        platform = "MPB"
    elif "ebay." in lower:
        platform = "eBay.de"
    elif "calumet" in lower:
        platform = "Calumet"
    elif "dslr-forum" in lower:
        platform = "DSLR-Forum"

    seller_type = "Privat"
    if platform in ("MPB", "Calumet") or any(
        kw in lower for kw in ("händler", "gewährleistung", "garantie vom händler", "mwst", "rebuy")
    ):
        seller_type = "Händler"

    condition = "Sehr gut"
    if any(kw in lower for kw in ("wie neu", "ausgezeichnet", "neuwertig", "mint", "ovp unbenutzt")):
        condition = "Wie neu"
    elif any(kw in lower for kw in ("stark gebraucht", "deutliche spuren", "abgenutzt")):
        condition = "Stark gebraucht"
    elif re.search(r"\bgut\b", lower) and "sehr gut" not in lower:
        condition = "Gut"

    price = extract_price_from_text(text) or 0.0
    shutter_count = extract_shutter_count(text)

    shipping = 0.0
    ship_match = re.search(
        r"(?:\+|zzgl\.?|versand[:\s]*)\s*(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:€|eur)",
        lower,
    )
    if ship_match and "inkl" not in lower:
        shipping = _parse_german_number(ship_match.group(1)) or 0.0

    # Pick first non-URL line as title
    title = "Gebraucht-Angebot"
    for ln in lines:
        if not ln.startswith("http"):
            title = ln[:140]
            break

    return {
        "title": title,
        "platform": platform,
        "seller_type": seller_type,
        "price": price,
        "shipping": round(shipping, 2),
        "condition": condition,
        "shutter_count": shutter_count,
        "url": url,
    }


def record_listing_and_alert(
    conn: sqlite3.Connection,
    data: dict[str, Any],
    now: datetime | None = None,
) -> tuple[int, bool]:
    """Insert or update a listing, log price history, and emit alerts on deals or price drops."""
    now = now or datetime.now()
    iso_now = now.isoformat(timespec="seconds")

    title = (data.get("title") or "Angebot").strip()
    platform = data.get("platform") or "Kleinanzeigen"
    seller_type = data.get("seller_type") or ("Händler" if platform in ("MPB", "Calumet") else "Privat")
    price = float(data.get("price") or 0.0)
    shipping = float(data.get("shipping") or 0.0)
    condition = data.get("condition") or "Sehr gut"
    shutter_count = data.get("shutter_count")
    location = data.get("location") or ""
    url = data.get("url") or ""
    external_id = data.get("external_id") or ""
    watch_id = data.get("watch_id")
    wishlist_item_id = data.get("wishlist_item_id")
    notes = data.get("notes") or ""
    status = data.get("status") or "neu"

    existing = None
    if external_id:
        existing = conn.execute(
            "SELECT * FROM listings WHERE external_id = ? AND platform = ?",
            (external_id, platform),
        ).fetchone()
    elif url and watch_id:
        existing = conn.execute(
            "SELECT * FROM listings WHERE url = ? AND watch_id = ?",
            (url, watch_id),
        ).fetchone()

    target_price = None
    if wishlist_item_id:
        w_row = conn.execute(
            "SELECT target_price FROM wishlist_items WHERE id = ?", (wishlist_item_id,)
        ).fetchone()
        if w_row:
            target_price = float(w_row["target_price"])
    elif watch_id:
        wt_row = conn.execute(
            "SELECT max_price, wishlist_item_id FROM watches WHERE id = ?", (watch_id,)
        ).fetchone()
        if wt_row:
            if not wishlist_item_id and wt_row["wishlist_item_id"]:
                wishlist_item_id = wt_row["wishlist_item_id"]
            if wt_row["max_price"]:
                target_price = float(wt_row["max_price"])

    total_cost = price + shipping
    is_alert = 1 if (target_price and total_cost <= target_price) else 0
    created_new = False

    if existing:
        old_price = float(existing["price"])
        listing_id = int(existing["id"])
        conn.execute(
            """
            UPDATE listings
            SET price = ?, shipping = ?, title = ?, condition = ?,
                shutter_count = COALESCE(?, shutter_count),
                last_seen_at = ?, is_alert = MAX(is_alert, ?)
            WHERE id = ?
            """,
            (price, shipping, title, condition, shutter_count, iso_now, is_alert, listing_id),
        )
        if abs(price - old_price) >= 1.0:
            conn.execute(
                """
                INSERT INTO price_history (listing_id, wishlist_item_id, watch_id, price, source, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (listing_id, wishlist_item_id, watch_id, price, platform, iso_now),
            )
            if price < old_price:
                drop = old_price - price
                conn.execute(
                    """
                    INSERT INTO alerts (type, title, message, related_id, is_read, created_at)
                    VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (
                        "price_drop",
                        f"Preissturz (-{drop:.0f} €): {title}",
                        f"Auf {platform} von {old_price:.0f} € auf {price:.0f} € gesunken.",
                        listing_id,
                        iso_now,
                    ),
                )
    else:
        created_new = True
        cur = conn.execute(
            """
            INSERT INTO listings (
                watch_id, wishlist_item_id, title, platform, seller_type,
                price, shipping, condition, shutter_count, location, url,
                external_id, status, is_alert, notes, first_seen_at, last_seen_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                watch_id,
                wishlist_item_id,
                title,
                platform,
                seller_type,
                price,
                shipping,
                condition,
                shutter_count,
                location,
                url,
                external_id,
                status,
                is_alert,
                notes,
                iso_now,
                iso_now,
            ),
        )
        listing_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO price_history (listing_id, wishlist_item_id, watch_id, price, source, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (listing_id, wishlist_item_id, watch_id, price, platform, iso_now),
        )
        if is_alert:
            conn.execute(
                """
                INSERT INTO alerts (type, title, message, related_id, is_read, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (
                    "new_deal",
                    f"Zielpreis-Treffer: {title} ({total_cost:.0f} €)",
                    f"Neues Angebot auf {platform} innerhalb deines Zielpreises ({target_price:.0f} €).",
                    listing_id,
                    iso_now,
                ),
            )

    conn.commit()
    return listing_id, created_new


def _matches_watch_filters(
    title: str,
    price: float | None,
    min_price: float | None,
    max_price: float | None,
    exclude_keywords: str,
) -> bool:
    if price is None or price <= 0:
        return False
    if min_price and price < float(min_price):
        return False
    if max_price and price > float(max_price) * 1.25:
        # Keep slightly above max_price for market average & negotiation analysis, discard extreme outliers
        return False
    lower = title.lower()
    for kw in (exclude_keywords or "").split(","):
        k = kw.strip().lower()
        if k and k in lower:
            return False
    return True


def parse_feed_payload(
    raw_bytes: bytes,
    content_type: str,
    watch: dict[str, Any],
) -> list[dict[str, Any]]:
    """Parse RSS, Atom, or JSON feeds into candidate listing dicts."""
    text = raw_bytes.decode("utf-8", errors="replace").strip()
    results: list[dict[str, Any]] = []

    min_p = watch.get("min_price")
    max_p = watch.get("max_price")
    excludes = watch.get("exclude_keywords") or ""
    default_platform = watch.get("platform") if watch.get("platform") != "Alle" else "RSS/Feed"

    # 1. JSON feed / API
    if "json" in content_type.lower() or text.startswith("{") or text.startswith("["):
        try:
            payload = json.loads(text)
            items = payload if isinstance(payload, list) else payload.get("items") or payload.get("results") or []
            for item in items:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or item.get("name") or "").strip()
                raw_price = item.get("price")
                price = float(raw_price) if isinstance(raw_price, (int, float)) else extract_price_from_text(
                    f"{title} {item.get('description', '')} {raw_price or ''}"
                )
                if not _matches_watch_filters(title, price, min_p, max_p, excludes):
                    continue
                results.append(
                    {
                        "title": title[:160],
                        "price": price,
                        "shipping": float(item.get("shipping") or 0),
                        "url": str(item.get("url") or item.get("link") or ""),
                        "external_id": str(item.get("id") or item.get("guid") or item.get("url") or title[:80]),
                        "platform": str(item.get("platform") or default_platform),
                        "seller_type": str(item.get("seller_type") or "Privat"),
                        "condition": str(item.get("condition") or "Sehr gut"),
                        "shutter_count": item.get("shutter_count") or extract_shutter_count(title),
                    }
                )
            return results
        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    # 2. RSS / Atom XML
    if "<rss" in text.lower() or "<feed" in text.lower() or text.startswith("<?xml"):
        try:
            root = ET.fromstring(text)
            # RSS <item>
            for node in root.findall(".//item"):
                title = (node.findtext("title") or "").strip()
                desc = (node.findtext("description") or "").strip()
                link = (node.findtext("link") or "").strip()
                guid = (node.findtext("guid") or link or title[:80]).strip()
                price = extract_price_from_text(f"{title} {desc}")
                if not _matches_watch_filters(title, price, min_p, max_p, excludes):
                    continue
                results.append(
                    {
                        "title": title[:160],
                        "price": price,
                        "shipping": 0.0,
                        "url": link,
                        "external_id": guid,
                        "platform": default_platform,
                        "seller_type": "Händler" if default_platform in ("MPB", "Calumet") else "Privat",
                        "condition": "Sehr gut",
                        "shutter_count": extract_shutter_count(f"{title} {desc}"),
                    }
                )
            # Atom <entry>
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for node in root.findall(".//atom:entry", ns) + root.findall(".//entry"):
                title = (node.findtext("atom:title", namespaces=ns) or node.findtext("title") or "").strip()
                summary = (node.findtext("atom:summary", namespaces=ns) or node.findtext("summary") or "").strip()
                link_el = node.find("atom:link", ns) or node.find("link")
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                guid = (node.findtext("atom:id", namespaces=ns) or node.findtext("id") or link or title[:80]).strip()
                price = extract_price_from_text(f"{title} {summary}")
                if not _matches_watch_filters(title, price, min_p, max_p, excludes):
                    continue
                results.append(
                    {
                        "title": title[:160],
                        "price": price,
                        "shipping": 0.0,
                        "url": link,
                        "external_id": guid,
                        "platform": default_platform,
                        "seller_type": "Privat",
                        "condition": "Sehr gut",
                        "shutter_count": extract_shutter_count(f"{title} {summary}"),
                    }
                )
            return results
        except ET.ParseError:
            pass

    return results


def check_watch_feed(conn: sqlite3.Connection, watch_id: int) -> dict[str, Any]:
    """Run an HTTP check for a watch that has a feed_url configured. Never bypasses bot gates."""
    row = conn.execute("SELECT * FROM watches WHERE id = ?", (watch_id,)).fetchone()
    if not row:
        return {"ok": False, "status": "error", "message": "Suchprofil nicht gefunden."}

    watch = dict(row)
    iso_now = datetime.now().isoformat(timespec="seconds")
    feed_url = (watch.get("feed_url") or "").strip()

    if not feed_url:
        msg = "Keine automatische Feed-URL hinterlegt — nutze 1-Klick-Suchlinks oder Quick-Import."
        conn.execute(
            "UPDATE watches SET last_checked_at = ?, last_status = 'manual', last_message = ? WHERE id = ?",
            (iso_now, msg, watch_id),
        )
        conn.commit()
        return {"ok": True, "status": "manual", "message": msg, "new_count": 0}

    req = urllib.request.Request(
        feed_url,
        headers={
            "User-Agent": "GearRadar/1.0 (Personal Camera Market Monitor)",
            "Accept": "application/rss+xml, application/atom+xml, application/json, text/xml, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            ctype = resp.headers.get("Content-Type", "")
            raw = resp.read(2 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        status = "blocked" if exc.code in (401, 403, 429) else "error"
        msg = (
            f"Plattform hat automatischen Abruf blockiert (HTTP {exc.code}). Bitte 1-Klick-Suchlink öffnen."
            if status == "blocked"
            else f"HTTP-Fehler {exc.code} beim Abruf."
        )
        conn.execute(
            "UPDATE watches SET last_checked_at = ?, last_status = ?, last_message = ? WHERE id = ?",
            (iso_now, status, msg, watch_id),
        )
        conn.commit()
        return {"ok": False, "status": status, "message": msg, "new_count": 0}
    except Exception as exc:  # network/offline/timeout
        msg = f"Abruf nicht möglich ({type(exc).__name__}: {str(exc)[:100]})."
        conn.execute(
            "UPDATE watches SET last_checked_at = ?, last_status = 'error', last_message = ? WHERE id = ?",
            (iso_now, msg, watch_id),
        )
        conn.commit()
        return {"ok": False, "status": "error", "message": msg, "new_count": 0}

    candidates = parse_feed_payload(raw, ctype, watch)
    new_count = 0
    for cand in candidates:
        cand["watch_id"] = watch_id
        cand["wishlist_item_id"] = watch.get("wishlist_item_id")
        _, created = record_listing_and_alert(conn, cand)
        if created:
            new_count += 1

    msg = f"{len(candidates)} passende Angebote geprüft, {new_count} neu erfasst."
    conn.execute(
        "UPDATE watches SET last_checked_at = ?, last_status = 'ok', last_message = ? WHERE id = ?",
        (iso_now, msg, watch_id),
    )
    conn.commit()
    return {"ok": True, "status": "ok", "message": msg, "new_count": new_count, "total_matched": len(candidates)}


DEFAULT_SOLD_EXCLUDES = "defekt, bastler, leerkarton, nur karton, nur ovp, ovp leer, ersatzteil, anleitung, dummy, kaputt"


def build_ebay_sold_url(
    query: str,
    min_price: float | None = None,
    max_price: float | None = None,
) -> str:
    params = {
        "_nkw": query.strip(),
        "LH_ItemCondition": "3000",
        "LH_Sold": "1",
        "LH_Complete": "1",
        "_sop": "13",  # Zuletzt verkauft zuerst
        "_ipg": "60",  # Genug Ergebnisse für die letzten 50 Verkäufe
    }
    if min_price:
        params["_udlo"] = str(int(min_price))
    if max_price:
        params["_udhi"] = str(int(max_price))
    return "https://www.ebay.de/sch/i.html?" + urllib.parse.urlencode(params)


def _is_excluded_sold_title(title: str, exclude_keywords: str) -> bool:
    lower = title.lower()
    if not lower or "shop on ebay" in lower or "ergebnis" == lower:
        return True
    for kw in (exclude_keywords or DEFAULT_SOLD_EXCLUDES).split(","):
        k = kw.strip().lower()
        if k and k in lower:
            return True
    return False


def parse_ebay_sold_text(
    raw_text: str,
    min_price: float | None = None,
    exclude_keywords: str = DEFAULT_SOLD_EXCLUDES,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Parse copied text from eBay.de 'Verkauft' search results or simple price lines."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    items: list[dict[str, Any]] = []
    current_date = ""
    pending_title = ""

    noise_prefixes = (
        "verkauft",
        "beendet",
        "sofort-kaufen",
        "preisvorschlag",
        "gewerblich",
        "privat",
        "aus ",
        "lieferung",
        "abholung",
        "wird in neuem fenster",
        "neues angebot",
        "inkl.",
        "zzgl.",
        "+ eur",
        "+eur",
        "kostenloser versand",
        "gratis",
        "gebote",
    )

    for ln in lines:
        low = ln.lower()
        date_m = re.search(r"(?:Verkauft|Beendet)\s+([0-9]{1,2}\.\s*[A-Za-zäöüÄÖÜ]+\.?\s*[0-9]{4})", ln, re.IGNORECASE)
        if date_m:
            current_date = date_m.group(1)
            continue

        # Check if this line is a shipping line for the previous item
        if items and (low.startswith("+") or "versand" in low or "kostenloser versand" in low):
            if "kostenlos" not in low:
                sh = extract_price_from_text(ln)
                if sh and sh < 80:
                    items[-1]["shipping"] = sh
            continue

        price = extract_price_from_text(ln)
        if price is not None and not low.startswith("+"):
            # Could be price-only line ("EUR 1.040,00") or "Title 1.040 €"
            stripped_title = re.sub(
                r"(?:EUR|€|Euro)?\s*\d{1,3}(?:\.\d{3})*(?:,\d{1,2}|,-)?\s*(?:EUR|€|Euro)?",
                "",
                ln,
                flags=re.IGNORECASE,
            ).strip(" -·|")
            title = stripped_title if len(stripped_title) >= 5 else pending_title
            if title and not _is_excluded_sold_title(title, exclude_keywords):
                if not min_price or price >= float(min_price):
                    items.append(
                        {
                            "title": title[:160],
                            "sold_price": price,
                            "shipping": 0.0,
                            "sold_date": current_date,
                            "url": "",
                            "source": "eBay Verkauft",
                        }
                    )
            pending_title = ""
            continue

        if not any(low.startswith(p) for p in noise_prefixes) and len(ln) >= 6:
            pending_title = ln

    return items[:limit]


def summarize_sold_comps(comps: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute count, mean, median, min, max for included sold comparables."""
    prices = [float(c["sold_price"]) for c in comps if c.get("included", 1) and float(c.get("sold_price") or 0) > 0]
    if not prices:
        return {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}
    return {
        "count": len(prices),
        "mean": round(statistics.mean(prices), 2),
        "median": round(statistics.median(prices), 2),
        "min": round(min(prices), 2),
        "max": round(max(prices), 2),
    }


REBUY_GRADE_MAP: dict[str, str] = {
    "A1": "Wie neu",
    "A2": "Sehr gut",
    "A3": "Gut",
    "A4": "Stark gebraucht",
}

_REBUY_NON_GEAR_KEYWORDS = (
    "kamerabuch",
    "handbuch",
    "bedienungsanleitung",
    "gegenlichtblende",
    "objektivdeckel",
    "displayschutz",
    "schutzfolie",
    "tragegurt",
    "kameratasche",
    "ladegerät",
    "akku",
    "fernbedienung",
    "stativschelle",
)

_MOUNT_FAMILIES: dict[str, tuple[str, ...]] = {
    "fujifilm": ("fujifilm", "fuji x", "x-mount", "x mount", "xf ", "xf-anschluss"),
    "sony": ("sony", "e-mount", "e mount", "fe ", "fe-mount"),
    "canon": ("canon", "rf-mount", "rf mount", "ef-mount", "ef mount", "ef-s", "ef-m"),
    "nikon": ("nikon", "z-mount", "z mount", "f-mount", "f mount"),
    "leica_l": ("l-mount", "l mount", "panasonic s", "sigma fp"),
    "mft": ("micro four thirds", "mft", "olympus", "om system"),
}


def normalize_rebuy_query(query: str) -> str:
    """Normalize shorthand camera gear names for cleaner Rebuy search matches."""
    s = str(query or "").replace("–", "-").replace("—", "-")
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\bxt(\d+)\b", r"X-T\1", s, flags=re.IGNORECASE)
    s = re.sub(r"\bxs(\d+)\b", r"X-S\1", s, flags=re.IGNORECASE)
    s = re.sub(r"\bfuji\b", "Fujifilm", s, flags=re.IGNORECASE)
    s = re.sub(r"(?i)\bxf(\d)", r"XF \1", s)
    s = re.sub(r"(?i)(\d+(?:\.\d+)?)\s*mm\s*f/?(\d+(?:\.\d+)?)", r"\1mm F\2", s)
    return re.sub(r"\s+", " ", s).strip()


def _detect_mounts(text: str) -> set[str]:
    low = f" {str(text or '').lower()} "
    found: set[str] = set()
    for mount, markers in _MOUNT_FAMILIES.items():
        if any(m in low for m in markers):
            found.add(mount)
    return found


def extract_rebuy_docs(html: str) -> list[dict[str, Any]]:
    """Extract searchResponse.products.docs list from a Rebuy search HTML page."""
    marker = '"searchResponse":'
    idx = html.find(marker)
    if idx == -1:
        return []
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(html[idx + len(marker) :].lstrip())
    except (json.JSONDecodeError, ValueError):
        return []
    docs = (obj or {}).get("products", {}).get("docs", [])
    return docs if isinstance(docs, list) else []


def match_rebuy_doc(
    raw_query: str,
    docs: list[dict[str, Any]],
    price_field: str = "purchasePrice",
) -> dict[str, Any] | None:
    """Find the best matching Rebuy product doc while rejecting mount mismatches and accessories."""
    if not docs:
        return None
    norm_q = re.sub(r"(\d)\s*mm\b", r"\1mm", normalize_rebuy_query(raw_query).lower())
    raw_low = str(raw_query or "").lower().replace("–", "-").replace("—", "-")
    query_mounts = _detect_mounts(raw_low)
    stop_tokens = {"fujifilm", "fujinon", "sigma", "sony", "canon", "nikon", "tamron", "mount", "mm", "wr", "art", "dc", "dg"}
    q_tokens = [
        t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", norm_q)
        if len(t) >= 2 and t not in stop_tokens and not re.fullmatch(r"f\d+(?:\.\d+)?", t)
    ]
    wants_silver = "silber" in raw_low or "silver" in raw_low
    wants_gen2 = bool(re.search(r"\b(?:ii|mark\s*2|g2)\b", raw_low))

    best_doc: dict[str, Any] | None = None
    best_score = -1.0

    for doc in docs:
        if not isinstance(doc, dict):
            continue
        title = str(doc.get("name") or "").strip()
        if not title:
            continue
        t_low = re.sub(r"(\d)\s*mm\b", r"\1mm", title.lower().replace("–", "-").replace("—", "-"))

        if any(kw in t_low for kw in _REBUY_NON_GEAR_KEYWORDS) and not any(kw in raw_low for kw in _REBUY_NON_GEAR_KEYWORDS):
            continue

        doc_mounts = _detect_mounts(t_low)
        if query_mounts and doc_mounts and not (query_mounts & doc_mounts):
            continue

        missing_core = [t for t in q_tokens if t not in t_low and t.replace("-", "") not in t_low.replace("-", "")]
        if missing_core:
            continue

        score = 100.0
        if query_mounts and (query_mounts & doc_mounts):
            score += 20.0
        elif not query_mounts and "sony" in doc_mounts:
            score += 10.0
        has_gen2 = bool(re.search(r"\b(?:ii|mark\s*2|g2)\b", t_low))
        if has_gen2 != wants_gen2:
            score -= 30.0
        if "schwarz" in t_low and not wants_silver:
            score += 5.0
        elif "silber" in t_low and wants_silver:
            score += 5.0

        variants = doc.get("variants") or []
        has_price = any((v.get(price_field) or 0) > 0 for v in variants if isinstance(v, dict))
        if not has_price:
            continue

        if score > best_score:
            best_score = score
            best_doc = doc

    return best_doc


def fetch_rebuy_tradein(query: str, timeout: int = 10) -> dict[str, Any] | None:
    """Scrape real Rebuy purchase prices per condition (A1-A4) for a gear query."""
    search_q = normalize_rebuy_query(query)
    if not search_q:
        return None
    url = f"https://www.rebuy.de/verkaufen/suche?query={urllib.parse.quote(search_q)}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    docs = extract_rebuy_docs(html)
    doc = match_rebuy_doc(query, docs)
    if not doc:
        return None

    conditions: dict[str, float] = {}
    sell_prices: dict[str, float] = {}
    for var in doc.get("variants") or []:
        if not isinstance(var, dict):
            continue
        cond = REBUY_GRADE_MAP.get(str(var.get("label") or "").upper())
        if not cond:
            continue
        buy_cents = float(var.get("purchasePrice") or 0)
        sell_cents = float(var.get("price") or 0)
        if buy_cents > 0:
            conditions[cond] = round(buy_cents / 100.0, 2)
        if sell_cents > 0:
            sell_prices[cond] = round(sell_cents / 100.0, 2)

    if not conditions:
        return None

    return {
        "name": query,
        "search_query": search_q,
        "matched_title": str(doc.get("name") or "").strip(),
        "portal": "Rebuy",
        "url": url,
        "conditions": conditions,
        "sell_prices": sell_prices,
    }


def _fetch_html(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def normalize_calumet_query(query: str) -> str:
    """Normalize shorthand camera names (e.g. Sony Alpha 7 S3 -> Sony A7S III) for Calumet search."""
    s = str(query or "").replace("–", "-").replace("—", "-")
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"(?i)\balpha\s*7\s*s\s*3\b|\ba7s\s*3\b", "A7S III", s)
    s = re.sub(r"(?i)\balpha\s*7\s*s\s*2\b|\ba7s\s*2\b", "A7S II", s)
    s = re.sub(r"(?i)\balpha\s*7\s*r\s*5\b|\ba7r\s*5\b", "A7R V", s)
    s = re.sub(r"(?i)\balpha\s*7\s*r\s*4\b|\ba7r\s*4\b", "A7R IV", s)
    s = re.sub(r"(?i)\balpha\s*7\s*m?4\b|\ba7\s*4\b", "A7 IV", s)
    s = re.sub(r"(?i)\balpha\s*7\s*m?3\b|\ba7\s*3\b", "A7 III", s)
    s = re.sub(r"\bxt(\d+)\b", r"X-T\1", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip()


def extract_calumet_items(html: str) -> list[dict[str, Any]]:
    """Parse schema.org ItemList JSON-LD blocks from a Calumet search page."""
    items: list[dict[str, Any]] = []
    for block in re.findall(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.DOTALL):
        try:
            data = json.loads(block)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("@type") != "ItemList":
            continue
        for el in data.get("itemListElement") or []:
            it = (el or {}).get("item") if isinstance(el, dict) else None
            if not isinstance(it, dict):
                continue
            offers = it.get("offers") or {}
            try:
                price = round(float(offers.get("price") or 0), 2)
            except (TypeError, ValueError):
                price = 0.0
            raw_url = str(it.get("url") or "")
            full_url = f"https://www.calumet.de{raw_url}" if raw_url.startswith("/") else raw_url
            name = str(it.get("name") or "").strip()
            avail = str(offers.get("availability") or "")
            is_used = "gebraucht" in name.lower() or "/gebraucht" in raw_url.lower()
            if name and price > 0:
                items.append(
                    {
                        "name": name,
                        "url": full_url,
                        "price": price,
                        "in_stock": "InStock" in avail or not avail,
                        "is_used": is_used,
                    }
                )
    return items


def _calumet_canonical(text: str) -> str:
    s = str(text or "").lower().replace("–", "-").replace("—", "-")
    s = re.sub(r"\balpha\s*7\s*s\s*(?:iii|3)\b|\ba7s\s*(?:iii|3)\b", "a7s iii", s)
    s = re.sub(r"\balpha\s*7\s*r\s*(?:v|5)\b|\ba7r\s*(?:v|5)\b", "a7r v", s)
    s = re.sub(r"\balpha\s*7\s*r\s*(?:iv|4)\b|\ba7r\s*(?:iv|4)\b", "a7r iv", s)
    s = re.sub(r"\balpha\s*7\s*(?:iv|m4|4)\b|\ba7\s*(?:iv|4)\b", "a7 iv", s)
    s = re.sub(r"\balpha\s*7\s*(?:iii|m3|3)\b|\ba7\s*(?:iii|3)\b", "a7 iii", s)
    return s


def match_calumet_offers(raw_query: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    """Select best matching Calumet used and new offers for a wishlist gear query."""
    q_can = _calumet_canonical(raw_query)
    query_mounts = _detect_mounts(q_can)
    wants_gen2 = bool(re.search(r"\b(?:ii|mark\s*2|g2)\b", q_can))
    stop_tokens = {"sony", "fujifilm", "canon", "nikon", "sigma", "tamron", "mount", "mm", "art", "dg", "dn", "wr", "gebraucht"}
    q_tokens = [
        t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", q_can)
        if len(t) >= 2 and t not in stop_tokens and not re.fullmatch(r"f\d+(?:\.\d+)?", t)
    ]

    used_candidates: list[tuple[float, dict[str, Any]]] = []
    new_candidates: list[tuple[float, dict[str, Any]]] = []

    for it in items:
        t_can = _calumet_canonical(it.get("name") or "")
        if any(kw in t_can for kw in _REBUY_NON_GEAR_KEYWORDS) and not any(kw in q_can for kw in _REBUY_NON_GEAR_KEYWORDS):
            continue
        if any(acc in t_can for acc in ("rig", "cage", "tilta", "smallrig", "kit mit")) and "rig" not in q_can and "cage" not in q_can:
            continue

        doc_mounts = _detect_mounts(t_can)
        if query_mounts and doc_mounts and not (query_mounts & doc_mounts):
            continue

        missing = [t for t in q_tokens if t not in t_can and t.replace("-", "") not in t_can.replace("-", "")]
        if missing:
            continue

        has_gen2 = bool(re.search(r"\b(?:ii|mark\s*2|g2)\b", t_can))
        if has_gen2 != wants_gen2:
            continue

        score = 100.0
        if it.get("in_stock"):
            score += 20.0
        if "sony" in doc_mounts and not query_mounts:
            score += 5.0
        score -= float(it.get("price") or 0) * 0.001

        if it.get("is_used"):
            used_candidates.append((score, it))
        else:
            new_candidates.append((score, it))

    used_candidates.sort(key=lambda x: x[0], reverse=True)
    new_candidates.sort(key=lambda x: x[0], reverse=True)
    return {
        "used_offer": used_candidates[0][1] if used_candidates else None,
        "new_offer": new_candidates[0][1] if new_candidates else None,
    }


CALUMET_CONDITION_TIERS: tuple[tuple[str, str], ...] = (
    ("wie-neu", "Wie neu"),
    ("sehr-gut", "Sehr gut"),
    ("gut", "Gut"),
    ("stark-gebraucht", "Stark gebraucht"),
    ("akzeptabel", "Akzeptabel"),
)


def extract_calumet_product_offer(html: str) -> dict[str, Any] | None:
    """Parse single Calumet product JSON-LD block for price, availability, and condition slug."""
    for block in re.findall(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.DOTALL):
        try:
            data = json.loads(block)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("@type") != "Product":
            continue
        offers = data.get("offers")
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        if not isinstance(offers, dict):
            continue
        try:
            price = round(float(offers.get("price") or 0), 2)
        except (TypeError, ValueError):
            price = 0.0
        avail = str(offers.get("availability") or "")
        prod_url = str(data.get("url") or "")
        condition_label = ""
        for slug, label in CALUMET_CONDITION_TIERS:
            if f"/{slug}/" in prod_url or prod_url.endswith(f"/{slug}"):
                condition_label = label
                break
        if price > 0:
            return {
                "price": price,
                "in_stock": "InStock" in avail,
                "url": prod_url,
                "condition": condition_label,
            }
    return None


def fetch_calumet_best_used_variant(base_used_url: str, timeout: int = 10) -> dict[str, Any] | None:
    """Check Calumet used condition pages top-down and return the highest quality currently InStock."""
    base = str(base_used_url or "").split("?")[0].rstrip("/")
    if not base:
        return None
    for slug, label in CALUMET_CONDITION_TIERS:
        tier_url = f"{base}/{slug}"
        try:
            html = _fetch_html(tier_url, timeout=timeout)
            offer = extract_calumet_product_offer(html)
            if offer and offer.get("in_stock") and offer.get("price", 0) > 0:
                return {
                    "price": offer["price"],
                    "condition": offer.get("condition") or label,
                    "url": tier_url,
                    "in_stock": True,
                }
        except Exception:
            continue
    try:
        html = _fetch_html(base, timeout=timeout)
        offer = extract_calumet_product_offer(html)
        if offer and offer.get("price", 0) > 0:
            return {
                "price": offer["price"],
                "condition": offer.get("condition") or "Gebraucht",
                "url": base,
                "in_stock": bool(offer.get("in_stock")),
            }
    except Exception:
        pass
    return None


def fetch_buy_market_prices(query: str, timeout: int = 10) -> dict[str, Any] | None:
    """Scrape live used & new prices for a wishlist item from Calumet and Rebuy."""
    used_offers: list[dict[str, Any]] = []
    new_price = 0.0
    new_url = ""
    new_portal = ""

    # 1. Calumet (used best-available condition + new via JSON-LD)
    cal_q = normalize_calumet_query(query)
    if cal_q:
        try:
            cal_url = f"https://www.calumet.de/search?search={urllib.parse.quote(cal_q)}"
            cal_html = _fetch_html(cal_url, timeout=timeout)
            cal_items = extract_calumet_items(cal_html)
            matched = match_calumet_offers(query, cal_items)
            if matched.get("used_offer"):
                uo = matched["used_offer"]
                best_var = fetch_calumet_best_used_variant(uo["url"], timeout=timeout)
                used_price = best_var["price"] if best_var else uo["price"]
                used_cond = best_var["condition"] if best_var else ""
                used_url = best_var["url"] if best_var else uo["url"]
                used_offers.append(
                    {
                        "portal": "Calumet Gebraucht",
                        "price": used_price,
                        "condition": used_cond,
                        "title": uo["name"],
                        "url": used_url,
                        "in_stock": bool(best_var["in_stock"] if best_var else uo.get("in_stock")),
                    }
                )
            if matched.get("new_offer"):
                no = matched["new_offer"]
                new_price = no["price"]
                new_url = no["url"]
                new_portal = "Calumet"
        except Exception:
            pass

    # 2. Rebuy (used sell_prices per condition A1-A4)
    reb_q = normalize_rebuy_query(query)
    if reb_q:
        try:
            reb_url = f"https://www.rebuy.de/verkaufen/suche?query={urllib.parse.quote(reb_q)}"
            reb_html = _fetch_html(reb_url, timeout=timeout)
            docs = extract_rebuy_docs(reb_html)
            doc = match_rebuy_doc(query, docs, price_field="price")
            if doc:
                cond_prices: dict[str, float] = {}
                for var in doc.get("variants") or []:
                    if not isinstance(var, dict):
                        continue
                    cond = REBUY_GRADE_MAP.get(str(var.get("label") or "").upper())
                    sell_cents = float(var.get("price") or 0)
                    if cond and sell_cents > 0:
                        cond_prices[cond] = round(sell_cents / 100.0, 2)
                if cond_prices:
                    default_p = cond_prices.get("Sehr gut") or next(iter(cond_prices.values()))
                    used_offers.append(
                        {
                            "portal": "Rebuy",
                            "price": default_p,
                            "conditions": cond_prices,
                            "title": str(doc.get("name") or "").strip(),
                            "url": reb_url,
                        }
                    )
        except Exception:
            pass

    if not used_offers and new_price <= 0:
        return None

    used_prices = [float(o["price"]) for o in used_offers if float(o.get("price") or 0) > 0]
    best_used = min(used_offers, key=lambda o: float(o["price"])) if used_offers else None
    return {
        "name": query,
        "used_offers": used_offers,
        "best_used_price": best_used["price"] if best_used else 0.0,
        "best_used_portal": best_used["portal"] if best_used else "",
        "avg_used_price": round(statistics.mean(used_prices), 2) if used_prices else 0.0,
        "new_price": new_price,
        "new_portal": new_portal,
        "new_url": new_url,
    }
