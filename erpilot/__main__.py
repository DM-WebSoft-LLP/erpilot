"""Entry point so the package runs as ``python3 -m erpilot``."""
from __future__ import annotations

import sys

from erpilot.cli import main

if __name__ == "__main__":
    sys.exit(main())
