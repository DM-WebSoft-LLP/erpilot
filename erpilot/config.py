"""Configuration loading for ERPilot.

Defaults -> optional ``erpilot.config.json`` -> environment overrides.
Pure stdlib so it loads with no third-party packages.

SAFETY: ``write_enabled`` defaults to ``False``. ERPilot is read-only by
default. Any action that would create or modify a record in your ERP is gated
behind ``write_enabled: true`` AND an explicit confirmation, and in v1 is a
clearly-labeled stub only. See the README's "What it does / does NOT do" box.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    # Branding / presentation.
    "company_name": "Lumina Supply Co",
    "currency": "USD",
    "currency_symbol": "$",

    # ERPNext / Frappe connection (only used by FrappeERPClient). Leave blank to
    # stay on the bundled, deterministic sample dataset (MockERPClient).
    "erp_base_url": "",      # e.g. https://erp.yourcompany.com
    "erp_api_key": "",       # ERPNEXT_API_KEY
    "erp_api_secret": "",    # ERPNEXT_API_SECRET

    # Analytics / anomaly defaults.
    "reorder_target_multiple": 2,   # suggested stock target = reorder_level * this
    "overdue_grace_days": 0,        # days past due before counting as overdue
    "unpaid_threshold_days": 30,    # "unpaid invoices older than N days"
    "slow_moving_days": 90,         # SKU with no sales in N days is "slow-moving"
    "low_margin_pct": 15.0,         # gross margin below this % is flagged
    "top_customers_limit": 5,

    # SAFETY: hard off by default. Writes to a real ERP require this to be true
    # AND an explicit confirmation; v1 ships only a labeled stub either way.
    "write_enabled": False,
}

# Map config keys to environment variable names for simple overrides.
_ENV_OVERRIDES = {
    "company_name": "ERPILOT_COMPANY_NAME",
    "currency": "ERPILOT_CURRENCY",
    "erp_base_url": "ERPNEXT_URL",
    "erp_api_key": "ERPNEXT_API_KEY",
    "erp_api_secret": "ERPNEXT_API_SECRET",
}

DEFAULT_CONFIG_PATH = "erpilot.config.json"


def load_config(path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration, layering file and environment over the defaults."""
    config: Dict[str, Any] = dict(DEFAULTS)

    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                file_config = json.load(fh)
            if isinstance(file_config, dict):
                config.update(file_config)
        except (OSError, ValueError) as exc:  # pragma: no cover - defensive
            print(f"[config] Could not read {path}: {exc}. Using defaults.")

    for key, env_name in _ENV_OVERRIDES.items():
        env_value = os.environ.get(env_name)
        if env_value:
            config[key] = env_value

    # ``write_enabled`` may also be forced on via env, but we keep it explicit.
    if os.environ.get("ERPILOT_WRITE_ENABLED", "").lower() in ("1", "true", "yes"):
        config["write_enabled"] = True

    return config


def money(amount, config: Dict[str, Any]) -> str:
    """Format an amount with the configured currency symbol."""
    symbol = (config or {}).get("currency_symbol", "$")
    try:
        return f"{symbol}{float(amount):,.2f}"
    except (TypeError, ValueError):  # pragma: no cover - defensive
        return f"{symbol}0.00"
