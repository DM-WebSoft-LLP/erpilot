"""Document drafting — payment-reminder emails and reorder lists.

These produce ready-to-send *drafts* from real data. They never send anything;
ERPilot only hands you the text. The reminder references the actual overdue
invoice, amount, customer, and days overdue.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from erpilot.config import money
from erpilot.erp.client import ERPClient
from erpilot.skills import analytics


def draft_payment_reminder(
    client: ERPClient,
    invoice_no: Optional[str] = None,
    config: Dict = None,
    as_of=None,
) -> Dict:
    """Draft a reminder email for an overdue invoice.

    With no ``invoice_no`` the oldest (most overdue) open invoice is used.
    Returns ``{found, invoice_no, customer, to, subject, body}``.
    """
    config = config or {}
    company = config.get("company_name", "our company")
    overdue = analytics.overdue_receivables(client, as_of=as_of)

    row = None
    if invoice_no:
        row = next((r for r in overdue["rows"] if r["invoice_no"] == invoice_no), None)
    elif overdue["rows"]:
        row = overdue["rows"][0]  # most overdue first

    if row is None:
        return {"found": False,
                "message": "No matching overdue invoice to draft a reminder for."}

    customer_id = row["customer_id"]
    email = ""
    for c in client.get_customers():
        if c.get("id") == customer_id:
            email = c.get("email", "")
            break

    amount = money(row["outstanding"], config)
    subject = (f"Payment reminder: invoice {row['invoice_no']} "
               f"({amount}, {row['days_overdue']} days overdue)")
    body = (
        f"Dear {row['customer']},\n\n"
        f"We hope you're well. Our records show invoice {row['invoice_no']} for "
        f"{amount}, due on {row['due_date']}, is now {row['days_overdue']} days "
        f"past due.\n\n"
        f"Could you let us know the expected payment date, or reply if this has "
        f"already been settled so we can reconcile our records? If there's any "
        f"issue with the invoice, we're happy to help sort it out.\n\n"
        f"Thank you for your business.\n\n"
        f"Kind regards,\n"
        f"Accounts Receivable\n"
        f"{company}"
    )
    return {
        "found": True,
        "invoice_no": row["invoice_no"],
        "customer": row["customer"],
        "to": email,
        "subject": subject,
        "body": body,
        "amount": row["outstanding"],
        "days_overdue": row["days_overdue"],
    }


def draft_reorder_list(client: ERPClient, config: Dict = None) -> Dict:
    """Draft a reorder suggestion for every SKU at/below its reorder level.

    Suggested order quantity brings stock up to ``reorder_level *
    reorder_target_multiple``. Returns ``{rows, total_cost, body}``.
    """
    config = config or {}
    multiple = float(config.get("reorder_target_multiple", 2))
    low = analytics.low_stock_items(client)

    rows: List[Dict] = []
    total_cost = 0.0
    for item in low["rows"]:
        full = client.item_by_sku(item["sku"]) or {}
        cost = float(full.get("cost") or 0.0)
        target = int(round(item["reorder_level"] * multiple))
        order_qty = max(target - item["stock_qty"], 0)
        line_cost = round(order_qty * cost, 2)
        total_cost += line_cost
        rows.append({
            "sku": item["sku"],
            "name": item["name"],
            "stock_qty": item["stock_qty"],
            "reorder_level": item["reorder_level"],
            "order_qty": order_qty,
            "est_cost": line_cost,
        })

    lines = [f"Reorder suggestion — {config.get('company_name', 'company')}", ""]
    for r in rows:
        lines.append(f"  {r['order_qty']:>4} x {r['sku']}  {r['name']}  "
                     f"(on hand {r['stock_qty']}, est. {money(r['est_cost'], config)})")
    lines.append("")
    lines.append(f"  Estimated purchase cost: {money(round(total_cost, 2), config)}")
    body = "\n".join(lines)

    return {"rows": rows, "total_cost": round(total_cost, 2), "body": body}
