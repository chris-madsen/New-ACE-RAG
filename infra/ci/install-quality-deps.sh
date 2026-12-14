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
# Reuse the verified Runner checkout, without installing Hermes dependencies.
hermes_source="$PWD/.venv/hermes-runtime-source"
if [[ ! -e "$hermes_source" ]]; then
    bash infra/scripts/fetch-hermes-runtime-source.sh "$hermes_source"
else
    python infra/hermes/verify-native-runtime.py "$hermes_source"
fi
# The exact upstream ABC omits two annotations. Patch only the disposable
# analysis view, never the source checkout or deployed runtime.
hermes_types="$PWD/.venv/hermes-type-source"
types_stage="$(mktemp -d "$PWD/.venv/hermes-type-stage.XXXXXX")"
trap 'rm -rf -- "$types_stage"' EXIT
git -C "$hermes_source" archive HEAD | tar -xf - -C "$types_stage"
(cd "$types_stage" && git apply --check "$OLDPWD/infra/ci/type-safety/hermes-interface-annotations.patch" &&
    git apply "$OLDPWD/infra/ci/type-safety/hermes-interface-annotations.patch")
rm -rf -- "$hermes_types"
mv -- "$types_stage" "$hermes_types"
trap - EXIT
npm ci --ignore-scripts --strict-peer-deps
