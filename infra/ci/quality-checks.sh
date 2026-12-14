#!/usr/bin/env bash
# Same deterministic workload in the Nix and hosted toolchain arms.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=src:infra/ci/type-safety
npm run check
npm run lint
# Temporary candidate-only diagnostic: never convert a failed gate into success.
if [[ -n "${BASE_SHA:-}" ]]; then
    gate_args=("$BASE_SHA")
else
    gate_args=()
fi
if ! .venv/bin/python infra/ci/type-safety/gate.py "${gate_args[@]}"; then
    .venv/bin/python infra/ci/type-safety/gate.py --prune
    .venv/bin/python - <<'PY'
import json
from pathlib import Path
ledger = json.loads(Path("infra/ci/type-safety/legacy-diagnostics.json").read_text())
for path, entries in ledger.items():
    if path == "integrations/hermes/ace-workspace-routing/__init__.py":
        for key, count in sorted(entries.items()):
            print(f"ACE_PRUNE {key} {count}")
print("ACE_PRUNE_END")
PY
    git diff --stat
    exit 1
fi
.venv/bin/python -m unittest discover -s infra/ci/type-safety/tests
.venv/bin/lint-imports pyproject.toml --no-cache
.venv/bin/python infra/ci/type-safety/negative_probes.py
git diff --exit-code
