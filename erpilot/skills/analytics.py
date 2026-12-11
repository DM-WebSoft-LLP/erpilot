"""Analytics skills — real computations over the ERP data.

Every function here returns correct numbers derived from the client's data, not
canned strings. They are pure and deterministic given a client.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from erpilot.erp.client import ERPClient
from erpilot.skills import days_between, parse_date


def _as_of(client: ERPClient, as_of=None):
    return as_of or client.as_of()


# ---------------------------------------------------------------------------
# Receivables
# ---------------------------------------------------------------------------


def overdue_receivables(client: ERPClient, as_of=None, grace_days: int = 0) -> Dict:
    """Open invoices whose due date has passed (plus optional grace period).

    Returns ``{total, count, rows}`` where each row carries the invoice, the
    customer name, the outstanding amount, the due date, and days overdue —
    sorted most-overdue first.
    """
    today = _as_of(client, as_of)
    rows: List[Dict] = []
    for inv in client.get_invoices():
        outstanding = float(inv.get("outstanding_amount") or 0.0)
        due = parse_date(inv.get("due_date"))
        if outstanding <= 0 or due is None:
            continue
        overdue_days = days_between(today, due)
        if overdue_days <= grace_days:
            continue
        rows.append({
            "invoice_no": inv.get("invoice_no"),
            "customer": client.customer_name(inv.get("customer_id")),
            "customer_id": inv.get("customer_id"),
            "outstanding": outstanding,
            "due_date": inv.get("due_date"),
            "days_overdue": overdue_days,
        })
    rows.sort(key=lambda r: r["days_overdue"], reverse=True)
    total = round(sum(r["outstanding"] for r in rows), 2)
    return {"total": total, "count": len(rows), "rows": rows}


def unpaid_invoices_over(client: ERPClient, days: int = 30, as_of=None) -> Dict:
    """Open invoices issued more than ``days`` ago (by posting date)."""
    today = _as_of(client, as_of)
    rows: List[Dict] = []
    for inv in client.get_invoices():
        outstanding = float(inv.get("outstanding_amount") or 0.0)
        posting = parse_date(inv.get("posting_date"))
        if outstanding <= 0 or posting is None:
            continue
        age = days_between(today, posting)
        if age < days:
            continue
        rows.append({
            "invoice_no": inv.get("invoice_no"),
            "customer": client.customer_name(inv.get("customer_id")),
            "outstanding": outstanding,
            "posting_date": inv.get("posting_date"),
            "age_days": age,
        })
    rows.sort(key=lambda r: r["age_days"], reverse=True)
    total = round(sum(r["outstanding"] for r in rows), 2)
    return {"total": total, "count": len(rows), "rows": rows, "days": days}


# ---------------------------------------------------------------------------
# Customers / revenue
# ---------------------------------------------------------------------------


def top_customers_by_revenue(client: ERPClient, limit: int = 5) -> Dict:
    """Rank customers by total billed revenue (sum of invoice grand totals)."""
    totals: Dict[str, float] = {}
    counts: Dict[str, int] = {}
    for inv in client.get_invoices():
        cid = inv.get("customer_id")
        totals[cid] = totals.get(cid, 0.0) + float(inv.get("grand_total") or 0.0)
        counts[cid] = counts.get(cid, 0) + 1
    rows = [
        {"customer": client.customer_name(cid), "customer_id": cid,
         "revenue": round(amount, 2), "invoices": counts[cid]}
        for cid, amount in totals.items()
    ]
    rows.sort(key=lambda r: r["revenue"], reverse=True)
    grand_total = round(sum(r["revenue"] for r in rows), 2)
    return {"rows": rows[:limit] if limit else rows,
            "grand_total": grand_total, "limit": limit}


# ---------------------------------------------------------------------------
# Stock
# ---------------------------------------------------------------------------


def low_stock_items(client: ERPClient) -> Dict:
    """SKUs whose on-hand quantity is at or below their reorder level."""
    rows: List[Dict] = []
    for item in client.get_items():
        stock = item.get("stock_qty", 0)
        reorder = item.get("reorder_level", 0)
        if reorder and stock <= reorder:
            rows.append({
                "sku": item.get("sku"),
                "name": item.get("name"),
                "stock_qty": stock,
                "reorder_level": reorder,
                "shortfall": reorder - stock,
            })
    rows.sort(key=lambda r: r["shortfall"], reverse=True)
    return {"rows": rows, "count": len(rows)}


def slow_moving_skus(client: ERPClient, days: int = 90, as_of=None) -> Dict:
    """SKUs with stock on hand but no sales-order line inside the window."""
    today = _as_of(client, as_of)
    recent_skus = set()
    for so in client.get_sales_orders():
        so_date = parse_date(so.get("date"))
        if so_date is None or days_between(today, so_date) > days:
            continue
        for line in so.get("items", []):
            recent_skus.add(line.get("sku"))

    rows: List[Dict] = []
    for item in client.get_items():
        sku = item.get("sku")
        if sku in recent_skus:
            continue
        if item.get("stock_qty", 0) <= 0:
            continue
        rows.append({
            "sku": sku,
            "name": item.get("name"),
            "stock_qty": item.get("stock_qty", 0),
            "tied_up_cost": round(item.get("stock_qty", 0) * float(item.get("cost") or 0.0), 2),
        })
    rows.sort(key=lambda r: r["tied_up_cost"], reverse=True)
    return {"rows": rows, "count": len(rows), "days": days}


# ---------------------------------------------------------------------------
# Sales activity
# ---------------------------------------------------------------------------


def sales_this_month(client: ERPClient, as_of=None) -> Dict:
    """Invoiced sales in the calendar month of ``as_of``."""
    today = _as_of(client, as_of)
    rows: List[Dict] = []
    total = 0.0
    for inv in client.get_invoices():
        posting = parse_date(inv.get("posting_date"))
        if posting is None:
            continue
        if posting.year == today.year and posting.month == today.month:
            amount = float(inv.get("grand_total") or 0.0)
            total += amount
            rows.append({
                "invoice_no": inv.get("invoice_no"),
                "customer": client.customer_name(inv.get("customer_id")),
                "posting_date": inv.get("posting_date"),
                "grand_total": amount,
            })
    rows.sort(key=lambda r: r["posting_date"])
    return {"total": round(total, 2), "count": len(rows), "rows": rows,
            "month": today.strftime("%B %Y")}


# ---------------------------------------------------------------------------
# Margins (shared by anomalies + ad-hoc)
# ---------------------------------------------------------------------------


def item_margin(item: Dict) -> Optional[float]:
    """Gross margin % for an item, or ``None`` if price is missing/zero."""
    price = float(item.get("price") or 0.0)
    cost = float(item.get("cost") or 0.0)
    if price <= 0:
        return None
    return round((price - cost) / price * 100.0, 1)
