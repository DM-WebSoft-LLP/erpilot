"""Router — question in, human answer (+ optional table) out.

The router ties the three layers together: it asks the :class:`Engine` to
classify the question into an :class:`Intent`, runs the matching skill against
the :class:`ERPClient`, and formats a clean, human-readable answer plus an
optional structured table.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from erpilot.config import money
from erpilot.engine import Engine, Intent, MockEngine
from erpilot.erp.client import ERPClient
from erpilot.skills import analytics, anomalies, documents, extract


@dataclass
class Answer:
    """A rendered answer. ``text`` is ready to print; ``table`` is the raw
    ``(headers, rows)`` for callers that want structured output."""
    text: str
    intent: str = ""
    table: Optional[Tuple[List[str], List[List[str]]]] = None
    structured: Dict = field(default_factory=dict)

    def render(self) -> str:
        out = [self.text]
        if self.table:
            out.append("")
            out.append(render_table(*self.table))
        return "\n".join(out)


def render_table(headers: List[str], rows: List[List[str]]) -> str:
    """Render a simple fixed-width text table."""
    cols = len(headers)
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i in range(cols):
            widths[i] = max(widths[i], len(str(row[i])))
    sep = "  "

    def fmt(cells):
        return "  " + sep.join(str(c).ljust(widths[i]) for i, c in enumerate(cells))

    lines = [fmt(headers), "  " + sep.join("-" * w for w in widths)]
    for row in rows:
        lines.append(fmt(row))
    return "\n".join(lines)


class Router:
    def __init__(self, client: ERPClient, engine: Optional[Engine] = None,
                 config: Optional[dict] = None) -> None:
        self.client = client
        self.config = config or {}
        self.engine = engine or MockEngine(self.config)

    def answer(self, question: str, payload: str = "") -> Answer:
        intent = self.engine.route(question)
        return self.run(intent, question=question, payload=payload)

    # Dispatch an already-classified intent (also used directly by the demo).
    def run(self, intent: Intent, question: str = "", payload: str = "") -> Answer:
        handler = getattr(self, f"_do_{intent.name}", None)
        if handler is None:
            return self._do_help(intent)
        return handler(intent, question=question, payload=payload)

    # -- handlers --------------------------------------------------------

    def _do_overdue_receivables(self, intent, **kw) -> Answer:
        data = analytics.overdue_receivables(
            self.client, grace_days=int(self.config.get("overdue_grace_days", 0)))
        headers = ["Invoice", "Customer", "Outstanding", "Due", "Days overdue"]
        rows = [[r["invoice_no"], r["customer"], money(r["outstanding"], self.config),
                 r["due_date"], r["days_overdue"]] for r in data["rows"]]
        text = (f"Overdue receivables: {money(data['total'], self.config)} across "
                f"{data['count']} invoice(s).")
        return Answer(text, "overdue_receivables", (headers, rows), data)

    def _do_unpaid_invoices(self, intent, **kw) -> Answer:
        days = int(intent.params.get("days", self.config.get("unpaid_threshold_days", 30)))
        data = analytics.unpaid_invoices_over(self.client, days=days)
        headers = ["Invoice", "Customer", "Outstanding", "Posted", "Age (days)"]
        rows = [[r["invoice_no"], r["customer"], money(r["outstanding"], self.config),
                 r["posting_date"], r["age_days"]] for r in data["rows"]]
        text = (f"Unpaid invoices older than {days} days: "
                f"{money(data['total'], self.config)} across {data['count']} invoice(s).")
        return Answer(text, "unpaid_invoices", (headers, rows), data)

    def _do_top_customers(self, intent, **kw) -> Answer:
        limit = int(intent.params.get("limit", self.config.get("top_customers_limit", 5)))
        data = analytics.top_customers_by_revenue(self.client, limit=limit)
        headers = ["#", "Customer", "Revenue", "Invoices"]
        rows = [[i + 1, r["customer"], money(r["revenue"], self.config), r["invoices"]]
                for i, r in enumerate(data["rows"])]
        text = f"Top {len(data['rows'])} customers by billed revenue:"
        return Answer(text, "top_customers", (headers, rows), data)

    def _do_low_stock(self, intent, **kw) -> Answer:
        data = analytics.low_stock_items(self.client)
        headers = ["SKU", "Item", "On hand", "Reorder level", "Shortfall"]
        rows = [[r["sku"], r["name"], r["stock_qty"], r["reorder_level"], r["shortfall"]]
                for r in data["rows"]]
        text = f"{data['count']} SKU(s) are at or below their reorder level:"
        return Answer(text, "low_stock", (headers, rows), data)

    def _do_slow_moving(self, intent, **kw) -> Answer:
        days = int(intent.params.get("days", self.config.get("slow_moving_days", 90)))
        data = analytics.slow_moving_skus(self.client, days=days)
        headers = ["SKU", "Item", "On hand", "Tied-up cost"]
        rows = [[r["sku"], r["name"], r["stock_qty"], money(r["tied_up_cost"], self.config)]
                for r in data["rows"]]
        text = (f"{data['count']} SKU(s) have had no sales in the last {days} days "
                f"but still hold stock:")
        return Answer(text, "slow_moving", (headers, rows), data)

    def _do_sales_this_month(self, intent, **kw) -> Answer:
        data = analytics.sales_this_month(self.client)
        headers = ["Invoice", "Customer", "Posted", "Amount"]
        rows = [[r["invoice_no"], r["customer"], r["posting_date"],
                 money(r["grand_total"], self.config)] for r in data["rows"]]
        text = (f"Invoiced sales in {data['month']}: {money(data['total'], self.config)} "
                f"across {data['count']} invoice(s).")
        return Answer(text, "sales_this_month", (headers, rows), data)

    def _do_anomalies(self, intent, **kw) -> Answer:
        flags = anomalies.scan(self.client, self.config)
        summary = anomalies.summarize(flags)
        headers = ["Severity", "Area", "Finding"]
        rows = [[f.severity.upper(), f.category, f.message] for f in flags]
        sev = summary["by_severity"]
        text = (f"Found {summary['total']} anomaly flag(s): "
                f"{sev.get('high', 0)} high, {sev.get('medium', 0)} medium, "
                f"{sev.get('low', 0)} low.")
        return Answer(text, "anomalies", (headers, rows),
                      {"flags": [f.to_dict() for f in flags], "summary": summary})

    def _do_draft_reminder(self, intent, **kw) -> Answer:
        draft = documents.draft_payment_reminder(
            self.client, invoice_no=intent.params.get("invoice_no"), config=self.config)
        if not draft.get("found"):
            return Answer(draft.get("message", "Nothing to draft."), "draft_reminder",
                          None, draft)
        text = (f"Drafted a payment reminder for {draft['invoice_no']} "
                f"({draft['customer']}, {money(draft['amount'], self.config)}, "
                f"{draft['days_overdue']} days overdue):\n\n"
                f"  To      : {draft['to']}\n"
                f"  Subject : {draft['subject']}\n"
                f"  ----------------------------------------------------------\n"
                + "\n".join("  " + ln for ln in draft["body"].splitlines()))
        return Answer(text, "draft_reminder", None, draft)

    def _do_reorder_list(self, intent, **kw) -> Answer:
        draft = documents.draft_reorder_list(self.client, self.config)
        headers = ["SKU", "Item", "On hand", "Order qty", "Est. cost"]
        rows = [[r["sku"], r["name"], r["stock_qty"], r["order_qty"],
                 money(r["est_cost"], self.config)] for r in draft["rows"]]
        text = (f"Reorder suggestion for {len(draft['rows'])} low SKU(s) — "
                f"estimated purchase cost {money(draft['total_cost'], self.config)}:")
        return Answer(text, "reorder_list", (headers, rows), draft)

    def _do_extract_order(self, intent, question="", payload="", **kw) -> Answer:
        order_text = payload or question
        order = extract.parse_order_text(order_text, self.client)
        proposal = extract.propose_create(order, self.config)
        text = order.render(self.config)
        text += ("\n\n  (Read-only: this is a PROPOSAL. Nothing was written to the "
                 "ERP.)")
        return Answer(text, "extract_order", None, proposal)

    def _do_help(self, intent, **kw) -> Answer:
        text = (
            "ERPilot can answer questions like:\n"
            "  - \"What are my overdue receivables?\"\n"
            "  - \"Top 5 customers by revenue\"\n"
            "  - \"Which SKUs are running low?\"\n"
            "  - \"What's slow-moving?\"\n"
            "  - \"Unpaid invoices older than 45 days\"\n"
            "  - \"How are sales this month?\"\n"
            "  - \"Scan for anomalies\"\n"
            "  - \"Draft a reminder for the oldest unpaid invoice\"\n"
            "  - \"Draft a reorder list\"\n"
            "  - \"Extract an order from this email: ...\""
        )
        return Answer(text, "help")
