"""Decision, affordability timeline, deal scoring, and sell-strategy engine for GearRadar."""

from __future__ import annotations

import json
import math
import re
import statistics
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_TRADEIN_CACHE_PATH = Path(__file__).resolve().parent / "static" / "tradein-prices.json"
DEFAULT_BUY_CACHE_PATH = Path(__file__).resolve().parent / "static" / "buy-prices.json"

GERMAN_MONTHS = [
    "",
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
]

SEASONAL_PROFILES: dict[int, dict[str, Any]] = {
    1: {
        "buy_rating": "Sehr gut",
        "sell_rating": "Schwach",
        "buy_note": "Nach Weihnachten und Neujahr drücken viele Verkäufer Preise wegen Rechnungen & Upgrades.",
        "sell_note": "Geringere Nachfrage nach den Feiertagen — besser nur bei akutem Geldbedarf verkaufen.",
    },
    2: {
        "buy_rating": "Sehr gut",
        "sell_rating": "Mittel",
        "buy_note": "Ruhiger Gebrauchtmarkt mit viel Verhandlungsspielraum vor der Frühjahrssaison.",
        "sell_note": "Nachfrage zieht Ende Februar langsam wieder an.",
    },
    3: {
        "buy_rating": "Gut",
        "sell_rating": "Gut",
        "buy_note": "Ausgewogener Markt; vor Ostern tauchen viele Systemwechsel-Angebote auf.",
        "sell_note": "Frühjahrs- und Osterkäufe starten — gute Preise für Reise- & Allround-Optiken.",
    },
    4: {
        "buy_rating": "Mittel",
        "sell_rating": "Sehr gut",
        "buy_note": "Steigende Nachfrage vor Urlaubs- und Hochzeitssaison lässt Preise leicht anziehen.",
        "sell_note": "Top-Verkaufszeit für lichtstarke Objektive, Kameras und Reise-Zooms.",
    },
    5: {
        "buy_rating": "Schwach",
        "sell_rating": "Sehr gut",
        "buy_note": "Hohe Käuferkonkurrenz auf Kleinanzeigen & DSLR-Forum.",
        "sell_note": "Hochsaison für Verkäufe — maximale Privatpreise erzielbar.",
    },
    6: {
        "buy_rating": "Mittel",
        "sell_rating": "Sehr gut",
        "buy_note": "Vor dem Sommerurlaub sind Preise oft fest; auf Einzel-Schnäppchen achten.",
        "sell_note": "Starkes Verkaufsfenster vor den Sommerferien.",
    },
    7: {
        "buy_rating": "Gut",
        "sell_rating": "Gut",
        "buy_note": "Sommerloch senkt Gebrauchtpreise spürbar — gute Zeit für Geduldige.",
        "sell_note": "Solide, aber Verhandlungen dauern im Hochsommer oft länger.",
    },
    8: {
        "buy_rating": "Gut",
        "sell_rating": "Mittel",
        "buy_note": "Viele Rückläufer nach dem Urlaub und Vorfreude auf Herbst-Ankündigungen.",
        "sell_note": "Mäßige Nachfrage während der Hauptferienzeit.",
    },
    9: {
        "buy_rating": "Gut",
        "sell_rating": "Gut",
        "buy_note": "Herbst-Neuvorstellungen sorgen oft für Upgrade-Verkäufe der Vorgängermodelle.",
        "sell_note": "Gute Nachfrage für Studio-, Porträt- und Herbst-Gear.",
    },
    10: {
        "buy_rating": "Gut",
        "sell_rating": "Gut",
        "buy_note": "Vor Black Friday fallen bereits viele Gebrauchtpreise älterer Generationen.",
        "sell_note": "Noch gute Preise vor den großen November-Rabattaktionen.",
    },
    11: {
        "buy_rating": "Sehr gut",
        "sell_rating": "Mittel",
        "buy_note": "Black Friday & Hersteller-Cashback drücken Gebrauchtpreise stark — top Kaufzeit!",
        "sell_note": "Konkurrenz durch Neupreis-Deals; nur gut bepreiste Artikel gehen schnell weg.",
    },
    12: {
        "buy_rating": "Gut",
        "sell_rating": "Gut",
        "buy_note": "Winter-Cashback hält Neu-/Händlerpreise niedrig; zwischen den Jahren folgen oft Notverkäufe.",
        "sell_note": "Bis Mitte Dezember hohe Geschenk-Nachfrage (v. a. Einsteiger-/Kompakt-Gear), danach flacht es ab.",
    },
}


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _parse_linked_ids(raw: Any) -> list[int]:
    if isinstance(raw, list):
        return [int(x) for x in raw if str(x).isdigit()]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [int(x) for x in parsed if str(x).isdigit()]
        except json.JSONDecodeError:
            return []
    return []


def compute_private_net(
    private_price: float,
    realization: float,
    fee_pct: float,
    discount_pct: float = 0.0,
) -> float:
    adjusted = private_price * max(0.3, 1.0 + discount_pct / 100.0)
    return round(max(0.0, adjusted * realization * (1.0 - fee_pct / 100.0)), 2)


CONDITION_PORTAL_RATES: dict[str, dict[str, float]] = {
    "Wie neu": {"MPB": 0.81, "Calumet": 0.79, "Rebuy": 0.74},
    "Sehr gut": {"MPB": 0.76, "Calumet": 0.74, "Rebuy": 0.69},
    "Gut": {"MPB": 0.67, "Calumet": 0.65, "Rebuy": 0.60},
    "Stark gebraucht": {"MPB": 0.53, "Calumet": 0.50, "Rebuy": 0.45},
}


def normalize_tradein_key(name: str) -> str:
    return re.sub(r"\s+", " ", str(name or "").replace("–", "-").replace("—", "-").strip().lower())


def load_tradein_cache(path: Path | None = None) -> dict[str, Any]:
    target = path or DEFAULT_TRADEIN_CACHE_PATH
    if not target.exists():
        return {"items": {}}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"items": {}}
    except (OSError, json.JSONDecodeError):
        return {"items": {}}


def load_buy_cache(path: Path | None = None) -> dict[str, Any]:
    target = path or DEFAULT_BUY_CACHE_PATH
    if not target.exists():
        return {"items": {}}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"items": {}}
    except (OSError, json.JSONDecodeError):
        return {"items": {}}


