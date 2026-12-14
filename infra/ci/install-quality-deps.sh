#!/usr/bin/env bash
# Keep existing npm lock semantics until pnpm migration is separately certified.
set -euo pipefail
cd "$(dirname "$0")/../.."
python - <<'PY'
import json
import os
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
runner = json.loads(Path("infra/oci-images/runner-image-inputs.json").read_text())
if os.environ["ACE_HARBOR_TYPE_REVISION"] != runner["harborRevision"]:
    raise SystemExit("Harbor type source does not match the Runner revision")
if not (Path(os.environ["ACE_HARBOR_TYPE_SOURCE"]) / "harbor/agents/installed/hermes.py").is_file():
    raise SystemExit("Pinned Harbor type source is missing")
PY
uv sync --locked --python "$(command -v python)" --no-python-downloads
# Dependency source, not a second application tree or an installed runtime.
ln -sfnT "$ACE_HARBOR_TYPE_SOURCE" .venv/harbor-type-source
npm ci --ignore-scripts --strict-peer-deps
