"""ERPilot skills — pure functions over an ERPClient.

Each skill is a small, deterministic, dependency-free function that reads from
an :class:`~erpilot.erp.client.ERPClient` and returns plain data. The router
turns a natural-language question into a call to one of these.

  * :mod:`analytics` — real computations (overdue AR, top customers, low stock,
    slow-moving SKUs, unpaid invoices over N days, sales this month).
  * :mod:`anomalies` — data-derived flags with severity and explanation.
  * :mod:`documents` — drafts (payment-reminder email, reorder list).
  * :mod:`extract`  — parse a plain-text order into a PROPOSED record.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional


def parse_date(value) -> Optional[date]:
    """Parse an ISO ``YYYY-MM-DD`` string (or pass through a ``date``)."""
    if value is None:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def days_between(later: date, earlier: date) -> int:
    """Whole days from ``earlier`` to ``later`` (negative if earlier is later)."""
    return (later - earlier).days
