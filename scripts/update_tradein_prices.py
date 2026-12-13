"""Refresh static/tradein-prices.json by scraping live Rebuy buyback prices."""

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

from monitor import fetch_rebuy_tradein  # noqa: E402

DEFAULT_SAVE_PATH = ROOT / "static" / "default-save.json"
DEFAULT_DB_PATH = ROOT / "data" / "gearradar.db"
OUT_PATH = ROOT / "static" / "tradein-prices.json"


def normalize_tradein_key(name: str) -> str:
    return re.sub(r"\s+", " ", str(name or "").replace("–", "-").replace("—", "-").strip().lower())


def collect_inventory_names() -> list[str]:
    seen: dict[str, str] = {}
    if DEFAULT_SAVE_PATH.exists():
        data = json.loads(DEFAULT_SAVE_PATH.read_text(encoding="utf-8"))
        for row in data.get("inventory") or []:
            name = str(row.get("name") or "").strip()
            if name:
                seen.setdefault(normalize_tradein_key(name), name)
    if DEFAULT_DB_PATH.exists():
        conn = sqlite3.connect(str(DEFAULT_DB_PATH))
        try:
            for (name,) in conn.execute("SELECT name FROM inventory_items").fetchall():
                clean = str(name or "").strip()
                if clean:
                    seen.setdefault(normalize_tradein_key(clean), clean)
        except sqlite3.Error:
            pass
        finally:
            conn.close()
    return list(seen.values())


def main() -> int:
    parser = argparse.ArgumentParser(description="Update GearRadar trade-in price cache from Rebuy.")
    parser.add_argument("--best-effort", action="store_true", help="Exit 0 even if network errors occur.")
    args = parser.parse_args()

    existing: dict = {}
    if OUT_PATH.exists():
        try:
            existing = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}

    items_out: dict = dict(existing.get("items") or {})
    names = collect_inventory_names()
    failures = 0
    refreshed = 0

    for name in names:
        key = normalize_tradein_key(name)
        try:
            res = fetch_rebuy_tradein(name, timeout=10)
            if res:
                items_out[key] = res
                refreshed += 1
                print(f"[OK] {name} -> {res['matched_title']}: {res['conditions']}")
            else:
                print(f"[SKIP] {name}: kein passender Rebuy-Treffer (Fallback aktiv)")
        except Exception as exc:
            failures += 1
            print(f"[WARN] {name}: {exc}")

    if refreshed > 0 or not OUT_PATH.exists():
        payload = {
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "source": "Rebuy",
            "items": items_out,
        }
        OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Gespeichert: {OUT_PATH} ({len(items_out)} Einträge)")

    if failures and not args.best_effort and refreshed == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
