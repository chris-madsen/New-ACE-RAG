#!/usr/bin/env bash
# Keep existing npm lock semantics until pnpm migration is separately certified.
set -euo pipefail
cd "$(dirname "$0")/../.."
python - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

expected = json.loads(Path("infra/nix/toolchain-versions.json").read_text())
actual = {
    "python": ".".join(map(str, sys.version_info[:3])),
    "node": subprocess.check_output(["node", "--version"], text=True).strip().removeprefix("v"),
    "uv": subprocess.check_output(["uv", "--version"], text=True).split()[1],
}
for tool, version in actual.items():
    if version != expected[tool]:
        raise SystemExit(f"{tool} {version} does not match Nix lock receipt {expected[tool]}")
print("Exact Python, Node and uv versions:", actual)
PY
uv sync --locked --python "$(command -v python)" --no-python-downloads
npm ci --ignore-scripts --strict-peer-deps
