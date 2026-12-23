#!/usr/bin/env bash
# The flake selects versions. Hosted setup actions only consume generated receipts.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# -gt 1 ]]; then echo "usage: $0 [--check|--write]" >&2; exit 2; fi
mode="${1:---check}"
case "$mode" in
  --check|--write) ;;
  *) echo "usage: $0 [--check|--write]" >&2; exit 2 ;;
esac
export PATH="/nix/var/nix/profiles/default/bin:$PATH"
receipt="$(nix --extra-experimental-features 'nix-command flakes' eval --json ./infra/nix#lib.toolchainVersions --no-write-lock-file)"
python3 - "$mode" "$receipt" <<'PY'
import json
from pathlib import Path
import sys

mode, raw = sys.argv[1:]
versions = json.loads(raw)
files = {
    Path("infra/nix/toolchain-versions.json"): json.dumps(versions, sort_keys=True, indent=2) + "\n",
    Path(".node-version"): versions["node"] + "\n",
    Path("infra/nix/node-version"): versions["node"] + "\n",
    Path("infra/nix/python-version"): versions["python"] + "\n",
}
for path, expected in files.items():
    if mode == "--write":
        path.write_text(expected)
    elif not path.exists() or path.read_text() != expected:
        raise SystemExit(f"stale generated Nix toolchain receipt: {path}; run infra/nix/sync-toolchain.sh --write")
print("Nix lock and generated toolchain versions agree")
PY
