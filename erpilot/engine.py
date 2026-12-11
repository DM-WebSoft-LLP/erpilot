"""Routing engines.

An ``Engine`` turns a natural-language question into an :class:`Intent`
(a canonical skill name plus optional parameters). The router then runs the
matching skill.

``MockEngine`` is pure stdlib (keyword/regex routing), deterministic, and needs
no network or API key. ``ClaudeEngine`` uses Anthropic's API when the SDK and a
key are available, and otherwise falls back to the mock. ``get_engine()`` prints
which one is active.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Dict, Optional

from erpilot import prompts

# Model id used by ClaudeEngine when available.
CLAUDE_MODEL = "claude-sonnet-5-5"


@dataclass
class Intent:
    name: str
    params: Dict = field(default_factory=dict)


class Engine:
    """Interface for routing engines."""

    name = "engine"

    def route(self, question: str) -> Intent:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# MockEngine
# ---------------------------------------------------------------------------


class MockEngine(Engine):
    """Deterministic, stdlib-only routing by keyword/regex."""

    name = "MockEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}

    def route(self, question: str) -> Intent:
        q = (question or "").strip().lower()
        params: Dict = {}

        # Pull a day count ("over 30 days", "last 60 days") and a top-N.
        days = self._find_days(q)
        limit = self._find_limit(q)

        # Order matters: more specific intents first.
        if self._has(q, ["draft", "write", "compose", "reminder", "chase", "nudge"]) and \
                self._has(q, ["remind", "payment", "invoice", "overdue", "pay"]):
            m = re.search(r"\binv[-\s]?\d{4}[-\s]?\d{3,}\b", q.upper())
            if m:
                params["invoice_no"] = re.sub(r"\s", "-", m.group(0)).upper()
            return Intent("draft_reminder", params)

        if self._has(q, ["reorder", "restock", "purchase order", "buy more", "replenish"]):
            return Intent("reorder_list", params)

        if self._has(q, ["extract", "parse", "this order", "turn this", "order email",
                          "read this order", "create a sales order", "proposed order"]):
            return Intent("extract_order", params)

        if self._has(q, ["anomal", "unusual", "problem", "issue", "red flag",
                          "wrong", "alert", "flag"]):
            return Intent("anomalies", params)

        if self._has(q, ["overdue", "past due", "receivable", "owe", "owed", "ar ",
                          "collect", "aging", "ageing"]) and not \
                self._has(q, ["older than", "over "]):
            return Intent("overdue_receivables", params)

        if self._has(q, ["unpaid", "outstanding"]) or \
                (self._has(q, ["invoice"]) and self._has(q, ["older than", "over ", "more than"])):
            params["days"] = days if days is not None else int(self.config.get("unpaid_threshold_days", 30))
            return Intent("unpaid_invoices", params)

        if self._has(q, ["top customer", "best customer", "biggest customer",
                          "customers by revenue", "revenue by customer", "top client"]):
            if limit is not None:
                params["limit"] = limit
            return Intent("top_customers", params)

        if self._has(q, ["slow", "not selling", "stale", "dead stock",
                          "stagnant", "idle stock"]):
            if days is not None:
                params["days"] = days
            return Intent("slow_moving", params)

        if self._has(q, ["low stock", "running low", "reorder level", "stock out",
                          "out of stock", "short", "below reorder", "low on"]):
            return Intent("low_stock", params)

        if self._has(q, ["sales this month", "this month", "monthly sales",
                          "revenue this month", "month to date", "mtd"]):
            return Intent("sales_this_month", params)

        if self._has(q, ["help", "what can you", "commands", "capabilities",
                          "what do you do"]):
            return Intent("help", params)

        # Soft fallbacks on single strong keywords.
        if "customer" in q and "revenue" in q:
            return Intent("top_customers", params)
        if "stock" in q or "inventory" in q:
            return Intent("low_stock", params)
        if "invoice" in q or "receivable" in q:
            return Intent("overdue_receivables", params)
        if "sales" in q:
            return Intent("sales_this_month", params)

        return Intent("help", params)

    @staticmethod
    def _has(q: str, needles) -> bool:
        return any(n in q for n in needles)

    @staticmethod
    def _find_days(q: str) -> Optional[int]:
        m = re.search(r"(\d+)\s*(?:\+)?\s*days?", q)
        if m:
            return int(m.group(1))
        return None

    @staticmethod
    def _find_limit(q: str) -> Optional[int]:
        m = re.search(r"\btop\s+(\d+)\b", q)
        if m:
            return int(m.group(1))
        return None


# ---------------------------------------------------------------------------
# ClaudeEngine (guarded import)
# ---------------------------------------------------------------------------


class ClaudeEngine(Engine):
    """Uses Anthropic's API to route. Falls back to the mock on any failure."""

    name = "ClaudeEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}
        self._fallback = MockEngine(config)
        self._client = None
        try:
            import anthropic  # noqa: F401  (guarded, lazy)

            self._client = anthropic.Anthropic()
        except Exception as exc:  # pragma: no cover - needs real SDK/key
            print(f"[engine] Anthropic SDK unavailable ({exc}); using mock routing.")
            self._client = None

    def route(self, question: str) -> Intent:
        if self._client is None:
            return self._fallback.route(question)
        try:  # pragma: no cover - requires live API
            import json as _json

            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=200,
                system=prompts.SYSTEM_PROMPT.format(
                    company_name=self.config.get("company_name", "the company")),
                messages=[{
                    "role": "user",
                    "content": prompts.ROUTER_PROMPT.format(
                        intents=", ".join(prompts.INTENTS), question=question),
                }],
            )
            data = _json.loads(msg.content[0].text)
            name = data.get("intent")
            if name not in prompts.INTENTS:
                return self._fallback.route(question)
            params: Dict = {}
            for key in ("days", "limit", "invoice_no"):
                if data.get(key) not in (None, "", 0):
                    params[key] = data[key]
            return Intent(name, params)
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude routing failed ({exc}); using mock route.")
            return self._fallback.route(question)


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def get_engine(config: Optional[dict] = None, prefer: Optional[str] = None) -> Engine:
    """Return the best available engine and print which one is active."""
    config = config or {}
    if prefer == "mock":
        print("[engine] Using MockEngine (forced, stdlib-only, zero API calls).")
        return MockEngine(config)

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_sdk = False
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False

    if has_key and has_sdk:
        engine = ClaudeEngine(config)
        if engine._client is not None:
            print(f"[engine] Using ClaudeEngine (model {CLAUDE_MODEL}).")
            return engine
        print("[engine] Falling back to MockEngine.")
        return MockEngine(config)

    reason = []
    if not has_key:
        reason.append("no ANTHROPIC_API_KEY")
    if not has_sdk:
        reason.append("anthropic SDK not installed")
    print(f"[engine] Using MockEngine ({', '.join(reason)}).")
    return MockEngine(config)
