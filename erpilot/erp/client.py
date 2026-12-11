"""The ERPClient interface.

An ``ERPClient`` is a thin, read-only data source over an ERP. It exposes the
handful of document types ERPilot reasons about. Two implementations ship:

  * :class:`~erpilot.erp.mock_client.MockERPClient` — a bundled, deterministic
    in-memory sample dataset. Zero dependencies, zero network.
  * :class:`~erpilot.erp.frappe_client.FrappeERPClient` — a guarded,
    requests-based ERPNext / Frappe REST client (optional).

Every method returns plain ``list[dict]`` / ``dict`` so the skills layer stays
decoupled from the data source. Field names follow ERPNext conventions where it
is natural (``grand_total``, ``outstanding_amount``, ``due_date``) so the mock
and the real client line up.
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional


class ERPClient:
    """Read-only interface over an ERP's core selling/stock documents."""

    #: Human label shown by ``connect`` / engine banners.
    name = "ERPClient"

    def as_of(self) -> date:
        """The 'today' against which overdue / recency is measured."""
        raise NotImplementedError

    def get_customers(self) -> List[Dict]:
        """``[{id, name, email, segment, ...}]``."""
        raise NotImplementedError

    def get_items(self) -> List[Dict]:
        """SKUs: ``[{sku, name, stock_qty, reorder_level, cost, price}]``."""
        raise NotImplementedError

    def get_sales_orders(self) -> List[Dict]:
        """``[{so_no, customer_id, date, total, items:[{sku, qty, rate}]}]``."""
        raise NotImplementedError

    def get_invoices(self) -> List[Dict]:
        """Sales invoices: ``[{invoice_no, customer_id, posting_date,
        due_date, grand_total, outstanding_amount, status}]``."""
        raise NotImplementedError

    def get_payments(self) -> List[Dict]:
        """``[{payment_no, customer_id, date, amount, invoice_no}]``."""
        raise NotImplementedError

    def get_stock(self) -> List[Dict]:
        """``[{sku, stock_qty, reorder_level, warehouse}]`` — a stock view
        over :meth:`get_items` for callers that only need balances."""
        raise NotImplementedError

    # -- convenience ----------------------------------------------------

    def customer_name(self, customer_id: str) -> str:
        for c in self.get_customers():
            if c.get("id") == customer_id:
                return c.get("name", customer_id)
        return customer_id

    def item_by_sku(self, sku: str) -> Optional[Dict]:
        for item in self.get_items():
            if item.get("sku") == sku:
                return item
        return None

    def status(self) -> Dict:
        """A short, printable description of this connection."""
        return {"name": self.name, "mode": "unknown", "as_of": str(self.as_of())}
