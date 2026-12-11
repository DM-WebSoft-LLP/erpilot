#!/usr/bin/env bash
# Run the ERPilot demo. Needs only Python 3.9+ (no API keys, no dependencies).
set -euo pipefail

# Move to the repo root (parent of this script's directory).
cd "$(dirname "$0")/.."

echo "Running ERPilot demo (MockEngine + bundled sample ERP data, zero API keys)..."
python3 -m erpilot demo
