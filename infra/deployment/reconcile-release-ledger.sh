#!/usr/bin/env bash
# Reconcile immutable publication receipts through an ordinary reviewed PR.
# Never deploy or advance active/stable, never execute a downloaded asset.
set -euo pipefail
umask 077
[[ $# == 2 && "$1" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ && "$2" =~ ^[0-9a-f]{40}$ ]]
tag="$1"; version="${tag#v}"; source="$2"
root="$(git rev-parse --show-toplevel)"
cd "$root"
[[ "$(git rev-parse "$tag^{commit}")" == "$source" ]]
git merge-base --is-ancestor "$source" HEAD
base=infra/deployment/releases/local-k3s
scratch="$(mktemp -d)"
cleanup() { git worktree remove --force "$scratch/source" >/dev/null 2>&1 || true; rm -rf "$scratch"; }
trap cleanup EXIT
mkdir "$scratch/assets" "$scratch/rebuilt"
gh release view "$tag" --json isDraft,isPrerelease,tagName --jq 'select(.isDraft == false and .isPrerelease == true) | .tagName' | grep -Fx "$tag"
gh release download "$tag" --dir "$scratch/assets"
# Validate the asset names and check every byte before using any metadata.
python3 - "$scratch/assets" <<'PY'
from pathlib import Path
import hashlib,re,sys
p=Path(sys.argv[1]); seen=set()
for line in (p/'SHA256SUMS').read_text().splitlines():
    m=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9][A-Za-z0-9._-]*)',line)
    if not m: raise ValueError('Unsafe checksum entry')
    digest,name=m.groups(); f=p/name
    if name in seen or name=='SHA256SUMS' or f.is_symlink() or not f.is_file(): raise ValueError('Invalid asset')
    if hashlib.file_digest(f.open('rb'),'sha256').hexdigest()!=digest:raise ValueError('Checksum mismatch: '+name)
    seen.add(name)
if seen!={f.name for f in p.iterdir()}-{'SHA256SUMS'}:raise ValueError('Unlisted asset')
print('Published release asset checksums verified:',len(seen))
PY
git worktree add --detach "$scratch/source" "$source"
request="$base/requests/$version.json"
cmp "$scratch/source/$request" "$scratch/assets/release-request.json"
for f in codegraph-publication.json harbor-runner-publication.json codegraph.spdx.json harbor-runner.spdx.json hermes.uv.lock harbor.uv.lock; do
  cp "$scratch/assets/$f" "$scratch/rebuilt/$f"
done
(cd "$scratch/source"; node infra/deployment/prepare-release-bundle.mjs "$request" "$source" "$scratch/rebuilt")
for f in "$version.json" state.json candidate-digests.yaml runner-values.yaml; do
  cmp "$scratch/rebuilt/$f" "$scratch/assets/$f"
done
if [[ -f "$base/versions/$version.json" ]]; then
  cmp "$base/versions/$version.json" "$scratch/assets/$version.json"
  echo "Release $version already recorded; no changes"
  exit 0
fi
# Do not overwrite another allocation or a newer active/stable pointer.
cmp "$base/state.json" "$scratch/source/$base/state.json"
cp "$scratch/assets/$version.json" "$base/versions/$version.json"
cp "$scratch/assets/state.json" "$base/state.json"
printf 'Verified exact release %s at %s; ledger staged, deployment unchanged\n' "$version" "$source"
