#!/usr/bin/env bash
# Build the pinned Harbor Runner and its explicitly bound native Hermes adapter.
# Requires the existing explicitly provisioned BuildKit.
set -euo pipefail
umask 077
if [[ "$#" != 3 ]]; then
  printf '%s\n' 'Usage: build-harbor-runner-image.sh HARBOR_CHECKOUT HERMES_CHECKOUT NEW_ABSOLUTE_OUTPUT_DIR' >&2
  exit 2
fi
readonly harbor_source="$1" hermes_source="$2" output="$3"
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
readonly root
python_image="$(jq -er .pythonImage "$root/infra/oci-images/runner-image-inputs.json")"
python_version="$(jq -er .pythonVersion "$root/infra/oci-images/runner-image-inputs.json")"
uv_image="$(jq -er .uvImage "$root/infra/oci-images/runner-image-inputs.json")"
revision="$(jq -er .harborRevision "$root/infra/oci-images/runner-image-inputs.json")"
hermes_revision="$(jq -er .hermesRevision "$root/infra/oci-images/runner-image-inputs.json")"
hermes_repository="$(jq -er .hermesRepository "$root/infra/oci-images/runner-image-inputs.json")"
hermes_tree="$(jq -er .hermesTree "$root/infra/oci-images/runner-image-inputs.json")"
readonly python_image python_version uv_image revision hermes_revision hermes_repository hermes_tree
[[ "$hermes_repository" == "https://github.com/chris-madsen/hermes-agent.git" && "$hermes_tree" =~ ^[a-f0-9]{40}$ ]]
readonly tag="ghcr.io/chris-madsen/new-ace-harbor-runner:${revision:0:7}-hermes-${hermes_revision:0:7}"
[[ "$revision" =~ ^[a-f0-9]{40}$ && "$hermes_revision" =~ ^[a-f0-9]{40}$ ]]
[[ "$python_image" =~ ^docker\.io/library/python@sha256:[a-f0-9]{64}$ ]]
[[ "$uv_image" =~ ^ghcr\.io/astral-sh/uv@sha256:[a-f0-9]{64}$ ]]
[[ "$python_version" =~ ^[0-9]+\.[0-9]+$ ]]
case "${BUILDKIT_HOST:-}" in
  unix:///*) ;;
  kube-pod://*)
    [[ -n "${KUBECONFIG:-}" && -f "$KUBECONFIG" ]]
    kubectl --kubeconfig "$KUBECONFIG" config view --minify -o json |
      jq -e '.clusters[0].cluster.server | test("^https://(127\\.0\\.0\\.1|localhost):[0-9]+$")' >/dev/null
    ;;
  *) printf '%s\n' 'Use an explicitly provisioned local Unix or kube-pod BuildKit endpoint.' >&2; exit 2 ;;
esac
[[ "$output" == /* && ! -e "$output" && ! -L "$output" ]]
[[ "$(git -C "$harbor_source" rev-parse HEAD)" == "$revision" ]]
git -C "$harbor_source" diff --quiet HEAD --
[[ "$(git -C "$hermes_source" rev-parse HEAD)" == "$hermes_revision" ]]
[[ "$(git -C "$hermes_source" rev-parse HEAD^{tree})" == "$hermes_tree" ]]
[[ "$(git -C "$hermes_source" remote get-url origin)" == "$hermes_repository" ]]
[[ "$(tr -d '[:space:]' < "$hermes_source/.python-version")" == "$python_version" ]] \
  || { printf '%s\n' 'Pinned Python image does not satisfy the pinned Hermes source version.' >&2; exit 2; }
git -C "$hermes_source" diff --quiet HEAD --
[[ -z "$(git -C "$root" status --porcelain=v1 --untracked-files=all)" ]] \
  || { printf '%s\n' 'ACE checkout must be clean before building the pinned Harbor Runner.' >&2; exit 2; }
command -v buildctl >/dev/null
python3 "$root/infra/hermes/verify-native-runtime.py" "$hermes_source"
ace_commit="$(git -C "$root" rev-parse HEAD)"
mkdir -- "$output"
context="$(mktemp -d)"
trap 'rm -rf -- "$context"' EXIT
git -C "$harbor_source" archive "$revision" pyproject.toml uv.lock README.md LICENSE src packages | tar -xf - -C "$context"
mkdir -- "$context/hermes"
git -C "$hermes_source" archive "$hermes_revision" | tar -xf - -C "$context/hermes"
mkdir -p "$context/ace/scripts" "$context/ace/integrations/hermes" "$context/ace/hermes"
for name in harbor_hermes_codex_oauth harbor_native_usage harbor_openbao_oauth harbor_oauth_lease harbor_kubernetes_exec_proxy; do
  install -m 0555 "$root/infra/scripts/$name.py" "$context/ace/scripts/$name.py"
done
cp -a "$root/integrations/hermes/harbor_task_terminal" "$context/ace/integrations/hermes/"
install -m 0444 "$root/infra/hermes/native-runtime.json" "$root/infra/hermes/harbor-profile.json" "$root/infra/hermes/codegraph-instructions.md" "$context/ace/hermes/"
find "$context/ace" -name __pycache__ -type d -prune -exec rm -rf {} +
for name in prune auxiliary_lineage usage direct_route; do
  sed 's/from infra.scripts.harbor_/from scripts.harbor_/g' "$root/infra/hermes/tests/test_native_$name.py" > "$context/harbor_native_${name}_test.py"
  chmod 0444 "$context/harbor_native_${name}_test.py"
done
install -m 0444 "$root/infra/hermes/tests/runner_profile_smoke.py" "$context/runner_profile_smoke.py"
python3 - "$context/ace" "$ace_commit" "$revision" "$hermes_revision" <<'PYMANIFEST'
from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1])
files={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}
(root/"runtime-manifest.json").write_text(json.dumps({"schemaVersion":3,"aceSourceCommit":sys.argv[2],"harborRevision":sys.argv[3],"hermesRevision":sys.argv[4],"files":files},indent=2)+"\n")
PYMANIFEST
chmod -R a+rX "$context/ace" "$context/hermes"
buildctl --addr "$BUILDKIT_HOST" build --frontend dockerfile.v0 \
  --local context="$context" --local dockerfile="$root/infra/oci-images" \
  --opt filename=Dockerfile.runner --opt platform=linux/amd64 \
  --opt "build-arg:PYTHON_IMAGE=$python_image" --opt "build-arg:PYTHON_VERSION=$python_version" \
  --opt "build-arg:UV_IMAGE=$uv_image" \
  --opt "build-arg:HARBOR_REVISION=$revision" --opt "build-arg:HERMES_REVISION=$hermes_revision" \
  --output "type=oci,name=$tag,dest=$output/runner.oci.tar" --metadata-file "$output/build-metadata.json"
digest="$(jq -er '."containerimage.digest" | select(test("^sha256:[a-f0-9]{64}$"))' "$output/build-metadata.json")"
printf '%s@%s\n' "${tag%:*}" "$digest" > "$output/image.txt"
cp "$context/ace/runtime-manifest.json" "$output/inputs.json"
