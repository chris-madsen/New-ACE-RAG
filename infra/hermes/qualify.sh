#!/usr/bin/env bash
# Exact-source and native offline regressions. Use the already prepared locked fork interpreter.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
[[ $# == 2 ]] || { echo 'Usage: qualify.sh HERMES_CHECKOUT HERMES_PYTHON' >&2; exit 2; }
source="$(realpath "$1")"
python="$(realpath -s "$2")"
python3 "$root/infra/hermes/verify-native-runtime.py" "$source"
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
cd "$root"
# Fixtures use local synthetic data only. Do not inherit auth, actual profile or provider endpoint.
env -i HOME="$temp" HERMES_HOME="$temp/profile" PATH=/usr/bin:/bin PYTHONPATH="$source:$root" "$python" -B -m unittest discover -s infra/hermes/tests -p 'test_*.py'
env -i HOME="$temp" HERMES_HOME="$temp/profile" PATH=/usr/bin:/bin PYTHONPATH="$source:$root" "$python" -B "$source/tests/hermes_cli/test_harbor_oauth_refresh.py"
env -i HOME="$temp" HERMES_HOME="$temp/profile" PATH=/usr/bin:/bin PYTHONPATH="$source:$root" "$python" -B -c '
import importlib.util,sys
from pathlib import Path
p=Path("integrations/hermes/ace-workspace-routing/__init__.py")
s=importlib.util.spec_from_file_location("routing",p)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
m.verify_source(Path(sys.argv[1]), harbor=True)
print("Inherited native workspace signer source verification PASS")
' "$source"
