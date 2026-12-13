#!/usr/bin/env bash
# Run both positive gates in the same disposable mount namespace.
set -euo pipefail
ace="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
"${1:?python}" "$ace/infra/worktrees/tests/riftri-source-compatibility.py" "${2:?Hermes source}" "${3:?volume}" "${4:?backend}"
bash "$ace/infra/worktrees/tests/riftri-ace-checkout-readiness.sh" "$3"
