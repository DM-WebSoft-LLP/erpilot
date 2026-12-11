"""Anomaly detection — data-derived flags, not canned strings.

``scan`` walks the ERP data and returns a list of :class:`Flag` objects, each
with a severity, a category, a human explanation, and the reference record it
points at. The flags cover the four classes called out in the brief:

  * overdue invoices (receivables at risk),
  * low stock (SKUs at or below reorder level),
  * negative / thin margin (SKUs priced at or below cost, or below a threshold),
  * duplicate invoice numbers (data-entry errors).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from erpilot.config import money
from erpilot.erp.client import ERPClient
from erpilot.skills import analytics

# Severity ordering for sorting / display.
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass
class Flag:
    severity: str          # high | medium | low
    category: str          # receivables | stock | margin | data_quality
    message: str           # human-readable explanation
    ref: str = ""          # the record it points at (invoice no / sku)

    def to_dict(self) -> Dict:
        return {"severity": self.severity, "category": self.category,
                "message": self.message, "ref": self.ref}


def scan(client: ERPClient, config: Dict = None, as_of=None) -> List[Flag]:
    config = config or {}
    flags: List[Flag] = []

    flags += _overdue_flags(client, config, as_of)
    flags += _low_stock_flags(client, config)
    flags += _margin_flags(client, config)
    flags += _duplicate_invoice_flags(client, config)

    flags.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.category))
    return flags


def _overdue_flags(client, config, as_of) -> List[Flag]:
    grace = int(config.get("overdue_grace_days", 0))
    data = analytics.overdue_receivables(client, as_of=as_of, grace_days=grace)
    flags: List[Flag] = []
    for row in data["rows"]:
        # Severity by how far past due and how large.
        if row["days_overdue"] >= 60 or row["outstanding"] >= 10000:
            sev = "high"
        elif row["days_overdue"] >= 30:
            sev = "medium"
        else:
            sev = "low"
        flags.append(Flag(
            severity=sev,
            category="receivables",
            message=(f"{row['invoice_no']} ({row['customer']}) is "
                     f"{row['days_overdue']} days overdue — "
                     f"{money(row['outstanding'], config)} outstanding."),
            ref=row["invoice_no"],
        ))
    return flags


def _low_stock_flags(client, config) -> List[Flag]:
    data = analytics.low_stock_items(client)
    flags: List[Flag] = []
    for row in data["rows"]:
        sev = "high" if row["stock_qty"] <= max(1, row["reorder_level"] // 4) else "medium"
        flags.append(Flag(
            severity=sev,
            category="stock",
            message=(f"{row['sku']} ({row['name']}) is low: {row['stock_qty']} "
                     f"on hand vs reorder level {row['reorder_level']}."),
            ref=row["sku"],
        ))
    return flags


def _margin_flags(client, config) -> List[Flag]:
    threshold = float(config.get("low_margin_pct", 15.0))
    flags: List[Flag] = []
    for item in client.get_items():
        margin = analytics.item_margin(item)
        if margin is None:
            continue
        if margin < 0:
            flags.append(Flag(
                severity="high",
                category="margin",
                message=(f"{item['sku']} ({item['name']}) sells below cost: "
                         f"price {money(item['price'], config)} vs cost "
                         f"{money(item['cost'], config)} ({margin:.1f}% margin)."),
                ref=item["sku"],
            ))
        elif margin < threshold:
            flags.append(Flag(
                severity="medium",
                category="margin",
                message=(f"{item['sku']} ({item['name']}) has a thin margin of "
                         f"{margin:.1f}% (below {threshold:.0f}%)."),
                ref=item["sku"],
            ))
    return flags


def _duplicate_invoice_flags(client, config) -> List[Flag]:
    seen: Dict[str, int] = {}
    for inv in client.get_invoices():
        no = inv.get("invoice_no")
        seen[no] = seen.get(no, 0) + 1
    flags: List[Flag] = []
    for no, count in seen.items():
        if count > 1:
            flags.append(Flag(
                severity="medium",
                category="data_quality",
                message=(f"Invoice number {no} appears {count} times — likely a "
                         f"duplicate entry; review before it double-counts."),
                ref=no,
            ))
    return flags


def summarize(flags: List[Flag]) -> Dict:
    """Counts by severity and by category for a compact headline."""
    by_sev: Dict[str, int] = {}
    by_cat: Dict[str, int] = {}
    for f in flags:
        by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
        by_cat[f.category] = by_cat.get(f.category, 0) + 1
    return {"total": len(flags), "by_severity": by_sev, "by_category": by_cat}
