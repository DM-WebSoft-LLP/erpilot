"""Tests for ERPilot — all pass on stdlib Python 3.9+ with the mock client.

Runnable two ways:
    python3 -m pytest tests/
    python3 tests/test_erpilot.py
"""
from __future__ import annotations

import os
import sys
import unittest

# Make the repo root importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from erpilot import __version__
from erpilot.config import load_config, money
from erpilot.engine import MockEngine, get_engine
from erpilot.erp.mock_client import MockERPClient
from erpilot.router import Router
from erpilot.skills import analytics, anomalies, documents, extract


CONFIG = load_config("does-not-exist.json")


class TestVersion(unittest.TestCase):
    def test_version_string(self):
        self.assertEqual(__version__, "0.1.0")


class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.client = MockERPClient()

    def test_overdue_receivables_total(self):
        data = analytics.overdue_receivables(self.client)
        # 4200 + 8800 + 15600 + 2650 + 1980 + 2450
        self.assertEqual(data["total"], 35680.00)
        self.assertEqual(data["count"], 6)
        # Sorted most-overdue first.
        self.assertEqual(data["rows"][0]["invoice_no"], "INV-2026-0004")
        self.assertEqual(data["rows"][0]["days_overdue"], 93)

    def test_overdue_excludes_future_and_paid(self):
        data = analytics.overdue_receivables(self.client)
        nos = {r["invoice_no"] for r in data["rows"]}
        self.assertNotIn("INV-2026-0003", nos)  # due in the future
        self.assertNotIn("INV-2026-0006", nos)  # paid

    def test_top_customers_ranking(self):
        data = analytics.top_customers_by_revenue(self.client, limit=5)
        self.assertEqual(len(data["rows"]), 5)
        self.assertEqual(data["rows"][0]["customer"], "Bluejay Interiors")
        self.assertEqual(data["rows"][0]["revenue"], 15600.00)
        self.assertEqual(data["rows"][1]["customer"], "Northwind Traders")
        self.assertEqual(data["rows"][1]["revenue"], 12900.00)

    def test_low_stock_items(self):
        data = analytics.low_stock_items(self.client)
        skus = {r["sku"] for r in data["rows"]}
        self.assertEqual(skus, {"SKU-100", "SKU-102", "SKU-103", "SKU-106", "SKU-109"})

    def test_slow_moving_skus(self):
        data = analytics.slow_moving_skus(self.client, days=90)
        skus = {r["sku"] for r in data["rows"]}
        # SKU-100 last ordered 2026-09-02 (outside 90d); SKU-106 never ordered.
        self.assertEqual(skus, {"SKU-100", "SKU-106"})

    def test_unpaid_over_days(self):
        data = analytics.unpaid_invoices_over(self.client, days=60)
        nos = {r["invoice_no"] for r in data["rows"]}
        self.assertIn("INV-2026-0004", nos)
        self.assertIn("INV-2026-0002", nos)
        self.assertNotIn("INV-2026-0010", nos)  # posted this month

    def test_sales_this_month(self):
        data = analytics.sales_this_month(self.client)
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["total"], 10800.00)

    def test_item_margin(self):
        tamper = self.client.item_by_sku("SKU-106")
        self.assertLess(analytics.item_margin(tamper), 0)  # sells below cost
        filters = self.client.item_by_sku("SKU-105")
        self.assertAlmostEqual(analytics.item_margin(filters), 12.5, places=1)


class TestAnomalies(unittest.TestCase):
    def setUp(self):
        self.client = MockERPClient()
        self.flags = anomalies.scan(self.client, CONFIG)

    def test_finds_negative_margin(self):
        margin = [f for f in self.flags if f.category == "margin" and f.severity == "high"]
        self.assertTrue(any(f.ref == "SKU-106" for f in margin))

    def test_finds_duplicate_invoice(self):
        dq = [f for f in self.flags if f.category == "data_quality"]
        self.assertEqual(len(dq), 1)
        self.assertEqual(dq[0].ref, "INV-2026-0009")

    def test_finds_overdue_and_stock(self):
        cats = {f.category for f in self.flags}
        self.assertIn("receivables", cats)
        self.assertIn("stock", cats)

    def test_summary_counts(self):
        summary = anomalies.summarize(self.flags)
        self.assertEqual(summary["total"], len(self.flags))
        self.assertGreater(summary["by_severity"].get("high", 0), 0)


