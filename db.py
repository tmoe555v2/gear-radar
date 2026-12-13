"""SQLite database initialization, schema, and seed data for GearRadar."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "gearradar.db"

DEFAULT_SETTINGS: dict[str, Any] = {
    "current_budget": 550.0,
    "monthly_savings": 250.0,
    "safety_buffer": 150.0,
    "private_fee_pct": 0.0,
    "private_price_realization": 1.0,
    "warranty_risk_premium_pct": 10.0,
    "monitor_interval_min": 30,
    "is_demo": True,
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


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    now = datetime.now()
    iso_now = now.isoformat(timespec="seconds")

    # 1. Inventory items (Bestand)
    inventory_seed = [
        (
            "Sony Alpha 7 III (Body)",
            "Sony",
            "Kamera",
            "Sehr gut",
            1799.0,
            1020.0,
            840.0,
            None,
            "Privat",
            "inseriert",
            "selten",
            1,
            18,
            (now - timedelta(days=5)).isoformat(timespec="seconds"),
            None,
            "Ca. 18.400 Auslösungen, OVP vorhanden, 2 Original-Akkus.",
            (now - timedelta(days=14)).isoformat(timespec="seconds"),
        ),
        (
            "Tamron 28-75mm f/2.8 Di III RXD (G1)",
            "Tamron",
            "Objektiv",
            "Sehr gut",
            749.0,
            490.0,
            420.0,
            None,
            "Unentschieden",
            "geplant",
            "selten",
            1,
            14,
            None,
            None,
            "Erste Generation, leichte Gebrauchsspuren an Gegenlichtblende.",
            (now - timedelta(days=14)).isoformat(timespec="seconds"),
        ),
        (
            "Sony FE 50mm f/1.8",
            "Sony",
            "Objektiv",
            "Gut",
            199.0,
            135.0,
            115.0,
            None,
            "Ankauf",
            "geplant",
            "nie",
            0,
            5,
            None,
            None,
            "Liegt seit Monaten im Schrank. Differenz Ankauf vs Privat gering.",
            (now - timedelta(days=10)).isoformat(timespec="seconds"),
        ),
        (
            "DJI Ronin-SC Gimbal",
            "DJI",
            "Drohne/Gimbal",
            "Gut",
            359.0,
            145.0,
            95.0,
            150.0,
            "Privat",
            "verkauft",
            "nie",
            1,
            10,
            (now - timedelta(days=20)).isoformat(timespec="seconds"),
            (now - timedelta(days=8)).isoformat(timespec="seconds"),
            "Bereits über Kleinanzeigen verkauft.",
            (now - timedelta(days=25)).isoformat(timespec="seconds"),
        ),
    ]

    inv_ids: list[int] = []
    for row in inventory_seed:
        cur = conn.execute(
            """
            INSERT INTO inventory_items (
                name, brand, category, condition, purchase_price,
                estimated_private_price, estimated_tradein_price, sold_price,
                selling_channel, status, usage_frequency, is_legacy_model,
                expected_days_to_sell, listed_at, sold_at, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        inv_ids.append(cur.lastrowid)

    # 2. Wishlist items (Wunsch-Gear)
    wishlist_seed = [
        (
            "Sony Alpha 7 IV (Body)",
            "Sony",
            "Kamera",
            1,
            1580.0,
            1720.0,
            2299.0,
            "Sehr gut",
            25000,
            json.dumps([inv_ids[0]]),
            "aktiv",
            None,
            None,
            "Haupt-Upgrade für 10-bit Video & besseren AF. Soll durch A7 III Verkauf finanziert werden.",
            (now - timedelta(days=14)).isoformat(timespec="seconds"),
        ),
        (
            "Sigma 24-70mm f/2.8 DG DN II Art (Sony E)",
            "Sigma",
            "Objektiv",
            2,
            980.0,
            1090.0,
            1349.0,
            "Wie neu",
            None,
            json.dumps([inv_ids[1], inv_ids[2]]),
            "aktiv",
            None,
            None,
            "Ersetzt das Tamron G1 und 50mm f/1.8 durch schärferes Allround-Zoom.",
            (now - timedelta(days=12)).isoformat(timespec="seconds"),
        ),
        (
            "Sony FE 35mm f/1.4 GM",
            "Sony",
            "Objektiv",
            3,
            960.0,
            1060.0,
            1549.0,
            "Sehr gut",
            None,
            json.dumps([]),
            "aktiv",
            None,
            None,
            "Reportage & Low-Light Traumlinse.",
            (now - timedelta(days=9)).isoformat(timespec="seconds"),
        ),
    ]

    wish_ids: list[int] = []
    for row in wishlist_seed:
        cur = conn.execute(
            """
            INSERT INTO wishlist_items (
                name, brand, category, priority, target_price, market_avg_price,
                new_price, preferred_condition, max_shutter_count, linked_inventory_ids,
                status, purchased_price, purchased_at, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        wish_ids.append(cur.lastrowid)

    # 3. Watches (Überwachungs-Profile)
    watches_seed = [
        (
            wish_ids[0],
            "Sony A7 IV",
            "Alle",
            "",
            1680.0,
            1100.0,
            "defekt, bastler, ovp, karton, objektiv, kit",
            1,
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
            "ok",
            "Suchprofil aktiv (manuelle & Feed-Überwachung)",
            iso_now,
        ),
        (
            wish_ids[1],
            "Sigma 24-70 2.8 DG DN II Sony",
            "Alle",
            "",
            1050.0,
            700.0,
            "defekt, bastler, canon, nikon, l-mount",
            1,
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
            "ok",
            "Suchprofil aktiv",
            iso_now,
        ),
        (
            wish_ids[2],
            "Sony FE 35mm 1.4 GM",
            "Alle",
            "",
            1020.0,
            650.0,
            "defekt, bastler, sigma, samyang",
            1,
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
            "ok",
            "Suchprofil aktiv",
            iso_now,
        ),
    ]

    watch_ids: list[int] = []
    for row in watches_seed:
        cur = conn.execute(
            """
            INSERT INTO watches (
                wishlist_item_id, query, platform, feed_url, max_price, min_price,
                exclude_keywords, active, last_checked_at, last_status, last_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        watch_ids.append(cur.lastrowid)

    # 4. Listings (Angebote auf dem Gebrauchtmarkt)
    listings_seed = [
        (
            watch_ids[0],
            wish_ids[0],
            "Sony Alpha 7 IV Body - Nur 6.200 Auslösungen, OVP & Rechnung",
            "Kleinanzeigen",
            "Privat",
            1540.0,
            7.0,
            "Wie neu",
            6200,
            "München",
            "https://www.kleinanzeigen.de/s-sony-a7-iv/k0",
            "demo-ka-101",
            "neu",
            1,
            "Sehr fairer Preis inkl. Rechnung vom deutschen Fachhändler.",
            (now - timedelta(hours=3)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
        (
            watch_ids[0],
            wish_ids[0],
            "Sony ILCE-7M4 (Alpha 7 IV) - Zustand: Ausgezeichnet (12 Mon. Garantie)",
            "MPB",
            "Händler",
            1739.0,
            0.0,
            "Wie neu",
            8500,
            "Berlin (Versand)",
            "https://www.mpb.com/de-de/produkt/sony-alpha-7-iv",
            "demo-mpb-102",
            "beobachtet",
            0,
            "Inklusive 12 Monate Gewährleistung, sofort verfügbar.",
            (now - timedelta(days=3)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
        (
            watch_ids[0],
            wish_ids[0],
            "Sony A7 IV Gehäuse, ca. 31.000 Klicks, leichte Kratzer",
            "eBay.de",
            "Privat",
            1650.0,
            6.99,
            "Gut",
            31000,
            "Hamburg",
            "https://www.ebay.de/sch/i.html?_nkw=Sony+A7+IV",
            "demo-eb-103",
            "neu",
            0,
            "Für Zustand Gut + 31k Auslösungen zu teuer im Vergleich zu MPB.",
            (now - timedelta(days=1)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
        (
            watch_ids[1],
            wish_ids[1],
            "Sigma 24-70mm F2.8 DG DN II Art für Sony E-Mount",
            "DSLR-Forum",
            "Privat",
            960.0,
            8.0,
            "Wie neu",
            None,
            "Köln",
            "https://www.dslr-forum.de/",
            "demo-df-201",
            "neu",
            1,
            "Unter Zielpreis! Verkäufer akzeptiert Abholung.",
            (now - timedelta(hours=6)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
        (
            watch_ids[1],
            wish_ids[1],
            "Sigma 24-70mm f/2.8 DG DN II Art - Sony E (Calumet Gebraucht)",
            "Calumet",
            "Händler",
            1119.0,
            0.0,
            "Sehr gut",
            None,
            "Düsseldorf",
            "https://www.calumetphoto.de/category/gebrauchtware",
            "demo-cal-202",
            "beobachtet",
            0,
            "Händler-Referenzpreis mit Garantie.",
            (now - timedelta(days=5)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
        (
            watch_ids[2],
            wish_ids[2],
            "Sony FE 35mm f/1.4 GM - inkl. B+W Filter",
            "Kleinanzeigen",
            "Privat",
            1040.0,
            7.0,
            "Sehr gut",
            None,
            "Frankfurt",
            "https://www.kleinanzeigen.de/s-sony-35mm-1.4-gm/k0",
            "demo-ka-301",
            "beobachtet",
            0,
            "Leicht über Zielpreis (960 €), evtl. auf 950 € verhandelbar.",
            (now - timedelta(days=2)).isoformat(timespec="seconds"),
            (now - timedelta(minutes=22)).isoformat(timespec="seconds"),
        ),
    ]

    listing_ids: list[int] = []
    for row in listings_seed:
        cur = conn.execute(
            """
            INSERT INTO listings (
                watch_id, wishlist_item_id, title, platform, seller_type,
                price, shipping, condition, shutter_count, location, url,
                external_id, status, is_alert, notes, first_seen_at, last_seen_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            row,
        )
        listing_ids.append(cur.lastrowid)

    # 5. Price History (Historie für Charts)
    a7iv_history = [
        (30, 1810.0, "Markt-Snapshot"),
        (25, 1785.0, "MPB"),
        (20, 1740.0, "Kleinanzeigen"),
        (15, 1720.0, "eBay.de"),
        (10, 1690.0, "Kleinanzeigen"),
        (6, 1739.0, "MPB"),
        (3, 1650.0, "eBay.de"),
        (0, 1540.0, "Kleinanzeigen"),
    ]
    for days_ago, price, src in a7iv_history:
        conn.execute(
            """
            INSERT INTO price_history (listing_id, wishlist_item_id, watch_id, price, source, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                listing_ids[0],
                wish_ids[0],
                watch_ids[0],
                price,
                src,
                (now - timedelta(days=days_ago)).isoformat(timespec="seconds"),
            ),
        )

    sigma_history = [
        (28, 1180.0, "Markt-Snapshot"),
        (21, 1140.0, "Calumet"),
        (14, 1090.0, "eBay.de"),
        (7, 1050.0, "Kleinanzeigen"),
        (2, 1119.0, "Calumet"),
        (0, 960.0, "DSLR-Forum"),
    ]
    for days_ago, price, src in sigma_history:
        conn.execute(
            """
            INSERT INTO price_history (listing_id, wishlist_item_id, watch_id, price, source, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                listing_ids[3],
                wish_ids[1],
                watch_ids[1],
                price,
                src,
                (now - timedelta(days=days_ago)).isoformat(timespec="seconds"),
            ),
        )

    # 6. Alerts
    alerts_seed = [
        (
            "new_deal",
            "Top-Angebot: Sony Alpha 7 IV für 1.540 €",
            "40 € unter deinem Zielpreis (1.580 €) auf Kleinanzeigen (nur 6.200 Auslösungen). Mit Verkauf der A7 III sofort finanzierbar.",
            listing_ids[0],
            0,
            (now - timedelta(hours=3)).isoformat(timespec="seconds"),
        ),
        (
            "new_deal",
            "Zielpreis erreicht: Sigma 24-70mm f/2.8 DG DN II für 960 €",
            "Auf DSLR-Forum entdeckt (20 € unter Zielpreis). Prüfe Verkaufs-Reihenfolge.",
            listing_ids[3],
            0,
            (now - timedelta(hours=6)).isoformat(timespec="seconds"),
        ),
        (
            "sell_tip",
            "Verkaufs-Tipp: Sony FE 50mm f/1.8 direkt an Ankauf geben",
            "Privatpreis (135 €) liegt nur 20 € über Händler-Ankauf (115 €). Sofort-Ankauf spart Zeit & Verhandlung.",
            inv_ids[2],
            0,
            (now - timedelta(days=1)).isoformat(timespec="seconds"),
        ),
    ]
    for row in alerts_seed:
        conn.execute(
            """
            INSERT INTO alerts (type, title, message, related_id, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            row,
        )

    # 7. Demo eBay Verkauft Vergleichspreise
    sold_comps_seed = [
        ("inventory", inv_ids[0], "Sony Alpha 7 III", "Sony Alpha 7 III Body - ca. 15k Auslösungen", 1040.0, 6.99, "10.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+III&LH_Sold=1&LH_Complete=1"),
        ("inventory", inv_ids[0], "Sony Alpha 7 III", "Sony A7 III Gehäuse OVP sehr guter Zustand", 995.0, 0.0, "07.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+III&LH_Sold=1&LH_Complete=1"),
        ("inventory", inv_ids[0], "Sony Alpha 7 III", "Sony ILCE-7M3 Alpha 7 III Body", 1015.0, 6.99, "03.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+III&LH_Sold=1&LH_Complete=1"),
        ("wishlist", wish_ids[0], "Sony Alpha 7 IV", "Sony Alpha 7 IV Body OVP 9.000 Auslösungen", 1690.0, 6.99, "11.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+IV&LH_Sold=1&LH_Complete=1"),
        ("wishlist", wish_ids[0], "Sony Alpha 7 IV", "Sony A7 IV ILCE-7M4 Gehäuse Wie neu", 1745.0, 0.0, "08.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+IV&LH_Sold=1&LH_Complete=1"),
        ("wishlist", wish_ids[0], "Sony Alpha 7 IV", "Sony Alpha 7 IV Body top Zustand", 1710.0, 6.99, "04.12.2026", "https://www.ebay.de/sch/i.html?_nkw=Sony+Alpha+7+IV&LH_Sold=1&LH_Complete=1"),
    ]
    for sc in sold_comps_seed:
        conn.execute(
            """
            INSERT INTO sold_comps (target_type, target_id, query, title, sold_price, shipping, sold_date, url, source, included, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'eBay Verkauft', 1, ?)
            """,
            (*sc, iso_now),
        )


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