def lookup_scraped_buy_prices(
    item_name: str,
    preferred_condition: str = "Sehr gut",
    buy_cache: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    items = (buy_cache or {}).get("items") or {}
    if not isinstance(items, dict) or not item_name:
        return None
    key = normalize_tradein_key(item_name)
    entry = items.get(key)
    if not entry:
        for val in items.values():
            if isinstance(val, dict) and normalize_tradein_key(val.get("name") or "") == key:
                entry = val
                break
    if not isinstance(entry, dict):
        return None

    offers: list[dict[str, Any]] = []
    for raw_offer in entry.get("used_offers") or []:
        if not isinstance(raw_offer, dict):
            continue
        conds = raw_offer.get("conditions")
        price = (
            _safe_float(conds.get(preferred_condition), 0.0)
            if isinstance(conds, dict) and preferred_condition in conds
            else _safe_float(raw_offer.get("price"), 0.0)
        )
        if price > 0:
            offers.append({**raw_offer, "price": round(price, 2)})

    used_prices = [o["price"] for o in offers]
    new_price = round(_safe_float(entry.get("new_price"), 0.0), 2)
    if not offers and new_price <= 0:
        return None

    best_used = min(offers, key=lambda o: o["price"]) if offers else None
    return {
        "used_offers": offers,
        "best_used_price": best_used["price"] if best_used else 0.0,
        "best_used_portal": best_used["portal"] if best_used else "",
        "avg_used_price": round(statistics.mean(used_prices), 2) if used_prices else 0.0,
        "new_price": new_price,
        "new_portal": str(entry.get("new_portal") or ""),
        "new_url": str(entry.get("new_url") or ""),
    }


def lookup_scraped_tradein(
    item_name: str,
    condition: str,
    tradein_cache: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    items = (tradein_cache or {}).get("items") or {}
    if not isinstance(items, dict) or not item_name:
        return None
    key = normalize_tradein_key(item_name)
    entry = items.get(key)
    if not entry:
        for val in items.values():
            if isinstance(val, dict) and normalize_tradein_key(val.get("name") or "") == key:
                entry = val
                break
    if not isinstance(entry, dict):
        return None
    conditions = entry.get("conditions") or {}
    price = _safe_float(conditions.get(condition), 0.0)
    if price <= 0:
        return None
    return {
        "price": round(price, 2),
        "portal": str(entry.get("portal") or "Rebuy"),
        "matched_title": str(entry.get("matched_title") or ""),
        "url": str(entry.get("url") or ""),
    }


def estimate_tradein_for_condition(
    private_price: float,
    condition: str,
    category: str = "Kamera",
    is_legacy_model: bool = False,
    scraped_offer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve dealer buyback offers: real scraped Rebuy offer first, condition-rate estimate fallback."""
    portals: dict[str, float] = {"MPB": 0.0, "Calumet": 0.0, "Rebuy": 0.0}
    best_portal = "MPB"
    best_price = 0.0
    best_rate = 0.0

    if private_price > 0:
        base_rates = CONDITION_PORTAL_RATES.get(condition, CONDITION_PORTAL_RATES["Sehr gut"])
        cat_adj = 0.02 if category == "Objektiv" else (0.0 if category == "Kamera" else -0.04)
        legacy_adj = -0.02 if is_legacy_model else 0.0

        for portal, rate in base_rates.items():
            eff_rate = max(0.30, min(0.88, rate + cat_adj + legacy_adj))
            est = round((private_price * eff_rate) / 5.0) * 5.0
            portals[portal] = round(est, 2)
            if est > best_price:
                best_price = round(est, 2)
                best_portal = portal
                best_rate = eff_rate

    if scraped_offer and _safe_float(scraped_offer.get("price"), 0.0) > 0:
        scraped_price = round(_safe_float(scraped_offer.get("price"), 0.0), 2)
        portal_name = str(scraped_offer.get("portal") or "Rebuy")
        portals[portal_name] = scraped_price
        pct = int(round((scraped_price / private_price) * 100)) if private_price > 0 else 0
        return {
            "best_price": scraped_price,
            "best_portal": portal_name,
            "portals": portals,
            "pct": pct,
            "is_scraped": True,
            "matched_title": str(scraped_offer.get("matched_title") or ""),
            "scraped_url": str(scraped_offer.get("url") or ""),
        }

    return {
        "best_price": best_price,
        "best_portal": best_portal,
        "portals": portals,
        "pct": int(round(best_rate * 100)),
        "is_scraped": False,
        "matched_title": "",
        "scraped_url": "",
    }


def _group_sold_stats(sold_comps: list[dict[str, Any]] | None) -> dict[tuple[str, int], dict[str, Any]]:
    grouped: dict[tuple[str, int], list[float]] = {}
    for c in sold_comps or []:
        if not c.get("included", 1):
            continue
        ttype = c.get("target_type")
        tid = c.get("target_id")
        price = _safe_float(c.get("sold_price"), 0.0)
        if ttype and tid is not None and price > 0:
            grouped.setdefault((str(ttype), int(tid)), []).append(price)

    stats: dict[tuple[str, int], dict[str, Any]] = {}
    for key, all_prices in grouped.items():
        prices = all_prices[:50]
        stats[key] = {
            "count": len(prices),
            "mean": round(statistics.mean(prices), 2),
            "median": round(statistics.median(prices), 2),
            "min": round(min(prices), 2),
            "max": round(max(prices), 2),
        }
    return stats


def analyze_inventory(
    inventory: list[dict[str, Any]],
    settings: dict[str, Any],
    now: datetime | None = None,
    sim_private_discount_pct: float = 0.0,
    sim_instant_tradein: bool = False,
    sold_comps: list[dict[str, Any]] | None = None,
    tradein_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = now or datetime.now()
    sold_stats_map = _group_sold_stats(sold_comps)
    active_tradein_cache = load_tradein_cache() if tradein_cache is None else tradein_cache

    analyzed_items: list[dict[str, Any]] = []
    sold_realized_total = 0.0
    listed_net_total = 0.0
    planned_net_total = 0.0
    instant_tradein_total = 0.0

    for item in inventory:
        manual_priv_est = _safe_float(item.get("estimated_private_price"), 0.0)
        sold_stats = (
            sold_stats_map.get(("inventory", int(item["id"])))
            if item.get("id") is not None
            else None
        ) or {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}

        if manual_priv_est > 0:
            priv_est = manual_priv_est
            private_is_auto = False
            private_source = "Manuell"
        elif sold_stats["count"] > 0:
            priv_est = sold_stats["mean"]
            private_is_auto = True
            private_source = f"eBay Ø ({sold_stats['count']} Verkäufe)"
        else:
            priv_est = 0.0
            private_is_auto = False
            private_source = "Kein Preis"

        manual_trade_est = _safe_float(item.get("estimated_tradein_price"), 0.0)
        condition = item.get("condition") or "Sehr gut"
        category = item.get("category") or "Kamera"
        is_legacy = bool(item.get("is_legacy_model"))
        usage = item.get("usage_frequency") or "selten"

        priv_net = compute_private_net(priv_est, 1.0, 0.0, sim_private_discount_pct)
        scraped_offer = lookup_scraped_tradein(
            str(item.get("name") or ""), condition, active_tradein_cache
        )
        tradein_breakdown = estimate_tradein_for_condition(
            priv_est, condition, category, is_legacy, scraped_offer=scraped_offer
        )

        if manual_trade_est > 0:
            trade_net = round(manual_trade_est, 2)
            tradein_is_auto = False
            tradein_source = "Manuell (eigener Ankaufspreis)"
        else:
            trade_net = tradein_breakdown["best_price"]
            tradein_is_auto = True
            if tradein_breakdown.get("is_scraped"):
                tradein_source = f"{tradein_breakdown['best_portal']} ({condition})"
            elif priv_est > 0:
                tradein_source = f"Auto ({condition}: ~{tradein_breakdown['pct']}% · Bester: {tradein_breakdown['best_portal']})"
            else:
                tradein_source = "Auto (Privatpreis angeben)"

        channel = item.get("selling_channel") or "Unentschieden"
        status = item.get("status") or "geplant"

        diff_eur = round(priv_net - trade_net, 2)
        diff_pct = round((diff_eur / trade_net * 100.0), 1) if trade_net > 0 else 100.0

        # Channel recommendation: trade-in makes sense if extra private margin < 35 € or < 8%
        if trade_net > 0 and (diff_eur < 35.0 or diff_pct < 8.0):
            recommended_channel = "Ankauf"
            channel_reason = (
                f"Privatverkauf ({priv_net:.0f} €) bringt nur {diff_eur:+.0f} € ({diff_pct:+.1f}%) "
                "gegenüber Sofort-Ankauf — Ankauf spart Zeit, Versandrisiko & Verhandlungen."
            )
        elif priv_net <= 0 and trade_net > 0:
            recommended_channel = "Ankauf"
            channel_reason = "Nur Ankaufspreis hinterlegt."
        else:
            recommended_channel = "Privat"
            channel_reason = (
                f"Privatverkauf bringt +{diff_eur:.0f} € (+{diff_pct:.1f}%) Mehrerlös "
                "gegenüber Händler-Ankauf."
            )

        if sim_instant_tradein and trade_net > 0:
            expected_net = trade_net
            effective_days = 4
        elif channel == "Ankauf":
            expected_net = trade_net
            effective_days = min(_safe_int(item.get("expected_days_to_sell"), 5), 7)
        elif channel == "Privat":
            expected_net = priv_net
            effective_days = _safe_int(item.get("expected_days_to_sell"), 21)
        else:
            expected_net = trade_net if recommended_channel == "Ankauf" else priv_net
            effective_days = 5 if recommended_channel == "Ankauf" else _safe_int(item.get("expected_days_to_sell"), 21)

        # Urgency & monthly depreciation estimate
        monthly_dep_rate = 0.012 if category == "Kamera" else 0.005
        if is_legacy:
            monthly_dep_rate += 0.008
        monthly_loss_eur = round(priv_est * monthly_dep_rate, 1)

        urgency_score = 20
        if usage == "nie":
            urgency_score += 40
        elif usage == "selten":
            urgency_score += 20
        if is_legacy:
            urgency_score += 25
        if status == "inseriert":
            urgency_score += 10
        elif status == "behalten":
            urgency_score = max(5, urgency_score - 35)
        urgency_score = min(100, urgency_score)

        days_listed = 0
        if item.get("listed_at"):
            try:
                listed_dt = datetime.fromisoformat(str(item["listed_at"]))
                days_listed = max(0, (now - listed_dt).days)
            except ValueError:
                days_listed = 0

        if status == "verkauft":
            sold_price = _safe_float(item.get("sold_price"), expected_net)
            sold_realized_total += sold_price
            action_tip = f"Verkauft für {sold_price:.0f} €."
        elif status == "behalten":
            action_tip = "Im aktiven Bestand (nicht für Verkauf eingeplant)."
        elif status == "inseriert":
            listed_net_total += expected_net
            instant_tradein_total += trade_net
            if days_listed >= 14:
                action_tip = (
                    f"Seit {days_listed} Tagen inseriert — Preis um 5–7% senken oder "
                    f"Ankauf ({trade_net:.0f} €) prüfen."
                )
            else:
                action_tip = f"Aktiv inseriert (seit {days_listed} Tagen), erwarteter Erlös ~{expected_net:.0f} €."
        else:  # geplant
            planned_net_total += expected_net
            instant_tradein_total += trade_net
            if recommended_channel == "Ankauf":
                action_tip = f"Direkt an Ankauf-Portal senden → ~{trade_net:.0f} € in ~4 Tagen."
            elif urgency_score >= 65:
                action_tip = f"Jetzt inserieren! Wertverlust durch Warten ca. {monthly_loss_eur:.0f} €/Monat."
            else:
                action_tip = f"Zum Verkauf vorgemerkt (~{expected_net:.0f} €)."

        analyzed_items.append(
            {
                **item,
                "manual_private_price": round(manual_priv_est, 2),
                "resolved_private_price": round(priv_est, 2),
                "private_is_auto": private_is_auto,
                "private_source": private_source,
                "ebay_sold_stats": sold_stats,
                "private_net": priv_net,
                "manual_tradein_price": round(manual_trade_est, 2),
                "tradein_net": trade_net,
                "tradein_is_auto": tradein_is_auto,
                "tradein_is_scraped": bool(tradein_breakdown.get("is_scraped")) if tradein_is_auto else False,
                "tradein_matched_title": tradein_breakdown.get("matched_title") or "",
                "tradein_source": tradein_source,
                "tradein_portals": tradein_breakdown["portals"],
                "tradein_best_portal": tradein_breakdown["best_portal"],
                "expected_net": round(expected_net, 2),
                "diff_eur": diff_eur,
                "diff_pct": diff_pct,
                "recommended_channel": recommended_channel,
                "channel_reason": channel_reason,
                "urgency_score": urgency_score,
                "monthly_loss_eur": monthly_loss_eur,
                "effective_days_to_sell": effective_days,
                "days_listed": days_listed,
                "action_tip": action_tip,
            }
        )

    return {
        "items": analyzed_items,
        "summary": {
            "sold_realized_total": round(sold_realized_total, 2),
            "listed_net_total": round(listed_net_total, 2),
            "planned_net_total": round(planned_net_total, 2),
            "pipeline_total": round(listed_net_total + planned_net_total, 2),
            "instant_tradein_total": round(instant_tradein_total, 2),
        },
    }


def _find_unlock_subset(
    sellable_items: list[dict[str, Any]],
    needed_amount: float,
) -> list[dict[str, Any]]:
    """Find smallest total-count (then closest net) subset of sellable items covering needed_amount."""
    if needed_amount <= 0:
        return []
    candidates = [x for x in sellable_items if x["expected_net"] > 0]
    if not candidates:
        return []

    # Sort descending by expected_net for greedy + exact search on small N
    candidates_sorted = sorted(candidates, key=lambda x: x["expected_net"], reverse=True)
    n = len(candidates_sorted)
    if n <= 16:
        best_subset: list[dict[str, Any]] | None = None
        best_key = (999, 1e12)
        for mask in range(1, 1 << n):
            subset = [candidates_sorted[i] for i in range(n) if mask & (1 << i)]
            total = sum(x["expected_net"] for x in subset)
            if total >= needed_amount:
                key = (len(subset), total)
                if key < best_key:
                    best_key = key
                    best_subset = subset
        if best_subset is not None:
            return best_subset
    # Greedy fallback
    chosen: list[dict[str, Any]] = []
    running = 0.0
    for item in candidates_sorted:
        chosen.append(item)
        running += item["expected_net"]
        if running >= needed_amount:
            return chosen
    return []


def analyze_wishlist(
    wishlist: list[dict[str, Any]],
    inventory_analysis: dict[str, Any],
    settings: dict[str, Any],
    now: datetime | None = None,
    sim_monthly_savings: float | None = None,
    sim_instant_tradein: bool = False,
    listings: list[dict[str, Any]] | None = None,
    sold_comps: list[dict[str, Any]] | None = None,
    buy_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = now or datetime.now()
    active_buy_cache = load_buy_cache() if buy_cache is None else buy_cache
    current_budget = _safe_float(settings.get("current_budget"))
    safety_buffer = _safe_float(settings.get("safety_buffer"))
    monthly_savings = (
        _safe_float(sim_monthly_savings)
        if sim_monthly_savings is not None
        else _safe_float(settings.get("monthly_savings"))
    )
    spendable_now = max(0.0, current_budget - safety_buffer)

    inv_by_id = {item["id"]: item for item in inventory_analysis["items"]}
    sellable_items = [
        item
        for item in inventory_analysis["items"]
        if item.get("status") in ("inseriert", "geplant")
    ]
    pipeline_total = inventory_analysis["summary"]["pipeline_total"]

    active_wish = [w for w in wishlist if (w.get("status") or "aktiv") == "aktiv"]
    active_wish.sort(key=lambda w: (_safe_int(w.get("priority"), 3), _safe_int(w.get("id"), 0)))

    # Build scheduled sale cash events for realistic sequential timeline
    sale_events: list[tuple[int, float, str]] = []
    for item in sellable_items:
        base_delay = 0 if item.get("status") == "inseriert" else 10
        days = max(1, base_delay + _safe_int(item.get("effective_days_to_sell"), 14))
        if sim_instant_tradein:
            days = 4
        sale_events.append((days, item["expected_net"], item["name"]))
    sale_events.sort(key=lambda e: e[0])

    def _simulate_day_for_cumulative_cost(cumulative_target: float) -> tuple[int | None, str]:
        """Simulate day-by-day up to 730 days to find when spendable_now + savings + sales >= target."""
        if spendable_now >= cumulative_target:
            return 0, "Sofort aus vorhandenem Budget (über Puffer)"
        daily_savings = monthly_savings / 30.4375
        for day in range(1, 731):
            sales_so_far = sum(amt for d, amt, _ in sale_events if d <= day)
            cash = spendable_now + daily_savings * day + sales_so_far
            if cash >= cumulative_target:
                unlocked_names = [name for d, _, name in sale_events if d <= day]
                if unlocked_names:
                    return day, f"Mit Sparrate + Verkäufen ({', '.join(unlocked_names[:2])}{'...' if len(unlocked_names) > 2 else ''})"
                return day, "Durch laufende Sparrate erreichbar"
        return None, "Mit aktueller Sparrate in >24 Monaten erreichbar"

    sold_stats_map = _group_sold_stats(sold_comps)
    obs_by_wish: dict[int, list[float]] = {}
    for l in listings or []:
        if l.get("status") == "verworfen":
            continue
        wid = l.get("wishlist_item_id")
        if wid:
            tot = _safe_float(l.get("price")) + _safe_float(l.get("shipping"))
            if tot > 0:
                obs_by_wish.setdefault(int(wid), []).append(tot)

    analyzed_wish: list[dict[str, Any]] = []
    cumulative_target = 0.0
    warranty_risk_pct = _safe_float(settings.get("warranty_risk_premium_pct"), 10.0)
    active_monthly_commitment = 0.0

    for w in active_wish:
        target = _safe_float(w.get("target_price"))
        manual_market_avg = _safe_float(w.get("market_avg_price"), 0.0)
        new_price = _safe_float(w.get("new_price"), 0.0)
        financing_months = int(_safe_int(w.get("financing_months"), 0))
        manual_dealer_price = _safe_float(w.get("dealer_price"), 0.0)
        pref_cond = str(w.get("preferred_condition") or "Sehr gut")
        scraped_buy = lookup_scraped_buy_prices(str(w.get("name") or ""), pref_cond, active_buy_cache)
        if new_price <= 0 and scraped_buy and scraped_buy["new_price"] > 0:
            new_price = scraped_buy["new_price"]
        calumet_offer = next(
            (o for o in (scraped_buy.get("used_offers") or []) if "calumet" in str(o.get("portal") or "").lower()),
            None,
        ) if scraped_buy else None
        resolved_dealer_price = (
            manual_dealer_price
            if manual_dealer_price > 0
            else (
                _safe_float(calumet_offer.get("price"), 0.0)
                if calumet_offer
                else (_safe_float(scraped_buy.get("best_used_price"), 0.0) if scraped_buy else 0.0)
            )
        )
        resolved_dealer_portal = "Manuell"
        if manual_dealer_price <= 0:
            if calumet_offer:
                cond = str(calumet_offer.get("condition") or "").strip()
                resolved_dealer_portal = f"Calumet ({cond})" if cond else "Calumet Gebraucht"
            elif scraped_buy:
                resolved_dealer_portal = str(scraped_buy.get("best_used_portal") or "Händler")
        effective_savings = max(0.0, monthly_savings - active_monthly_commitment)
        sold_stats = (
            sold_stats_map.get(("wishlist", int(w["id"])))
            if w.get("id") is not None
            else None
        ) or {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}

        if manual_market_avg > 0:
            market_avg = manual_market_avg
            market_avg_is_auto = False
            market_avg_source = "Manuell"
        elif sold_stats["count"] > 0:
            market_avg = sold_stats["mean"]
            market_avg_is_auto = True
            market_avg_source = f"eBay Ø ({sold_stats['count']} Verkäufe)"
        else:
            obs = obs_by_wish.get(int(w["id"])) if w.get("id") is not None else None
            if obs:
                market_avg = round(statistics.mean(obs), 2)
                market_avg_is_auto = True
                market_avg_source = (
                    f"Auto (Ø aus {len(obs)} Angeboten)"
                    if len(obs) != 1
                    else "Auto (aus 1 Angebot)"
                )
            elif scraped_buy and scraped_buy["avg_used_price"] > 0:
                market_avg = scraped_buy["avg_used_price"]
                market_avg_is_auto = True
                portals_lbl = " + ".join(
                    f"{o['portal']} ({o['condition']})" if o.get("condition") else o["portal"]
                    for o in scraped_buy["used_offers"]
                )
                market_avg_source = f"{portals_lbl} Ø" if len(scraped_buy["used_offers"]) > 1 else portals_lbl
            else:
                market_avg = target
                market_avg_is_auto = True
                market_avg_source = "Auto (Zielpreis — noch keine Verkauft-Daten)"
        linked_ids = _parse_linked_ids(w.get("linked_inventory_ids"))

        linked_items = [inv_by_id[i] for i in linked_ids if i in inv_by_id]
        linked_open_items = [i for i in linked_items if i.get("status") in ("inseriert", "geplant")]
        linked_net = round(sum(i["expected_net"] for i in linked_open_items), 2)
        linked_tradein = round(sum(i["tradein_net"] for i in linked_open_items), 2)

        net_upgrade_cost = round(max(0.0, target - linked_net), 2)
        gap_cash_only = round(max(0.0, target - spendable_now), 2)
        gap_with_linked = round(max(0.0, target - spendable_now - linked_net), 2)
        gap_with_all_sales = round(max(0.0, target - spendable_now - pipeline_total), 2)

        if monthly_savings > 0:
            months_cash_only = round(gap_cash_only / monthly_savings, 1)
            months_with_linked = round(gap_with_linked / monthly_savings, 1)
        else:
            months_cash_only = 0.0 if gap_cash_only == 0 else None
            months_with_linked = 0.0 if gap_with_linked == 0 else None

        # Standalone date with linked sales
        if gap_cash_only <= 0:
            standalone_days = 0
            standalone_status = "Sofort leistbar"
        elif gap_with_linked <= 0:
            max_linked_days = max(
                [(0 if i.get("status") == "inseriert" else 10) + _safe_int(i.get("effective_days_to_sell"), 14) for i in linked_open_items]
                or [7]
            )
            standalone_days = 4 if sim_instant_tradein else max_linked_days
            standalone_status = "Sofort nach verknüpftem Verkauf"
        elif effective_savings > 0:
            eff_months_linked = round(gap_with_linked / effective_savings, 1)
            standalone_days = math.ceil((gap_with_linked / effective_savings) * 30.4375)
            standalone_status = f"In ca. {eff_months_linked:.1f} Monaten (mit verknüpftem Verkauf)"
        else:
            standalone_days = None
            standalone_status = "Sparrate = 0 € (nur über weitere Verkäufe)"

        standalone_date = (
            (now + timedelta(days=standalone_days)).strftime("%d.%m.%Y")
            if standalone_days is not None
            else "Offen"
        )
        cash_wait_days = standalone_days

        financing_comparison: dict[str, Any] | None = None
        if resolved_dealer_price > 0:
            compare_months = financing_months if financing_months > 0 else 24
            if financing_months <= 0:
                for cand_m in (12, 24, 36):
                    if effective_savings > 0 and (resolved_dealer_price / cand_m) <= effective_savings + 0.01:
                        compare_months = cand_m
                        break
            monthly_rate = round(resolved_dealer_price / max(1, compare_months), 2)
            rate_fits = effective_savings > 0 and monthly_rate <= effective_savings + 0.01
            ebay_ref = sold_stats["mean"] if sold_stats["count"] > 0 else target
            risk_mult = 1.0 + max(0.0, warranty_risk_pct) / 100.0
            ebay_risk_adj = round(ebay_ref * risk_mult, 2)
            ebay_breakeven = round(resolved_dealer_price / risk_mult, 2)
            net_diff = round(resolved_dealer_price - ebay_risk_adj, 2)
            wait_months = round(cash_wait_days / 30.4375, 1) if cash_wait_days is not None else None
            cost_per_month = (
                round(max(0.0, net_diff) / wait_months, 1)
                if (wait_months is not None and wait_months > 0)
                else None
            )
            if net_diff <= 0:
                fin_verdict = "0% lohnt"
            elif rate_fits and (wait_months is None or wait_months >= 6) and (cost_per_month is None or cost_per_month <= 25.0):
                fin_verdict = "Abwägen"
            else:
                fin_verdict = "eBay lohnt"

            financing_comparison = {
                "dealer_price": round(resolved_dealer_price, 2),
                "dealer_portal": resolved_dealer_portal,
                "months": compare_months,
                "active_months": financing_months,
                "monthly_rate": monthly_rate,
                "rate_fits_savings": rate_fits,
                "ebay_ref_price": round(ebay_ref, 2),
                "ebay_breakeven_price": ebay_breakeven,
                "net_diff_vs_ebay": net_diff,
                "wait_months": wait_months,
                "cost_per_month_saved": cost_per_month,
                "verdict": fin_verdict,
            }

        if financing_months > 0 and financing_comparison:
            standalone_days = 0
            standalone_date = f"Sofort ({financing_months}× {round(financing_comparison['monthly_rate'])} €)"
            standalone_status = (
                "Rate durch Sparrate gedeckt"
                if financing_comparison["rate_fits_savings"]
                else "Rate übersteigt freie Sparrate"
            )
            active_monthly_commitment += financing_comparison["monthly_rate"]
        else:
            cumulative_target += target

        # Cumulative queue position
        seq_days, seq_reason = _simulate_day_for_cumulative_cost(cumulative_target)
        seq_date = (
            (now + timedelta(days=seq_days)).strftime("%d.%m.%Y")
            if seq_days is not None
            else "> 24 Monate"
        )

        # Subset suggestion: which sales unlock this item immediately?
        unlock_subset = _find_unlock_subset(sellable_items, gap_cash_only)

        savings_vs_new_pct = (
            round((1.0 - target / new_price) * 100.0, 1) if new_price > 0 else None
        )

        analyzed_wish.append(
            {
                **w,
                "new_price": round(new_price, 2),
                "manual_market_avg_price": round(manual_market_avg, 2),
                "market_avg_price": round(market_avg, 2),
                "market_avg_is_auto": market_avg_is_auto,
                "market_avg_source": market_avg_source,
                "buy_offers": scraped_buy["used_offers"] if scraped_buy else [],
                "buy_new_url": scraped_buy["new_url"] if scraped_buy else "",
                "buy_new_portal": scraped_buy["new_portal"] if scraped_buy else "",
                "buy_is_scraped": bool(scraped_buy and scraped_buy["used_offers"]),
                "financing_months": financing_months,
                "dealer_price": round(manual_dealer_price, 2),
                "financing_comparison": financing_comparison,
                "ebay_sold_stats": sold_stats,
                "linked_inventory_ids": linked_ids,
                "linked_items_summary": [
                    {"id": i["id"], "name": i["name"], "expected_net": i["expected_net"], "status": i["status"]}
                    for i in linked_items
                ],
                "linked_net": linked_net,
                "linked_tradein": linked_tradein,
                "net_upgrade_cost": net_upgrade_cost,
                "gap_cash_only": gap_cash_only,
                "gap_with_linked": gap_with_linked,
                "gap_with_all_sales": gap_with_all_sales,
                "months_cash_only": months_cash_only,
                "months_with_linked": months_with_linked,
                "standalone_days": standalone_days,
                "standalone_date": standalone_date,
                "standalone_status": standalone_status,
                "sequential_cumulative_cost": round(cumulative_target, 2),
                "sequential_days": seq_days,
                "sequential_date": seq_date,
                "sequential_reason": seq_reason,
                "unlock_subset": [
                    {"id": x["id"], "name": x["name"], "expected_net": x["expected_net"]}
                    for x in unlock_subset
                ],
                "savings_vs_new_pct": savings_vs_new_pct,
                "affordable_now": gap_cash_only <= 0,
                "affordable_with_instant_tradein": (spendable_now + linked_tradein) >= target,
            }
        )

    return {
        "items": analyzed_wish,
        "spendable_now": round(spendable_now, 2),
        "monthly_savings": round(monthly_savings, 2),
        "total_wishlist_cost": round(cumulative_target, 2),
        "sale_events": [{"day": d, "amount": round(a, 2), "name": n} for d, a, n in sale_events],
    }


def build_cashflow_projection(
    wishlist_analysis: dict[str, Any],
    settings: dict[str, Any],
    now: datetime | None = None,
    months: int = 12,
) -> dict[str, Any]:
    now = now or datetime.now()
    spendable_now = wishlist_analysis["spendable_now"]
    monthly_savings = wishlist_analysis["monthly_savings"]
    sale_events = wishlist_analysis["sale_events"]

    points: list[dict[str, Any]] = []
    for m in range(0, months + 1):
        day_limit = int(round(m * 30.4375))
        dt = now + timedelta(days=day_limit)
        label = "Heute" if m == 0 else f"{GERMAN_MONTHS[dt.month][:3]} {str(dt.year)[2:]}"
        sales_realized = sum(ev["amount"] for ev in sale_events if ev["day"] <= day_limit)
        cash_only = round(spendable_now + m * monthly_savings, 2)
        with_sales = round(cash_only + sales_realized, 2)
        points.append(
            {
                "month_index": m,
                "label": label,
                "cash_only": cash_only,
                "with_sales": with_sales,
            }
        )

    milestones = [
        {
            "name": w["name"],
            "priority": w["priority"],
            "standalone_cost": w["target_price"],
            "cumulative_cost": w["sequential_cumulative_cost"],
            "sequential_date": w["sequential_date"],
        }
        for w in wishlist_analysis["items"]
    ]

    return {"points": points, "milestones": milestones}


def analyze_listings(
    listings: list[dict[str, Any]],
    wishlist_analysis: dict[str, Any],
    inventory_analysis: dict[str, Any],
    settings: dict[str, Any],
) -> list[dict[str, Any]]:
    warranty_premium_pct = _safe_float(settings.get("warranty_risk_premium_pct"), 10.0)
    spendable_now = wishlist_analysis["spendable_now"]
    wish_by_id = {w["id"]: w for w in wishlist_analysis["items"]}
    all_sellables = [
        i for i in inventory_analysis["items"] if i.get("status") in ("inseriert", "geplant")
    ]
    total_instant_tradein = inventory_analysis["summary"]["instant_tradein_total"]
    total_pipeline = inventory_analysis["summary"]["pipeline_total"]

    # Group prices per watch_id / wishlist_item_id for observed median reference
    grouped_prices: dict[str, list[float]] = {}
    for l in listings:
        if l.get("status") in ("verworfen", "beendet"):
            continue
        tot = _safe_float(l.get("price")) + _safe_float(l.get("shipping"))
        if l.get("wishlist_item_id"):
            grouped_prices.setdefault(f"w:{l['wishlist_item_id']}", []).append(tot)
        if l.get("watch_id"):
            grouped_prices.setdefault(f"q:{l['watch_id']}", []).append(tot)

    analyzed: list[dict[str, Any]] = []
    for l in listings:
        price = _safe_float(l.get("price"))
        shipping = _safe_float(l.get("shipping"))
        total_price = round(price + shipping, 2)
        seller_type = l.get("seller_type") or "Privat"

        if seller_type == "Privat":
            risk_adjusted_price = round(total_price * (1.0 + warranty_premium_pct / 100.0), 2)
        else:
            risk_adjusted_price = total_price

        wish = wish_by_id.get(l.get("wishlist_item_id"))
        obs_list = (
            grouped_prices.get(f"w:{l.get('wishlist_item_id')}")
            or grouped_prices.get(f"q:{l.get('watch_id')}")
            or [total_price]
        )
        observed_median = round(statistics.median(obs_list), 2)
        target_price = _safe_float(wish.get("target_price")) if wish else observed_median
        market_avg = _safe_float(wish.get("market_avg_price")) if wish else observed_median
        if market_avg <= 0:
            market_avg = observed_median

        diff_vs_target = round(total_price - target_price, 2)
        diff_vs_market_pct = (
            round(((total_price - market_avg) / market_avg) * 100.0, 1) if market_avg > 0 else 0.0
        )

        # Score calculation (0 - 100)
        # 1. Price score (55 pts max)
        if target_price > 0:
            ratio = risk_adjusted_price / target_price
            # If risk_adjusted_price == target_price -> 38 pts; 15% below -> 55 pts; 15% above -> 15 pts
            price_score = max(0.0, min(55.0, 38.0 + (1.0 - ratio) * 115.0))
        else:
            price_score = 30.0

        # 2. Condition & shutter count (25 pts max)
        cond_map = {"Wie neu": 20, "Sehr gut": 16, "Gut": 11, "Stark gebraucht": 5}
        cond_score = float(cond_map.get(l.get("condition") or "Sehr gut", 14))
        shutter = l.get("shutter_count")
        max_shutter = wish.get("max_shutter_count") if wish else None
        shutter_warning = False
        if shutter is not None:
            if max_shutter and shutter > max_shutter:
                cond_score -= 10
                shutter_warning = True
            elif shutter < 10000:
                cond_score += 5
            elif shutter < 25000:
                cond_score += 3
        else:
            cond_score += 2
        cond_score = max(0.0, min(25.0, cond_score))

        # 3. Seller / Warranty (20 pts max)
        seller_score = 20.0 if seller_type == "Händler" else 11.0
        if seller_type == "Privat" and total_price <= target_price * 0.92:
            seller_score += 5.0  # Strong private discount compensates warranty

        deal_score = int(round(max(0.0, min(100.0, price_score + cond_score + seller_score))))

        # Liquidity check
        linked_net = wish["linked_net"] if wish else 0.0
        linked_tradein = wish["linked_tradein"] if wish else 0.0
        affordable_cash = spendable_now >= total_price
        affordable_with_linked = (spendable_now + linked_net) >= total_price
        affordable_with_instant_tradein = (spendable_now + linked_tradein) >= total_price
        affordable_with_pipeline = (spendable_now + total_pipeline) >= total_price

        suggested_offer = None
        if seller_type == "Privat" and target_price > 0 and total_price > 0:
            suggested_offer = round(max(1.0, min(target_price - shipping, total_price * 0.92)), 0)

        # Decision Verdict
        if l.get("status") in ("gekauft", "verworfen", "beendet"):
            verdict_code = "ARCHIVED"
            verdict_label = l["status"].capitalize()
            verdict_reason = "Bereits abgeschlossen oder verworfen."
        elif shutter_warning:
            verdict_code = "SKIP_OR_WAIT"
            verdict_label = "Abwarten (Auslösungen)"
            verdict_reason = (
                f"Auslösungen ({shutter:,}) überschreiten dein Limit ({max_shutter:,}).".replace(",", ".")
            )
        elif total_price <= target_price and deal_score >= 65:
            if affordable_cash:
                verdict_code = "BUY_NOW"
                verdict_label = "Jetzt kaufen"
                verdict_reason = (
                    f"{abs(diff_vs_target):.0f} € unter Zielpreis (Score {deal_score}/100) "
                    "und sofort aus freiem Cash finanzierbar."
                )
            elif affordable_with_instant_tradein:
                verdict_code = "SELL_FIRST_THEN_BUY"
                verdict_label = "Erst Ankauf / Verkaufen"
                verdict_reason = (
                    f"Top-Preis ({total_price:.0f} €), aber Cash reicht allein nicht. "
                    "Durch Sofort-Ankauf der verknüpften Items direkt finanzierbar."
                )
            elif affordable_with_linked or affordable_with_pipeline:
                subset = _find_unlock_subset(all_sellables, max(0.0, total_price - spendable_now))
                names = ", ".join(s["name"] for s in subset[:2]) if subset else "geplante Verkäufe"
                verdict_code = "SELL_FIRST_THEN_BUY"
                verdict_label = "Erst verkaufen, dann kaufen"
                verdict_reason = (
                    f"Preis ist stark ({diff_vs_market_pct:+.1f}% vs. Markt). "
                    f"Benötigt vorher Erlös aus: {names}."
                )
            else:
                verdict_code = "WAIT_BUDGET"
                verdict_label = "Budget noch nicht bereit"
                verdict_reason = (
                    f"Gutes Angebot, aber aktuell fehlen noch {total_price - spendable_now - total_pipeline:.0f} € "
                    "trotz gesamter Verkaufs-Pipeline."
                )
        elif total_price <= target_price * 1.10 and seller_type == "Privat" and suggested_offer:
            verdict_code = "NEGOTIATE"
            verdict_label = f"Verhandeln → {suggested_offer:.0f} €"
            if diff_vs_target > 0:
                verdict_reason = (
                    f"Nur {diff_vs_target:+.0f} € über Zielpreis. Ein Gegenangebot um "
                    f"{suggested_offer:.0f} € (+ Versand) macht den Deal attraktiv."
                )
            else:
                verdict_reason = (
                    f"Preis im Zielkorridor, aber mäßiger Score ({deal_score}/100). "
                    f"Versuche auf {suggested_offer:.0f} € zu verhandeln."
                )
        elif seller_type == "Händler" and risk_adjusted_price <= market_avg * 1.03:
            if affordable_cash or affordable_with_linked:
                verdict_code = "BUY_IF_WARRANTY"
                verdict_label = "Solider Händler-Preis"
                verdict_reason = (
                    f"Inklusive 12 Mon. Händler-Gewährleistung risiko-bereinigt günstiger als Privatangebote "
                    f"ohne Garantie."
                )
            else:
                verdict_code = "SELL_FIRST_THEN_BUY"
                verdict_label = "Händler-Referenz (erst verkaufen)"
                verdict_reason = "Guter Händlerpreis mit Garantie — als Benchmark merken bis Verkäufe durch sind."
        else:
            verdict_code = "SKIP_OR_WAIT"
            verdict_label = "Abwarten / Zu teuer"
            verdict_reason = (
                f"Risiko-bereinigt {risk_adjusted_price:.0f} € (vs. Ziel {target_price:.0f} €). "
                "Auf günstigeres Angebot warten."
            )

        analyzed.append(
            {
                **l,
                "total_price": total_price,
                "risk_adjusted_price": risk_adjusted_price,
                "target_price": target_price,
                "market_avg_price": market_avg,
                "observed_median": observed_median,
                "diff_vs_target": diff_vs_target,
                "diff_vs_market_pct": diff_vs_market_pct,
                "deal_score": deal_score,
                "suggested_offer": suggested_offer,
                "affordable_cash": affordable_cash,
                "affordable_with_linked": affordable_with_linked,
                "affordable_with_instant_tradein": affordable_with_instant_tradein,
                "verdict_code": verdict_code,
                "verdict_label": verdict_label,
                "verdict_reason": verdict_reason,
                "wishlist_name": wish["name"] if wish else None,
            }
        )

    analyzed.sort(key=lambda x: (x["verdict_code"] == "ARCHIVED", -x["deal_score"]))
    return analyzed


def get_seasonal_guidance(now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    m = now.month
    profile = SEASONAL_PROFILES[m]
    upcoming = []
    for offset in (1, 2, 3):
        nm = ((m - 1 + offset) % 12) + 1
        upcoming.append(
            {
                "month_name": GERMAN_MONTHS[nm],
                "buy_rating": SEASONAL_PROFILES[nm]["buy_rating"],
                "sell_rating": SEASONAL_PROFILES[nm]["sell_rating"],
            }
        )
    return {
        "current_month": GERMAN_MONTHS[m],
        "buy_rating": profile["buy_rating"],
        "sell_rating": profile["sell_rating"],
        "buy_note": profile["buy_note"],
        "sell_note": profile["sell_note"],
        "upcoming": upcoming,
    }


def build_action_recommendations(
    inventory_analysis: dict[str, Any],
    wishlist_analysis: dict[str, Any],
    analyzed_listings: list[dict[str, Any]],
    seasonal: dict[str, Any],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []

    # 1. Immediate BUY_NOW deals
    for l in analyzed_listings:
        if l["verdict_code"] == "BUY_NOW":
            actions.append(
                {
                    "type": "buy",
                    "priority": 1,
                    "badge": "JETZT KAUFEN",
                    "title": f"{l['title']} für {l['total_price']:.0f} € ({l['platform']})",
                    "detail": l["verdict_reason"],
                    "impact_eur": round(l["market_avg_price"] - l["total_price"], 0),
                }
            )

    # 2. High-impact trade-in vs private tips or urgent sells
    for item in inventory_analysis["items"]:
        if item["status"] in ("geplant", "inseriert"):
            if item["recommended_channel"] == "Ankauf" and item["status"] == "geplant":
                actions.append(
                    {
                        "type": "sell_fast",
                        "priority": 2,
                        "badge": "SOFORT-ANKAUF",
                        "title": f"{item['name']} direkt an Ankauf geben (~{item['tradein_net']:.0f} €)",
                        "detail": item["channel_reason"],
                        "impact_eur": round(item["tradein_net"], 0),
                    }
                )
            elif item["status"] == "geplant" and item["urgency_score"] >= 60:
                actions.append(
                    {
                        "type": "sell_now",
                        "priority": 2,
                        "badge": "JETZT INSERIEREN",
                        "title": f"{item['name']} inserieren (~{item['expected_net']:.0f} €)",
                        "detail": f"Ungenutzt/Auslaufmodell: ca. {item['monthly_loss_eur']:.0f} €/Monat Wertverlust bei Warten.",
                        "impact_eur": round(item["expected_net"], 0),
                    }
                )
            elif item["status"] == "inseriert" and item["days_listed"] >= 14:
                actions.append(
                    {
                        "type": "price_adjust",
                        "priority": 3,
                        "badge": "PREIS PRÜFEN",
                        "title": f"{item['name']} seit {item['days_listed']} Tagen online",
                        "detail": item["action_tip"],
                        "impact_eur": round(item["expected_net"], 0),
                    }
                )

    # 3. Deals waiting on sales
    for l in analyzed_listings:
        if l["verdict_code"] == "SELL_FIRST_THEN_BUY":
            actions.append(
                {
                    "type": "sequence",
                    "priority": 2,
                    "badge": "REIHENFOLGE",
                    "title": f"Deal wartet auf Verkauf: {l['title']} ({l['total_price']:.0f} €)",
                    "detail": l["verdict_reason"],
                    "impact_eur": round(l["market_avg_price"] - l["total_price"], 0),
                }
            )
            break

    # 4. Next wishlist milestone
    if wishlist_analysis["items"]:
        top_w = wishlist_analysis["items"][0]
        if not top_w["affordable_now"] and top_w["unlock_subset"]:
            names = " + ".join(x["name"] for x in top_w["unlock_subset"])
            actions.append(
                {
                    "type": "unlock",
                    "priority": 3,
                    "badge": "UNLOCK-PFAD",
                    "title": f"{top_w['name']} sofort freischalten",
                    "detail": f"Verkaufe {names} → deckt die fehlenden {top_w['gap_cash_only']:.0f} € direkt ab.",
                    "impact_eur": round(top_w["gap_cash_only"], 0),
                }
            )

    # 5. Seasonal tip
    actions.append(
        {
            "type": "seasonal",
            "priority": 4,
            "badge": f"SAISON ({seasonal['current_month'].upper()})",
            "title": f"Kauf-Timing: {seasonal['buy_rating']} · Verkauf-Timing: {seasonal['sell_rating']}",
            "detail": f"Kaufen: {seasonal['buy_note']} Verkaufen: {seasonal['sell_note']}",
            "impact_eur": 0,
        }
    )

    actions.sort(key=lambda a: a["priority"])
    return actions


def run_full_analysis(
    inventory: list[dict[str, Any]],
    wishlist: list[dict[str, Any]],
    listings: list[dict[str, Any]],
    settings: dict[str, Any],
    now: datetime | None = None,
    sim_monthly_savings: float | None = None,
    sim_private_discount_pct: float = 0.0,
    sim_instant_tradein: bool = False,
    sold_comps: list[dict[str, Any]] | None = None,
    tradein_cache: dict[str, Any] | None = None,
    buy_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = now or datetime.now()
    inv_analysis = analyze_inventory(
        inventory,
        settings,
        now=now,
        sim_private_discount_pct=sim_private_discount_pct,
        sim_instant_tradein=sim_instant_tradein,
        sold_comps=sold_comps,
        tradein_cache=tradein_cache,
    )
    wish_analysis = analyze_wishlist(
        wishlist,
        inv_analysis,
        settings,
        now=now,
        sim_monthly_savings=sim_monthly_savings,
        sim_instant_tradein=sim_instant_tradein,
        listings=listings,
        sold_comps=sold_comps,
        buy_cache=buy_cache,
    )
    cashflow = build_cashflow_projection(wish_analysis, settings, now=now, months=12)
    listing_analysis = analyze_listings(listings, wish_analysis, inv_analysis, settings)
    seasonal = get_seasonal_guidance(now=now)
    actions = build_action_recommendations(inv_analysis, wish_analysis, listing_analysis, seasonal)

    current_budget = _safe_float(settings.get("current_budget"))
    safety_buffer = _safe_float(settings.get("safety_buffer"))
    spendable_now = max(0.0, current_budget - safety_buffer)

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "budget": {
            "current_budget": round(current_budget, 2),
            "safety_buffer": round(safety_buffer, 2),
            "spendable_now": round(spendable_now, 2),
            "monthly_savings": wish_analysis["monthly_savings"],
            "pipeline_listed_net": inv_analysis["summary"]["listed_net_total"],
            "pipeline_planned_net": inv_analysis["summary"]["planned_net_total"],
            "pipeline_total": inv_analysis["summary"]["pipeline_total"],
            "instant_tradein_total": inv_analysis["summary"]["instant_tradein_total"],
            "sold_realized_total": inv_analysis["summary"]["sold_realized_total"],
            "total_potential_spendable": round(
                spendable_now + inv_analysis["summary"]["pipeline_total"], 2
            ),
        },
        "inventory": inv_analysis["items"],
        "wishlist": wish_analysis["items"],
        "cashflow": cashflow,
        "listings": listing_analysis,
        "seasonal": seasonal,
        "actions": actions,
    }
