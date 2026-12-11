"""FrappeERPClient — a guarded ERPNext / Frappe REST client.

This talks to a live ERPNext instance over its REST API using token auth
(``api_key``/``api_secret``). It is **read-only**: it only issues GET requests.

The ``requests`` dependency is imported lazily inside ``__init__`` so importing
this module never pulls in a third-party package. ERPilot only constructs a
``FrappeERPClient`` when a base URL and credentials are configured; otherwise it
uses the bundled :class:`~erpilot.erp.mock_client.MockERPClient`.

Field mapping follows ERPNext DocTypes:
  * Customer           -> get_customers()
  * Item + Bin         -> get_items() / get_stock()
  * Sales Order        -> get_sales_orders()
  * Sales Invoice      -> get_invoices()
  * Payment Entry      -> get_payments()
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional


class FrappeERPClient:
    """Read-only ERPNext REST client. Requires ``requests`` and credentials."""

    name = "FrappeERPClient"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        api_secret: str,
        timeout: int = 20,
    ) -> None:
        if not base_url or not api_key or not api_secret:
            raise RuntimeError(
                "FrappeERPClient needs ERPNEXT_URL, ERPNEXT_API_KEY and "
                "ERPNEXT_API_SECRET (see .env.example)."
            )
        try:
            import requests  # noqa: F401  (guarded, lazy)
        except Exception as exc:  # pragma: no cover - needs real dep
            raise RuntimeError(
                "The 'requests' package is required for the live ERPNext "
                "client. Install it with: pip install requests"
            ) from exc

        self._requests = requests
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"token {api_key}:{api_secret}",
            "Accept": "application/json",
        })

    # -- low-level helpers ------------------------------------------------

    def _get_list(self, doctype: str, fields: List[str], filters=None,
                  limit: int = 0) -> List[Dict]:  # pragma: no cover - needs live ERP
        import json as _json

        params = {"fields": _json.dumps(fields)}
        if filters:
            params["filters"] = _json.dumps(filters)
        if limit:
            params["limit_page_length"] = str(limit)
        url = f"{self.base_url}/api/resource/{doctype.replace(' ', '%20')}"
        resp = self._session.get(url, params=params, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json().get("data", [])

    def as_of(self) -> date:
        return datetime.now().date()

    # -- interface methods (live) ----------------------------------------

    def get_customers(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Customer", ["name", "customer_name",
                                           "email_id", "customer_group"])
        return [
            {"id": r.get("name"), "name": r.get("customer_name") or r.get("name"),
             "email": r.get("email_id"), "segment": r.get("customer_group")}
            for r in rows
        ]

    def get_items(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Item", ["item_code", "item_name",
                                        "valuation_rate", "standard_rate"])
        stock = {s["sku"]: s for s in self.get_stock()}
        out = []
        for r in rows:
            sku = r.get("item_code")
            s = stock.get(sku, {})
            out.append({
                "sku": sku,
                "name": r.get("item_name") or sku,
                "stock_qty": s.get("stock_qty", 0),
                "reorder_level": s.get("reorder_level", 0),
                "cost": r.get("valuation_rate") or 0.0,
                "price": r.get("standard_rate") or 0.0,
            })
        return out

    def get_stock(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Bin", ["item_code", "actual_qty",
                                       "reorder_level", "warehouse"])
        return [
            {"sku": r.get("item_code"), "stock_qty": r.get("actual_qty", 0),
             "reorder_level": r.get("reorder_level", 0),
             "warehouse": r.get("warehouse")}
            for r in rows
        ]

    def get_sales_orders(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Sales Order", ["name", "customer",
                                              "transaction_date", "grand_total"])
        return [
            {"so_no": r.get("name"), "customer_id": r.get("customer"),
             "date": r.get("transaction_date"), "grand_total": r.get("grand_total", 0.0),
             "items": []}
            for r in rows
        ]

    def get_invoices(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Sales Invoice", ["name", "customer",
                                               "posting_date", "due_date",
                                               "grand_total", "outstanding_amount",
                                               "status"])
        return [
            {"invoice_no": r.get("name"), "customer_id": r.get("customer"),
             "posting_date": r.get("posting_date"), "due_date": r.get("due_date"),
             "grand_total": r.get("grand_total", 0.0),
             "outstanding_amount": r.get("outstanding_amount", 0.0),
             "status": r.get("status")}
            for r in rows
        ]

    def get_payments(self) -> List[Dict]:  # pragma: no cover - needs live ERP
        rows = self._get_list("Payment Entry", ["name", "party",
                                               "posting_date", "paid_amount"])
        return [
            {"payment_no": r.get("name"), "customer_id": r.get("party"),
             "date": r.get("posting_date"), "amount": r.get("paid_amount", 0.0),
             "invoice_no": None}
            for r in rows
        ]

    # -- shared helpers ---------------------------------------------------

    def customer_name(self, customer_id: str) -> str:  # pragma: no cover
        for c in self.get_customers():
            if c.get("id") == customer_id:
                return c.get("name", customer_id)
        return customer_id

    def item_by_sku(self, sku: str) -> Optional[Dict]:  # pragma: no cover
        for item in self.get_items():
            if item.get("sku") == sku:
                return item
        return None

    def status(self) -> Dict:  # pragma: no cover - needs live ERP
        return {"name": self.name, "mode": f"live ERPNext @ {self.base_url}",
                "as_of": str(self.as_of())}
