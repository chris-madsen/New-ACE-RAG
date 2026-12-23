#!/usr/bin/env bash
# Fetch the pinned Harbor contributor source for an in-cluster Runner image.
set -euo pipefail
umask 077
readonly root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
readonly revision="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["harborRevision"])' "$root/infra/oci-images/runner-image-inputs.json")"
readonly repository='https://github.com/tenstorrent/harbor.git'
if [[ "$#" != 1 ]] || [[ "$1" != /* || -e "$1" || -L "$1" ]]; then
  printf '%s\n' 'Usage: fetch-harbor-kubernetes-source.sh NEW_ABSOLUTE_DIRECTORY' >&2
  exit 2
fi
readonly target="$1"
mkdir -- "$target"
git -C "$target" init --quiet
git -C "$target" remote add origin "$repository"
git -C "$target" fetch --no-tags --depth=1 origin "$revision"
git -C "$target" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$target" rev-parse HEAD)" = "$revision"
