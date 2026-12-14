#!/usr/bin/env bash
# Run against an isolated copy of the complete dashboard, including its existing addons.
set -euo pipefail
code="$(cd "$(dirname "$0")" && pwd)"
target="$(mktemp -d)"
trap 'rm -rf -- "$target"' EXIT
cp -R "${1:?Pass the dashboard source directory}/." "$target/"
cp "$code"/{install.py,test_install.py,test_simple_mode.py,simple_mode_v1100.py,simple_mode_v1100.html,simple_mode_card.html} "$target/"
cd "$target"
python3 test_install.py -v
python3 - <<'PY'
from pathlib import Path
import install
root = Path.cwd()
for name, data in install.plan(root).items():
    (root / name).write_bytes(data)
assert not install.plan(root)
PY
python3 test_simple_mode.py -v
for suite in tests/test_beta_security.py tests/test_beta_annual.py tests/test_beta_device_diagnostics.py tests/test_vpn_dashboard.py; do
    python3 "$suite" -v
done