class TestDocuments(unittest.TestCase):
    def setUp(self):
        self.client = MockERPClient()

    def test_reminder_targets_oldest_overdue(self):
        draft = documents.draft_payment_reminder(self.client, config=CONFIG)
        self.assertTrue(draft["found"])
        self.assertEqual(draft["invoice_no"], "INV-2026-0004")
        self.assertEqual(draft["customer"], "Bluejay Interiors")
        self.assertIn("15,600", draft["body"])
        self.assertIn("93 days", draft["body"])

    def test_reminder_specific_invoice(self):
        draft = documents.draft_payment_reminder(
            self.client, invoice_no="INV-2026-0002", config=CONFIG)
        self.assertTrue(draft["found"])
        self.assertEqual(draft["customer"], "Northwind Traders")

    def test_reorder_list_quantities(self):
        draft = documents.draft_reorder_list(self.client, CONFIG)
        by_sku = {r["sku"]: r for r in draft["rows"]}
        # target = reorder_level * 2; order_qty = target - on_hand.
        self.assertEqual(by_sku["SKU-103"]["order_qty"], 45)  # 50 - 5
        self.assertEqual(by_sku["SKU-106"]["order_qty"], 28)  # 30 - 2
        self.assertGreater(draft["total_cost"], 0)


class TestExtract(unittest.TestCase):
    def setUp(self):
        self.client = MockERPClient()

    def test_parses_lines_and_customer(self):
        text = ("From: Northwind Traders\n"
                "  10 x Cold Brew Concentrate 1L\n"
                "  3 Single-Origin Beans 1kg\n")
        order = extract.parse_order_text(text, self.client)
        self.assertEqual(order.customer_name, "Northwind Traders")
        self.assertEqual(len(order.lines), 2)
        line = order.lines[0]
        self.assertEqual(line.sku, "SKU-101")
        self.assertEqual(line.qty, 10)
        self.assertEqual(line.amount, 110.00)  # 10 * 11.00
        self.assertEqual(order.total(), 110.00 + 3 * 42.00)

    def test_propose_create_is_read_only(self):
        order = extract.parse_order_text("5 Glass Carafe 1.5L", self.client)
        result = extract.propose_create(order, CONFIG)
        self.assertFalse(result["performed"])
        self.assertFalse(result["write_enabled"])

    def test_unmatched_line_warns(self):
        order = extract.parse_order_text("7 Unobtanium Widgets", self.client)
        self.assertTrue(any("match" in w.lower() for w in order.warnings))


class TestEngineRouting(unittest.TestCase):
    def setUp(self):
        self.engine = MockEngine(CONFIG)

    def test_routes_overdue(self):
        self.assertEqual(self.engine.route("what's overdue?").name, "overdue_receivables")

    def test_routes_top_customers_with_limit(self):
        intent = self.engine.route("top 3 customers by revenue")
        self.assertEqual(intent.name, "top_customers")
        self.assertEqual(intent.params.get("limit"), 3)

    def test_routes_low_stock(self):
        self.assertEqual(self.engine.route("which skus are running low?").name, "low_stock")

    def test_routes_slow_moving(self):
        self.assertEqual(self.engine.route("what inventory is slow-moving").name, "slow_moving")

    def test_routes_unpaid_with_days(self):
        intent = self.engine.route("unpaid invoices older than 45 days")
        self.assertEqual(intent.name, "unpaid_invoices")
        self.assertEqual(intent.params.get("days"), 45)

    def test_routes_anomalies(self):
        self.assertEqual(self.engine.route("scan for anomalies").name, "anomalies")

    def test_routes_draft_reminder(self):
        self.assertEqual(
            self.engine.route("draft a payment reminder for the oldest invoice").name,
            "draft_reminder")

    def test_routes_reorder(self):
        self.assertEqual(self.engine.route("draft a reorder list").name, "reorder_list")

    def test_get_engine_returns_mock_without_key(self):
        saved = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            self.assertIsInstance(get_engine(CONFIG), MockEngine)
        finally:
            if saved is not None:
                os.environ["ANTHROPIC_API_KEY"] = saved


class TestRouter(unittest.TestCase):
    def setUp(self):
        self.router = Router(MockERPClient(), MockEngine(CONFIG), CONFIG)

    def test_answer_overdue_has_table(self):
        answer = self.router.answer("what are my overdue receivables?")
        self.assertEqual(answer.intent, "overdue_receivables")
        self.assertIsNotNone(answer.table)
        self.assertIn("35,680", answer.text)

    def test_answer_extract_via_payload(self):
        answer = self.router.answer("extract this order", payload="4 Glass Carafe 1.5L")
        self.assertEqual(answer.intent, "extract_order")
        self.assertIn("Proposed Sales Order", answer.render())
        self.assertIn("NOT", answer.render())

    def test_help_fallback(self):
        answer = self.router.answer("tell me a joke")
        self.assertEqual(answer.intent, "help")


class TestConfig(unittest.TestCase):
    def test_write_disabled_by_default(self):
        self.assertFalse(CONFIG["write_enabled"])

    def test_money_format(self):
        self.assertEqual(money(1234.5, CONFIG), "$1,234.50")


if __name__ == "__main__":
    unittest.main(verbosity=2)
