"""Unit and integration tests for GearRadar."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from analysis import (  # noqa: E402
    analyze_inventory,
    analyze_listings,
    analyze_wishlist,
    estimate_tradein_for_condition,
    get_seasonal_guidance,
    lookup_scraped_tradein,
    run_full_analysis,
)
from db import clear_all_data, get_connection, get_settings, init_db  # noqa: E402
from monitor import (  # noqa: E402
    build_platform_links,
    extract_calumet_items,
    extract_calumet_product_offer,
    extract_rebuy_docs,
    match_calumet_offers,
    match_rebuy_doc,
    parse_ebay_sold_text,
    parse_feed_payload,
    parse_listing_text,
    record_listing_and_alert,
)
from server import GearRadarState, make_handler  # noqa: E402


class TestAnalysisEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 13, 12, 0, 0)
        self.settings = {
            "current_budget": 500.0,
            "monthly_savings": 200.0,
            "safety_buffer": 100.0,  # spendable_now = 400
            "private_fee_pct": 5.0,
            "private_price_realization": 0.95,
            "warranty_risk_premium_pct": 10.0,
        }

    def test_inventory_recommends_tradein_when_margin_small(self) -> None:
        inv = [
            {
                "id": 1,
                "name": "Sony FE 50mm f/1.8",
                "category": "Objektiv",
                "estimated_private_price": 130.0,  # net ~ 117.32
                "estimated_tradein_price": 110.0,  # diff ~ 7.32 (< 35)
                "selling_channel": "Unentschieden",
                "status": "geplant",
                "usage_frequency": "nie",
                "is_legacy_model": 0,
            },
            {
                "id": 2,
                "name": "Sony A7 III",
                "category": "Kamera",
                "estimated_private_price": 1100.0,  # net ~ 992.75
                "estimated_tradein_price": 800.0,  # diff ~ 192.75
                "selling_channel": "Privat",
                "status": "inseriert",
                "usage_frequency": "selten",
                "is_legacy_model": 1,
            },
        ]
        res = analyze_inventory(inv, self.settings, now=self.now)
        by_id = {x["id"]: x for x in res["items"]}
        self.assertEqual(by_id[1]["recommended_channel"], "Ankauf")
        self.assertEqual(by_id[2]["recommended_channel"], "Privat")
        self.assertGreater(by_id[2]["urgency_score"], 50)
        self.assertAlmostEqual(res["summary"]["instant_tradein_total"], 910.0)

    def test_wishlist_timeline_and_unlock_subset(self) -> None:
        inv = [
            {
                "id": 1,
                "name": "Alte Kamera",
                "category": "Kamera",
                "estimated_private_price": 1000.0,
                "estimated_tradein_price": 850.0,
                "selling_channel": "Privat",
                "status": "inseriert",
                "usage_frequency": "selten",
                "is_legacy_model": 1,
                "expected_days_to_sell": 14,
            }
        ]
        wish = [
            {
                "id": 10,
                "name": "Neue Kamera",
                "category": "Kamera",
                "priority": 1,
                "target_price": 1200.0,
                "market_avg_price": 1350.0,
                "new_price": 1800.0,
                "linked_inventory_ids": json.dumps([1]),
                "status": "aktiv",
            }
        ]
        inv_res = analyze_inventory(inv, self.settings, now=self.now)
        wish_res = analyze_wishlist(wish, inv_res, self.settings, now=self.now)
        item = wish_res["items"][0]

        # spendable_now = 400; expected_net of Alte Kamera = 1000.0 (no netto/brutto deduction)
        self.assertEqual(item["linked_net"], 1000.0)
        self.assertEqual(item["gap_cash_only"], 800.0)
        self.assertEqual(item["gap_with_linked"], 0.0)
        self.assertEqual(len(item["unlock_subset"]), 1)
        self.assertEqual(item["unlock_subset"][0]["id"], 1)
        self.assertIsNotNone(item["sequential_days"])
        self.assertLessEqual(item["sequential_days"], 20)

    def test_listing_deal_scoring_and_verdicts(self) -> None:
        inv = [
            {
                "id": 1,
                "name": "Alt-Linse",
                "category": "Objektiv",
                "estimated_private_price": 600.0,
                "estimated_tradein_price": 500.0,
                "selling_channel": "Privat",
                "status": "geplant",
                "usage_frequency": "nie",
                "is_legacy_model": 0,
                "expected_days_to_sell": 10,
            }
        ]
        wish = [
            {
                "id": 10,
                "name": "Wunsch-Linse",
                "category": "Objektiv",
                "priority": 1,
                "target_price": 800.0,
                "market_avg_price": 900.0,
                "max_shutter_count": 20000,
                "linked_inventory_ids": json.dumps([1]),
                "status": "aktiv",
            }
        ]
        listings = [
            {
                "id": 100,
                "wishlist_item_id": 10,
                "title": "Top Schnäppchen",
                "platform": "Kleinanzeigen",
                "seller_type": "Privat",
                "price": 350.0,
                "shipping": 5.0,
                "condition": "Wie neu",
                "status": "neu",
            },
            {
                "id": 101,
                "wishlist_item_id": 10,
                "title": "Guter Deal braucht erst Verkauf",
                "platform": "DSLR-Forum",
                "seller_type": "Privat",
                "price": 760.0,
                "shipping": 0.0,
                "condition": "Wie neu",
                "status": "neu",
            },
            {
                "id": 102,
                "wishlist_item_id": 10,
                "title": "Zu viele Auslösungen",
                "platform": "eBay.de",
                "seller_type": "Privat",
                "price": 750.0,
                "shipping": 0.0,
                "condition": "Gut",
                "shutter_count": 45000,
                "status": "neu",
            },
        ]
        full = run_full_analysis(inv, wish, listings, self.settings, now=self.now)
        by_id = {x["id"]: x for x in full["listings"]}
        self.assertEqual(by_id[100]["verdict_code"], "BUY_NOW")
        self.assertEqual(by_id[101]["verdict_code"], "SELL_FIRST_THEN_BUY")
        self.assertEqual(by_id[102]["verdict_code"], "SKIP_OR_WAIT")

        seasonal = get_seasonal_guidance(self.now)
        self.assertEqual(seasonal["current_month"], "Dezember")


class TestMonitorAndParser(unittest.TestCase):
    def test_parse_listing_text_german(self) -> None:
        raw = """Sony Alpha 7 IV Body - Wie neu, OVP
        Nur 6.200 Auslösungen, Preis 1.540 € + 6,99 € Versand
        https://www.kleinanzeigen.de/s-anzeige/sony-a7-iv/12345"""
        parsed = parse_listing_text(raw)
        self.assertEqual(parsed["platform"], "Kleinanzeigen")
        self.assertEqual(parsed["seller_type"], "Privat")
        self.assertEqual(parsed["condition"], "Wie neu")
        self.assertEqual(parsed["price"], 1540.0)
        self.assertEqual(parsed["shipping"], 6.99)
        self.assertEqual(parsed["shutter_count"], 6200)
        self.assertIn("kleinanzeigen.de", parsed["url"])

    def test_parse_rss_feed_filtering(self) -> None:
        rss = b"""<?xml version="1.0" encoding="UTF-8" ?>
        <rss version="2.0"><channel>
          <item>
            <title>Sony A7 IV Body Top Zustand 1550 EUR</title>
            <link>https://example.org/a7iv-1</link>
            <guid>a7iv-1</guid>
          </item>
          <item>
            <title>Sony A7 IV defekt Bastler 1200 EUR</title>
            <link>https://example.org/a7iv-bad</link>
            <guid>a7iv-bad</guid>
          </item>
          <item>
            <title>Sony A7 IV OVP Karton 30 EUR</title>
            <link>https://example.org/a7iv-box</link>
            <guid>a7iv-box</guid>
          </item>
        </channel></rss>"""
        watch = {
            "min_price": 500,
            "max_price": 1700,
            "exclude_keywords": "defekt, bastler, karton",
            "platform": "RSS/Feed",
        }
        items = parse_feed_payload(rss, "application/rss+xml", watch)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["price"], 1550.0)

    def test_platform_links(self) -> None:
        links = build_platform_links("Sony A7 IV", min_price=1000, max_price=1700)
        self.assertGreaterEqual(len(links), 5)
        self.assertTrue(any("kleinanzeigen.de" in l["url"] for l in links))
        self.assertTrue(any("mpb.com" in l["url"] for l in links))

    def test_record_listing_emits_price_drop_alert(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.db"
            init_db(db_path, seed_demo=False)
            conn = get_connection(db_path)
            try:
                conn.execute(
                    "INSERT INTO wishlist_items (name, target_price, market_avg_price, created_at) VALUES ('A7 IV', 1600, 1750, '2026-12-01')"
                )
                wish_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                lid, created = record_listing_and_alert(
                    conn,
                    {
                        "wishlist_item_id": wish_id,
                        "title": "Sony A7 IV",
                        "platform": "Kleinanzeigen",
                        "price": 1650.0,
                        "external_id": "ext-1",
                    },
                )
                self.assertTrue(created)
                # Now price drops to 1550 (triggers price_drop alert)
                lid2, created2 = record_listing_and_alert(
                    conn,
                    {
                        "wishlist_item_id": wish_id,
                        "title": "Sony A7 IV",
                        "platform": "Kleinanzeigen",
                        "price": 1550.0,
                        "external_id": "ext-1",
                    },
                )
                self.assertEqual(lid, lid2)
                self.assertFalse(created2)
                alerts = conn.execute("SELECT * FROM alerts").fetchall()
                self.assertTrue(any(a["type"] == "price_drop" for a in alerts))
            finally:
                conn.close()

    def test_parse_ebay_sold_text(self) -> None:
        pasted = """
        Verkauft  10. Dez. 2026
        Sony Alpha 7 III Gehäuse
        EUR 1.020,00
        + EUR 6,99 Versand
        Verkauft  08. Dez. 2026
        Sony A7 III Body OVP
        EUR 980,00
        Kostenloser Versand
        Verkauft  07. Dez. 2026
        Sony A7 III Defekt Bastler
        EUR 450,00
        """
        parsed_text = parse_ebay_sold_text(pasted, min_price=400)
        self.assertEqual(len(parsed_text), 2)
        self.assertEqual(parsed_text[0]["sold_price"], 1020.0)
        self.assertEqual(parsed_text[0]["shipping"], 6.99)
        self.assertEqual(parsed_text[1]["sold_price"], 980.0)
        self.assertEqual(parsed_text[1]["shipping"], 0.0)


class TestHTTPAPI(unittest.TestCase):
    def test_api_dashboard_and_crud(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "api.db"
            state = GearRadarState(db_path=db_path)
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash = json.loads(resp.read().decode("utf-8"))
                self.assertIn("budget", dash)
                self.assertGreater(len(dash["inventory"]), 0)
                self.assertGreater(len(dash["wishlist"]), 0)

                # Test parse-listing endpoint
                req = urllib.request.Request(
                    f"{base}/api/parse-listing",
                    data=json.dumps({"text": "Tamron 28-75 G2 Sony 590 € Wie neu"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req) as resp:
                    parsed = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(parsed["price"], 590.0)

                # Test clear demo
                req_clear = urllib.request.Request(
                    f"{base}/api/demo/clear", data=b"{}", headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(req_clear) as resp:
                    self.assertEqual(resp.status, 200)

                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash_empty = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(dash_empty["inventory"]), 0)
                self.assertFalse(dash_empty["settings"]["is_demo"])

                # Test creating and updating wishlist item without market_avg_price
                req_w = urllib.request.Request(
                    f"{base}/api/wishlist",
                    data=json.dumps({
                        "name": "Fujifilm X-T5",
                        "target_price": 1300,
                        "market_avg_price": "",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_w) as resp:
                    wid = json.loads(resp.read().decode("utf-8"))["id"]

                # Add two listings for X-T5 (1400 and 1500 -> mean 1450)
                for p in (1400, 1500):
                    req_l = urllib.request.Request(
                        f"{base}/api/listings",
                        data=json.dumps({
                            "wishlist_item_id": wid,
                            "title": f"Fuji X-T5 {p}",
                            "price": p,
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req_l) as resp:
                        self.assertEqual(resp.status, 201)

                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash_auto = json.loads(resp.read().decode("utf-8"))
                w_item = dash_auto["wishlist"][0]
                self.assertTrue(w_item["market_avg_is_auto"])
                self.assertEqual(w_item["manual_market_avg_price"], 0.0)
                self.assertEqual(w_item["market_avg_price"], 1450.0)

                # Clear manual override via PUT with empty market_avg_price
                req_put = urllib.request.Request(
                    f"{base}/api/wishlist/{wid}",
                    data=json.dumps({"name": "Fujifilm X-T5", "target_price": 1280, "market_avg_price": ""}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="PUT",
                )
                with urllib.request.urlopen(req_put) as resp:
                    self.assertEqual(resp.status, 200)

                # Test inventory auto trade-in by condition (create & edit without estimated_tradein_price)
                est_mint = estimate_tradein_for_condition(1000.0, "Wie neu", "Objektiv")["best_price"]
                est_good = estimate_tradein_for_condition(1000.0, "Gut", "Objektiv")["best_price"]
                self.assertGreater(est_mint, est_good)

                req_inv = urllib.request.Request(
                    f"{base}/api/inventory",
                    data=json.dumps({
                        "name": "Sony 24-105mm f/4 G",
                        "category": "Objektiv",
                        "condition": "Wie neu",
                        "estimated_private_price": 800,
                        "estimated_tradein_price": "",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_inv) as resp:
                    iid = json.loads(resp.read().decode("utf-8"))["id"]

                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash_inv = json.loads(resp.read().decode("utf-8"))
                inv_item = dash_inv["inventory"][0]
                self.assertTrue(inv_item["tradein_is_auto"])
                self.assertEqual(inv_item["manual_tradein_price"], 0.0)
                self.assertGreater(inv_item["tradein_net"], 600.0)
                self.assertGreater(len(inv_item["tradein_links"]), 0)

                # Edit condition to Gut -> auto trade-in recalculates lower
                req_inv_put = urllib.request.Request(
                    f"{base}/api/inventory/{iid}",
                    data=json.dumps({
                        "condition": "Gut",
                        "estimated_tradein_price": "",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="PUT",
                )
                with urllib.request.urlopen(req_inv_put) as resp:
                    self.assertEqual(resp.status, 200)

                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash_inv2 = json.loads(resp.read().decode("utf-8"))
                self.assertLess(dash_inv2["inventory"][0]["tradein_net"], inv_item["tradein_net"])

                # Test eBay Sold import driving inventory private + trade-in price when left blank
                req_inv_blank = urllib.request.Request(
                    f"{base}/api/inventory",
                    data=json.dumps({
                        "name": "Sigma 35mm 1.4",
                        "category": "Objektiv",
                        "condition": "Sehr gut",
                        "estimated_private_price": "",
                        "estimated_tradein_price": "",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_inv_blank) as resp:
                    iid_blank = json.loads(resp.read().decode("utf-8"))["id"]

                # Test 55 items -> capped to 50 and mean used as average selling price
                bulk_lines = "\n".join(
                    [f"Sigma 35mm 1.4 Art {500 + (i % 3) * 30} €" for i in range(55)]
                )
                req_sold = urllib.request.Request(
                    f"{base}/api/ebay-sold/import",
                    data=json.dumps({
                        "target_type": "inventory",
                        "target_id": iid_blank,
                        "query": "Sigma 35mm 1.4",
                        "text": "Sigma 35mm 1.4 Art 500 €\nSigma 35mm 1.4 DG DN 560 €\nSigma 35mm 1.4 Defekt 100 €",
                        "min_price": 200,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_sold) as resp:
                    sold_res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(sold_res["count"], 2)
                self.assertEqual(sold_res["stats"]["mean"], 530.0)
                self.assertEqual(len(parse_ebay_sold_text(bulk_lines, min_price=200)), 50)

                with urllib.request.urlopen(f"{base}/api/dashboard") as resp:
                    dash_sold = json.loads(resp.read().decode("utf-8"))
                auto_inv = next(x for x in dash_sold["inventory"] if x["id"] == iid_blank)
                self.assertTrue(auto_inv["private_is_auto"])
                self.assertEqual(auto_inv["private_net"], 530.0)
                self.assertGreater(auto_inv["tradein_net"], 300.0)
            finally:
                server.shutdown()
                server.server_close()

    def test_rebuy_extraction_matching_and_scraped_tradein_lookup(self) -> None:
        sample_html = (
            'window.__DATA__ = {"searchResponse":{"products":{"docs":['
            '{"name":"Kamerabuch Fujifilm X-T3","variants":[{"label":"A1","purchasePrice":25,"price":649}]},'
            '{"name":"Fujifilm X-T3 Systemkamera Body silber","variants":[{"label":"A2","purchasePrice":47447,"price":69499}]},'
            '{"name":"Fujifilm X-T3 Systemkamera Body schwarz","variants":[{"label":"A2","purchasePrice":41984,"price":68999}]},'
            '{"name":"Sigma C 18-50 mm F2.8 DC DN (Sony E-mount Anschluss) schwarz","variants":[{"label":"A1","purchasePrice":29404,"price":48199}]}'
            ']}}};'
        )
        docs = extract_rebuy_docs(sample_html)
        self.assertEqual(len(docs), 4)

        matched_xt3 = match_rebuy_doc("Fuji Xt3", docs)
        self.assertIsNotNone(matched_xt3)
        self.assertEqual(matched_xt3["name"], "Fujifilm X-T3 Systemkamera Body schwarz")

        # Explicit Fujifilm X mount request must reject Sony E-mount result
        self.assertIsNone(match_rebuy_doc("SIGMA 18–50mm F2.8 DC DN (FUJIFILM X MOUNT)", docs))

        cache = {
            "items": {
                "fuji xt3": {
                    "name": "Fuji Xt3",
                    "matched_title": "Fujifilm X-T3 Systemkamera Body schwarz",
                    "portal": "Rebuy",
                    "url": "https://www.rebuy.de/verkaufen/suche?query=Fujifilm%20X-T3",
                    "conditions": {"Sehr gut": 419.84},
                }
            }
        }
        scraped = lookup_scraped_tradein("Fuji Xt3", "Sehr gut", cache)
        self.assertIsNotNone(scraped)
        self.assertEqual(scraped["price"], 419.84)

        res = analyze_inventory(
            [
                {
                    "id": 6,
                    "name": "Fuji Xt3",
                    "category": "Kamera",
                    "condition": "Sehr gut",
                    "estimated_private_price": 600.0,
                    "estimated_tradein_price": 0.0,
                    "status": "geplant",
                },
                {
                    "id": 7,
                    "name": "SIGMA 18–50mm F2.8 DC DN (FUJIFILM X MOUNT)",
                    "category": "Kamera",
                    "condition": "Wie neu",
                    "estimated_private_price": 400.0,
                    "estimated_tradein_price": 0.0,
                    "status": "geplant",
                },
            ],
            {"current_budget": 0, "monthly_savings": 100, "safety_buffer": 0},
            tradein_cache=cache,
        )
        by_id = {x["id"]: x for x in res["items"]}
        self.assertTrue(by_id[6]["tradein_is_scraped"])
        self.assertEqual(by_id[6]["tradein_net"], 419.84)
        self.assertEqual(by_id[6]["tradein_best_portal"], "Rebuy")
        self.assertFalse(by_id[7]["tradein_is_scraped"])
        self.assertEqual(by_id[7]["tradein_net"], 325.0)

    def test_calumet_jsonld_extraction_and_buy_price_lookup(self) -> None:
        sample_calumet = '''
        <script type="application/ld+json">
        {
          "@type": "ItemList",
          "itemListElement": [
            {"@type":"ListItem","item":{"@type":"Product","name":"Sony Alpha 7S III","url":"/product/sony-alpha-7s-iii","offers":{"price":4199,"availability":"https://schema.org/InStock"}}},
            {"@type":"ListItem","item":{"@type":"Product","name":"Sony Alpha 7S III gebraucht","url":"/product/sony-alpha-7s-iii/gebraucht","offers":{"price":2409,"availability":"https://schema.org/InStock"}}},
            {"@type":"ListItem","item":{"@type":"Product","name":"Sigma 24-70mm F2.8 DG DN Art für Sony E-Mount gebraucht","url":"/product/sigma-24-70/gebraucht","offers":{"price":619,"availability":"https://schema.org/InStock"}}},
            {"@type":"ListItem","item":{"@type":"Product","name":"Sigma 24-70mm F2.8 DG DN II Art für Sony E-Mount gebraucht","url":"/product/sigma-24-70-ii/gebraucht","offers":{"price":1099,"availability":"https://schema.org/InStock"}}}
          ]
        }
        </script>
        '''
        cal_items = extract_calumet_items(sample_calumet)
        self.assertEqual(len(cal_items), 4)
        matched_a7s = match_calumet_offers("Sony Alpha 7 S3", cal_items)
        self.assertEqual(matched_a7s["used_offer"]["price"], 2409.0)
        self.assertEqual(matched_a7s["new_offer"]["price"], 4199.0)

        matched_sigma = match_calumet_offers("Sigma 24-70mm F2.8 DG DN Art", cal_items)
        self.assertEqual(matched_sigma["used_offer"]["price"], 619.0)

        buy_cache = {
            "items": {
                "sony alpha 7 s3": {
                    "name": "Sony Alpha 7 S3",
                    "used_offers": [{"portal": "Calumet Gebraucht", "price": 2409.0, "url": "https://www.calumet.de/product/sony-alpha-7s-iii/gebraucht"}],
                    "new_price": 4199.0,
                    "new_portal": "Calumet",
                    "new_url": "https://www.calumet.de/product/sony-alpha-7s-iii",
                }
            }
        }
        inv_res = analyze_inventory([], {"current_budget": 0, "monthly_savings": 100, "safety_buffer": 0}, tradein_cache={"items": {}})
        wish_res = analyze_wishlist(
            [{"id": 5, "name": "Sony Alpha 7 S3", "priority": 1, "target_price": 2000.0, "market_avg_price": 0.0, "new_price": 0.0, "status": "aktiv"}],
            inv_res,
            {"current_budget": 0, "monthly_savings": 100, "safety_buffer": 0},
            buy_cache=buy_cache,
        )
        w5 = wish_res["items"][0]
        self.assertTrue(w5["buy_is_scraped"])
        self.assertEqual(w5["market_avg_price"], 2409.0)
        self.assertEqual(w5["new_price"], 4199.0)
        self.assertGreater(w5["savings_vs_new_pct"], 50.0)

    def test_zero_pct_financing_comparison_and_savings_commitment(self) -> None:
        buy_cache = {
            "items": {
                "sony alpha 7 s3": {
                    "name": "Sony Alpha 7 S3",
                    "used_offers": [{"portal": "Calumet Gebraucht", "price": 2409.0, "url": "https://www.calumet.de/product/sony-alpha-7s-iii/gebraucht"}],
                    "new_price": 4199.0,
                }
            }
        }
        inv_res = analyze_inventory([], {"current_budget": 0, "monthly_savings": 100, "safety_buffer": 0}, tradein_cache={"items": {}})
        # Barkauf mode still computes comparison using 24m/36m auto fit + break-even
        wish_res = analyze_wishlist(
            [
                {"id": 5, "name": "Sony Alpha 7 S3", "priority": 1, "target_price": 2000.0, "financing_months": 0, "status": "aktiv"},
                {"id": 6, "name": "Sigma 24-70mm", "priority": 2, "target_price": 700.0, "financing_months": 0, "status": "aktiv"},
            ],
            inv_res,
            {"current_budget": 0, "monthly_savings": 100, "safety_buffer": 0, "warranty_risk_premium_pct": 10},
            buy_cache=buy_cache,
        )
        fc = wish_res["items"][0]["financing_comparison"]
        self.assertIsNotNone(fc)
        self.assertEqual(fc["months"], 36)  # 2409/24=100.38 > 100 -> 36m=66.92 <= 100
        self.assertTrue(fc["rate_fits_savings"])
        self.assertEqual(fc["ebay_breakeven_price"], 2190.0)
        self.assertEqual(fc["verdict"], "Abwägen")

        # Active 24m financing reduces remaining savings for item 2
        wish_res_active = analyze_wishlist(
            [
                {"id": 5, "name": "Sony Alpha 7 S3", "priority": 1, "target_price": 2000.0, "financing_months": 24, "status": "aktiv"},
                {"id": 6, "name": "Sigma 24-70mm", "priority": 2, "target_price": 700.0, "financing_months": 0, "status": "aktiv"},
            ],
            inv_res,
            {"current_budget": 0, "monthly_savings": 150, "safety_buffer": 0, "warranty_risk_premium_pct": 10},
            buy_cache=buy_cache,
        )
        self.assertEqual(wish_res_active["items"][0]["standalone_days"], 0)
        self.assertIn("Sofort", wish_res_active["items"][0]["standalone_date"])
        # Remaining savings for Sigma: 150 - 100.38 = 49.62 -> 700/49.62 ~ 14.1 months
        self.assertGreater(wish_res_active["items"][1]["standalone_days"], 400)

    def test_calumet_condition_tier_parsing(self) -> None:
        html_out = '''
        <script type="application/ld+json">
        {"@type":"Product","url":"https://www.calumet.de/product/sony-alpha-7s-iii/gebraucht/wie-neu/123","offers":{"price":"2829","availability":"https://schema.org/OutOfStock"}}
        </script>
        '''
        html_in = '''
        <script type="application/ld+json">
        {"@type":"Product","url":"https://www.calumet.de/product/sony-alpha-7s-iii/gebraucht/sehr-gut/456","offers":{"price":"2719","availability":"https://schema.org/InStock"}}
        </script>
        '''
        p_out = extract_calumet_product_offer(html_out)
        self.assertIsNotNone(p_out)
        self.assertFalse(p_out["in_stock"])
        self.assertEqual(p_out["condition"], "Wie neu")

        p_in = extract_calumet_product_offer(html_in)
        self.assertIsNotNone(p_in)
        self.assertTrue(p_in["in_stock"])
        self.assertEqual(p_in["condition"], "Sehr gut")
        self.assertEqual(p_in["price"], 2719.0)


if __name__ == "__main__":
    unittest.main()
