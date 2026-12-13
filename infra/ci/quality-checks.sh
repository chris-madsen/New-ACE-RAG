#!/usr/bin/env bash
# Same deterministic workload in the Nix and hosted toolchain arms.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH=src:infra/ci/type-safety
npm run check
npm run lint
if [[ -n "${BASE_SHA:-}" ]]; then
    .venv/bin/python infra/ci/type-safety/gate.py "$BASE_SHA"
else
    .venv/bin/python infra/ci/type-safety/gate.py
fi
.venv/bin/python -m unittest discover -s infra/ci/type-safety/tests
.venv/bin/lint-imports pyproject.toml --no-cache
.venv/bin/python infra/ci/type-safety/negative_probes.py
git diff --exit-code
