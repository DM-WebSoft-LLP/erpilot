"""Record extraction — turn a plain-text order/email into a PROPOSED record.

``parse_order_text`` reads a free-text order (the kind a customer emails in) and
proposes a structured Sales Order: matched line items (SKU, name, qty, rate,
amount), a best-guess customer, a total, and any warnings for lines it could not
confidently match.

SAFETY: this only *proposes*. It prints what it WOULD create and never writes to
an ERP. Writing is gated behind ``write_enabled`` + confirmation and is a
labeled stub in v1 (see :func:`propose_create`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from erpilot.config import money
from erpilot.erp.client import ERPClient

# Quantity-and-item line patterns, tried in order:
#   "10 x Cold Brew Concentrate", "10x SKU-101", "- 5 Ceramic Pour-Over Dripper",
#   "2 Espresso Tamper", "Qty 3 Glass Carafe"
_LINE_PATTERNS = [
    re.compile(r"^\s*[-*]?\s*(?:qty[:\s]+)?(\d+)\s*(?:x|×|\*)?\s+(.*?)\s*$", re.IGNORECASE),
]


@dataclass
class ProposedLine:
    sku: str
    name: str
    qty: int
    rate: float
    amount: float
    source_text: str = ""


@dataclass
class ProposedSalesOrder:
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    lines: List[ProposedLine] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def total(self) -> float:
        return round(sum(li.amount for li in self.lines), 2)

    def to_dict(self) -> Dict:
        return {
            "doctype": "Sales Order (proposed)",
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "items": [
                {"sku": li.sku, "name": li.name, "qty": li.qty,
                 "rate": li.rate, "amount": li.amount}
                for li in self.lines
            ],
            "total": self.total(),
            "warnings": list(self.warnings),
            "write": "NOT written — proposal only (read-only by default).",
        }

    def render(self, config: Dict = None) -> str:
        config = config or {}
        out = ["  Proposed Sales Order (NOT created — review first)",
               "  " + "-" * 48]
        who = self.customer_name or "UNMATCHED — set customer manually"
        out.append(f"  Customer : {who}")
        out.append("  Items    :")
        if not self.lines:
            out.append("    (no line items matched)")
        for li in self.lines:
            out.append(f"    {li.qty:>3} x {li.sku:<8} {li.name:<28} "
                       f"@ {money(li.rate, config):>9}  = {money(li.amount, config):>10}")
        out.append("  " + "-" * 48)
        out.append(f"  Total    : {money(self.total(), config)}")
        for w in self.warnings:
            out.append(f"  ! {w}")
        return "\n".join(out)


def _match_item(fragment: str, items: List[Dict]) -> Optional[Dict]:
    """Match a text fragment to a catalog item by SKU or name overlap."""
    frag = fragment.strip().lower()
    if not frag:
        return None
    # 1) explicit SKU anywhere in the fragment.
    m = re.search(r"sku[-\s]?(\d{3})", frag)
    if m:
        sku = f"SKU-{m.group(1)}"
        for it in items:
            if it["sku"].lower() == sku.lower():
                return it
    # 2) exact / substring name match.
    for it in items:
        name = it["name"].lower()
        if name in frag or frag in name:
            return it
    # 3) best keyword-overlap score against item names.
    frag_words = {w for w in re.findall(r"[a-z0-9]+", frag) if len(w) > 2}
    best, best_score = None, 0
    for it in items:
        name_words = set(re.findall(r"[a-z0-9]+", it["name"].lower()))
        score = len(frag_words & name_words)
        if score > best_score:
            best, best_score = it, score
    return best if best_score >= 1 else None


def _match_customer(text: str, customers: List[Dict]):
    low = text.lower()
    # Prefer an explicit "from <Customer>" / "customer: <Customer>".
    for c in customers:
        if c["name"].lower() in low:
            return c
    return None


def parse_order_text(text: str, client: ERPClient) -> ProposedSalesOrder:
    """Parse a plain-text order/email into a proposed Sales Order."""
    items = client.get_items()
    customers = client.get_customers()
    order = ProposedSalesOrder()

    cust = _match_customer(text, customers)
    if cust:
        order.customer_id = cust["id"]
        order.customer_name = cust["name"]
    else:
        order.warnings.append("Could not identify the customer from the text.")

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched = None
        for pattern in _LINE_PATTERNS:
            m = pattern.match(line)
            if m:
                matched = m
                break
        if not matched:
            continue
        qty = int(matched.group(1))
        fragment = matched.group(2)
        # Skip obvious non-item lines (greetings that happen to start with a digit).
        if qty <= 0 or qty > 100000:
            continue
        item = _match_item(fragment, items)
        if item is None:
            order.warnings.append(f"Could not match item for: \"{line}\"")
            continue
        rate = float(item.get("price") or 0.0)
        order.lines.append(ProposedLine(
            sku=item["sku"], name=item["name"], qty=qty, rate=rate,
            amount=round(qty * rate, 2), source_text=line,
        ))

    if not order.lines:
        order.warnings.append("No line items could be matched from the text.")
    return order


def propose_create(order: ProposedSalesOrder, config: Dict = None) -> Dict:
    """Return what a write WOULD do. v1 never writes to a real ERP.

    Writing requires ``write_enabled: true`` in config AND an explicit
    confirmation. Even then, v1 only returns a labeled stub — the production
    write-back-with-approvals path is out of scope for this public reference.
    """
    config = config or {}
    write_enabled = bool(config.get("write_enabled", False))
    return {
        "would_create": order.to_dict(),
        "write_enabled": write_enabled,
        "performed": False,
        "note": (
            "Write-back is disabled. ERPilot is read-only by default. "
            "Set write_enabled=true and confirm to enable the (stubbed) "
            "create path; production write-back-with-approvals is not part of "
            "this public reference."
        ),
    }
