"""Refresh static/tradein-prices.json and static/buy-prices.json from Rebuy & Calumet."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from monitor import fetch_buy_market_prices, fetch_rebuy_tradein  # noqa: E402

DEFAULT_SAVE_PATH = ROOT / "static" / "default-save.json"
DEFAULT_DB_PATH = ROOT / "data" / "gearradar.db"
TRADEIN_OUT_PATH = ROOT / "static" / "tradein-prices.json"
BUY_OUT_PATH = ROOT / "static" / "buy-prices.json"


def normalize_key(name: str) -> str:
    return re.sub(r"\s+", " ", str(name or "").replace("–", "-").replace("—", "-").strip().lower())


def collect_names() -> tuple[list[str], list[str]]:
    inv_seen: dict[str, str] = {}
    wish_seen: dict[str, str] = {}

    if DEFAULT_SAVE_PATH.exists():
        data = json.loads(DEFAULT_SAVE_PATH.read_text(encoding="utf-8"))
        for row in data.get("inventory") or []:
            name = str(row.get("name") or "").strip()
            if name:
                inv_seen.setdefault(normalize_key(name), name)
        for row in data.get("wishlist") or []:
            name = str(row.get("name") or "").strip()
            if name:
                wish_seen.setdefault(normalize_key(name), name)

    if DEFAULT_DB_PATH.exists():
        conn = sqlite3.connect(str(DEFAULT_DB_PATH))
        try:
            for (name,) in conn.execute("SELECT name FROM inventory_items").fetchall():
                clean = str(name or "").strip()
                if clean:
                    inv_seen.setdefault(normalize_key(clean), clean)
            for (name,) in conn.execute("SELECT name FROM wishlist_items").fetchall():
                clean = str(name or "").strip()
                if clean:
                    wish_seen.setdefault(normalize_key(clean), clean)
        except sqlite3.Error:
            pass
        finally:
            conn.close()

    return list(inv_seen.values()), list(wish_seen.values())


def _load_existing(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Update GearRadar sell/buy price caches.")
    parser.add_argument("--best-effort", action="store_true", help="Exit 0 even if network errors occur.")
    args = parser.parse_args()

    inv_names, wish_names = collect_names()
    failures = 0
    refreshed = 0

    # 1. Inventory / Trade-in (Rebuy)
    tradein_items: dict = dict(_load_existing(TRADEIN_OUT_PATH).get("items") or {})
    for name in inv_names:
        key = normalize_key(name)
        try:
            res = fetch_rebuy_tradein(name, timeout=10)
            if res:
                tradein_items[key] = res
                refreshed += 1
                print(f"[SELL OK] {name} -> {res['matched_title']}: {res['conditions']}")
            else:
                print(f"[SELL SKIP] {name}: kein passender Rebuy-Treffer")
        except Exception as exc:
            failures += 1
            print(f"[SELL WARN] {name}: {exc}")

    if refreshed > 0 or not TRADEIN_OUT_PATH.exists():
        TRADEIN_OUT_PATH.write_text(
            json.dumps(
                {"updated_at": datetime.now().isoformat(timespec="seconds"), "source": "Rebuy", "items": tradein_items},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    # 2. Wishlist / Buy prices (Calumet + Rebuy)
    buy_items: dict = dict(_load_existing(BUY_OUT_PATH).get("items") or {})
    buy_refreshed = 0
    for name in wish_names:
        key = normalize_key(name)
        try:
            res = fetch_buy_market_prices(name, timeout=10)
            if res:
                buy_items[key] = res
                buy_refreshed += 1
                print(f"[BUY OK] {name} -> best_used={res['best_used_price']} ({res['best_used_portal']}), avg={res['avg_used_price']}, new={res['new_price']}")
            else:
                print(f"[BUY SKIP] {name}: keine Händler-Treffer")
        except Exception as exc:
            failures += 1
            print(f"[BUY WARN] {name}: {exc}")

    if buy_refreshed > 0 or not BUY_OUT_PATH.exists():
        BUY_OUT_PATH.write_text(
            json.dumps(
                {
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                    "sources": ["Calumet", "Rebuy"],
                    "items": buy_items,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    if failures and not args.best_effort and (refreshed + buy_refreshed) == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
