"""ERP data sources for ERPilot.

``get_client(config)`` returns the best available client and prints which one is
active (mirroring ``engine.get_engine``):

  * a :class:`~erpilot.erp.frappe_client.FrappeERPClient` when a base URL and
    API credentials are configured AND ``requests`` is importable;
  * otherwise the bundled, deterministic
    :class:`~erpilot.erp.mock_client.MockERPClient`.
"""
from __future__ import annotations

from typing import Optional

from erpilot.erp.client import ERPClient
from erpilot.erp.mock_client import MockERPClient

__all__ = ["ERPClient", "MockERPClient", "get_client"]


def get_client(config: Optional[dict] = None, prefer: Optional[str] = None) -> ERPClient:
    """Return the best available ERP client and print which one is active."""
    config = config or {}
    if prefer == "mock":
        print("[erp] Using MockERPClient (forced; bundled sample dataset).")
        return MockERPClient()

    base_url = config.get("erp_base_url")
    api_key = config.get("erp_api_key")
    api_secret = config.get("erp_api_secret")

    if base_url and api_key and api_secret:
        try:
            from erpilot.erp.frappe_client import FrappeERPClient

            client = FrappeERPClient(base_url, api_key, api_secret)
            print(f"[erp] Using FrappeERPClient (live ERPNext @ {base_url}, read-only).")
            return client
        except RuntimeError as exc:
            print(f"[erp] Could not connect to ERPNext ({exc}).")
            print("[erp] Falling back to MockERPClient (bundled sample dataset).")
            return MockERPClient()

    print("[erp] Using MockERPClient (no ERPNext credentials configured).")
    return MockERPClient()
