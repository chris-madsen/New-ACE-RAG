#!/usr/bin/env bash
# Same deterministic workload in the Nix and hosted toolchain arms.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=src:infra/ci/type-safety
npm run check
npm run lint
# Temporary candidate-only diagnostic; a failed check always stays failed.
if [[ -n "${BASE_SHA:-}" ]]; then
    gate_args=("$BASE_SHA")
else
    gate_args=()
fi
if ! .venv/bin/python infra/ci/type-safety/gate.py "${gate_args[@]}"; then
    if ! .venv/bin/python infra/ci/type-safety/gate.py --prune; then
        .venv/bin/basedpyright --project pyproject.toml --pythonpath "$PWD/.venv/bin/python" --outputjson > /tmp/ace-candidate-pyright.json || true
        .venv/bin/python - <<'PY'
import json
from pathlib import Path
for item in json.loads(Path("/tmp/ace-candidate-pyright.json").read_text())["generalDiagnostics"]:
    if any(item["file"].endswith("/" + path) for path in ["infra/scripts/harbor_hermes_codex_oauth.py","infra/scripts/harbor_openbao_oauth.py","tests/test_harbor_openbao_oauth.py"]):
        print("ACE_DIAG", item["file"].split("/")[-1], item["range"]["start"]["line"] + 1, item["rule"], item["message"])
PY
        exit 1
    fi
    .venv/bin/python - <<'PY'
import json
from pathlib import Path
ledger = json.loads(Path("infra/ci/type-safety/legacy-diagnostics.json").read_text())
for path in ["infra/scripts/harbor_hermes_codex_oauth.py","infra/scripts/harbor_openbao_oauth.py","tests/test_harbor_openbao_oauth.py"]:
    print(f"ACE_PRUNE_FILE {path}")
    for key, count in sorted(ledger.get(path, {}).items()):
        print(f"ACE_PRUNE {key} {count}")
    print("ACE_PRUNE_FILE_END")
print("ACE_PRUNE_END")
PY
    git diff --stat
    exit 1
fi
.venv/bin/python -m unittest discover -s infra/ci/type-safety/tests
.venv/bin/lint-imports pyproject.toml --no-cache
.venv/bin/python infra/ci/type-safety/negative_probes.py
git diff --exit-code
