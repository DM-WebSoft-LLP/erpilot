"""MockERPClient — a bundled, realistic, deterministic sample ERP dataset.

This is the data behind ``python3 -m erpilot demo``. It is a small wholesale
coffee-equipment distributor, "Lumina Supply Co", running on ERPNext. Numbers
are chosen so the analytics and anomaly skills produce correct, meaningful
results you can verify by hand.

Everything is in-memory and pure stdlib. The "today" used for overdue / recency
calculations is pinned to :data:`AS_OF_DATE` so the demo, tests, and README all
agree regardless of the wall clock.
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List

from erpilot.erp.client import ERPClient

# Pin "today" so overdue math is deterministic and reproducible.
AS_OF_DATE = date(2026, 12, 11)


_CUSTOMERS: List[Dict] = [
    {"id": "CUST-001", "name": "Harbourline Cafe Group", "email": "ap@harbourline.example", "segment": "Hospitality"},
    {"id": "CUST-002", "name": "Northwind Traders", "email": "accounts@northwind.example", "segment": "Wholesale"},
    {"id": "CUST-003", "name": "Summit Fitness Co", "email": "finance@summitfit.example", "segment": "Retail"},
    {"id": "CUST-004", "name": "Bluejay Interiors", "email": "pay@bluejay.example", "segment": "Retail"},
    {"id": "CUST-005", "name": "Orchard Grocers", "email": "ap@orchardgrocers.example", "segment": "Grocery"},
    {"id": "CUST-006", "name": "Vertex Manufacturing", "email": "ap@vertexmfg.example", "segment": "Industrial"},
    {"id": "CUST-007", "name": "Coastal Logistics", "email": "billing@coastallog.example", "segment": "Logistics"},
    {"id": "CUST-008", "name": "Meridian Pharmacy", "email": "accounts@meridianrx.example", "segment": "Healthcare"},
]

# SKUs. ``cost`` is landed cost, ``price`` is the standard selling rate.
# A couple of entries carry deliberate data problems for the anomaly scanner:
#   * SKU-106 sells BELOW cost (negative margin) and is nearly out of stock.
#   * SKU-105 has a razor-thin margin (12.5%).
_ITEMS: List[Dict] = [
    {"sku": "SKU-100", "name": "Ceramic Pour-Over Dripper", "stock_qty": 8,   "reorder_level": 20, "cost": 9.50,  "price": 24.00},
    {"sku": "SKU-101", "name": "Cold Brew Concentrate 1L",  "stock_qty": 140, "reorder_level": 40, "cost": 4.20,  "price": 11.00},
    {"sku": "SKU-102", "name": "Single-Origin Beans 1kg",   "stock_qty": 15,  "reorder_level": 30, "cost": 18.00, "price": 42.00},
    {"sku": "SKU-103", "name": "Reusable Steel Tumbler",    "stock_qty": 5,   "reorder_level": 25, "cost": 6.75,  "price": 19.00},
    {"sku": "SKU-104", "name": "Barista Milk Jug 600ml",    "stock_qty": 60,  "reorder_level": 20, "cost": 7.10,  "price": 16.00},
    {"sku": "SKU-105", "name": "Paper Filters (100pk)",     "stock_qty": 300, "reorder_level": 80, "cost": 2.10,  "price": 2.40},
    {"sku": "SKU-106", "name": "Espresso Tamper 58mm",      "stock_qty": 2,   "reorder_level": 15, "cost": 11.00, "price": 9.50},
    {"sku": "SKU-107", "name": "Glass Carafe 1.5L",         "stock_qty": 48,  "reorder_level": 20, "cost": 8.40,  "price": 22.00},
    {"sku": "SKU-108", "name": "Descaling Tablets (6pk)",   "stock_qty": 220, "reorder_level": 50, "cost": 3.30,  "price": 8.00},
    {"sku": "SKU-109", "name": "Knock Box Deluxe",          "stock_qty": 18,  "reorder_level": 20, "cost": 12.00, "price": 29.00},
]

# Sales orders over the last ~3 months. Used for revenue, "slow-moving" (a SKU
# with no order inside the recency window), and sales-activity analytics.
_SALES_ORDERS: List[Dict] = [
    {"so_no": "SO-2026-0001", "customer_id": "CUST-001", "date": "2026-09-02",
     "items": [{"sku": "SKU-100", "qty": 10, "rate": 24.00}, {"sku": "SKU-108", "qty": 20, "rate": 8.00}]},
    {"so_no": "SO-2026-0002", "customer_id": "CUST-002", "date": "2026-10-05",
     "items": [{"sku": "SKU-101", "qty": 50, "rate": 11.00}, {"sku": "SKU-102", "qty": 10, "rate": 42.00}]},
    {"so_no": "SO-2026-0003", "customer_id": "CUST-003", "date": "2026-10-18",
     "items": [{"sku": "SKU-104", "qty": 15, "rate": 16.00}, {"sku": "SKU-107", "qty": 8, "rate": 22.00}]},
    {"so_no": "SO-2026-0004", "customer_id": "CUST-004", "date": "2026-11-02",
     "items": [{"sku": "SKU-102", "qty": 20, "rate": 42.00}, {"sku": "SKU-101", "qty": 30, "rate": 11.00}]},
    {"so_no": "SO-2026-0005", "customer_id": "CUST-005", "date": "2026-11-15",
     "items": [{"sku": "SKU-105", "qty": 100, "rate": 2.40}, {"sku": "SKU-108", "qty": 30, "rate": 8.00}]},
    {"so_no": "SO-2026-0006", "customer_id": "CUST-006", "date": "2026-11-25",
     "items": [{"sku": "SKU-107", "qty": 12, "rate": 22.00}, {"sku": "SKU-104", "qty": 20, "rate": 16.00}]},
    {"so_no": "SO-2026-0007", "customer_id": "CUST-001", "date": "2026-12-01",
     "items": [{"sku": "SKU-101", "qty": 40, "rate": 11.00}, {"sku": "SKU-109", "qty": 5, "rate": 29.00}]},
    {"so_no": "SO-2026-0008", "customer_id": "CUST-007", "date": "2026-12-06",
     "items": [{"sku": "SKU-102", "qty": 8, "rate": 42.00}, {"sku": "SKU-103", "qty": 10, "rate": 19.00}]},
]

# Sales invoices. ``outstanding_amount`` drives receivables; ``due_date`` drives
# overdue. INV-2026-0009 appears TWICE on purpose (a classic double-entry) for
# the duplicate-invoice anomaly; the duplicate is already paid (outstanding 0)
# so it does not distort receivables — only the data-quality flag fires.
_INVOICES: List[Dict] = [
    {"invoice_no": "INV-2026-0001", "customer_id": "CUST-001", "posting_date": "2026-09-15", "due_date": "2026-10-15", "grand_total": 4200.00,  "outstanding_amount": 4200.00,  "status": "Overdue"},
    {"invoice_no": "INV-2026-0002", "customer_id": "CUST-002", "posting_date": "2026-10-01", "due_date": "2026-10-31", "grand_total": 8800.00,  "outstanding_amount": 8800.00,  "status": "Overdue"},
    {"invoice_no": "INV-2026-0003", "customer_id": "CUST-003", "posting_date": "2026-11-20", "due_date": "2026-12-20", "grand_total": 3100.00,  "outstanding_amount": 3100.00,  "status": "Unpaid"},
    {"invoice_no": "INV-2026-0004", "customer_id": "CUST-004", "posting_date": "2026-08-10", "due_date": "2026-09-09", "grand_total": 15600.00, "outstanding_amount": 15600.00, "status": "Overdue"},
    {"invoice_no": "INV-2026-0005", "customer_id": "CUST-005", "posting_date": "2026-11-01", "due_date": "2026-12-01", "grand_total": 2450.00,  "outstanding_amount": 2450.00,  "status": "Overdue"},
    {"invoice_no": "INV-2026-0006", "customer_id": "CUST-006", "posting_date": "2026-11-10", "due_date": "2026-12-10", "grand_total": 9200.00,  "outstanding_amount": 0.00,     "status": "Paid"},
    {"invoice_no": "INV-2026-0007", "customer_id": "CUST-001", "posting_date": "2026-10-20", "due_date": "2026-11-19", "grand_total": 5300.00,  "outstanding_amount": 2650.00,  "status": "Overdue"},
    {"invoice_no": "INV-2026-0008", "customer_id": "CUST-007", "posting_date": "2026-12-05", "due_date": "2027-01-04", "grand_total": 6700.00,  "outstanding_amount": 6700.00,  "status": "Unpaid"},
    {"invoice_no": "INV-2026-0009", "customer_id": "CUST-008", "posting_date": "2026-09-28", "due_date": "2026-10-28", "grand_total": 1980.00,  "outstanding_amount": 1980.00,  "status": "Overdue"},
    {"invoice_no": "INV-2026-0010", "customer_id": "CUST-002", "posting_date": "2026-12-01", "due_date": "2026-12-31", "grand_total": 4100.00,  "outstanding_amount": 4100.00,  "status": "Unpaid"},
    # --- Duplicate of INV-2026-0009 (data-entry error; already settled) ------
    {"invoice_no": "INV-2026-0009", "customer_id": "CUST-008", "posting_date": "2026-09-29", "due_date": "2026-10-29", "grand_total": 1980.00,  "outstanding_amount": 0.00,     "status": "Paid"},
]

_PAYMENTS: List[Dict] = [
    {"payment_no": "PAY-2026-0001", "customer_id": "CUST-006", "date": "2026-12-08", "amount": 9200.00, "invoice_no": "INV-2026-0006"},
    {"payment_no": "PAY-2026-0002", "customer_id": "CUST-001", "date": "2026-11-25", "amount": 2650.00, "invoice_no": "INV-2026-0007"},
    {"payment_no": "PAY-2026-0003", "customer_id": "CUST-008", "date": "2026-10-30", "amount": 1980.00, "invoice_no": "INV-2026-0009"},
]


class MockERPClient(ERPClient):
    """Deterministic, stdlib-only ERP data source. Great for demos and tests."""

    name = "MockERPClient"

    def __init__(self, as_of: date = AS_OF_DATE) -> None:
        self._as_of = as_of

    def as_of(self) -> date:
        return self._as_of

    # Return copies so skills can never mutate the canonical dataset.
    def get_customers(self) -> List[Dict]:
        return [dict(c) for c in _CUSTOMERS]

    def get_items(self) -> List[Dict]:
        return [dict(i) for i in _ITEMS]

    def get_sales_orders(self) -> List[Dict]:
        return [{**so, "items": [dict(li) for li in so["items"]]} for so in _SALES_ORDERS]

    def get_invoices(self) -> List[Dict]:
        return [dict(inv) for inv in _INVOICES]

    def get_payments(self) -> List[Dict]:
        return [dict(p) for p in _PAYMENTS]

    def get_stock(self) -> List[Dict]:
        return [
            {"sku": i["sku"], "name": i["name"], "stock_qty": i["stock_qty"],
             "reorder_level": i["reorder_level"], "warehouse": "Main Store"}
            for i in _ITEMS
        ]

    def status(self) -> Dict:
        return {
            "name": self.name,
            "mode": "mock (bundled sample dataset)",
            "as_of": str(self._as_of),
            "customers": len(_CUSTOMERS),
            "items": len(_ITEMS),
            "sales_orders": len(_SALES_ORDERS),
            "invoices": len(_INVOICES),
        }
