#!/usr/bin/env bash
# Build only; never publish or deploy. Requires an explicitly provisioned builder.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
[[ $# == 1 && "$1" == /* && ! -e "$1" && ! -L "$1" ]] || { echo 'Usage: build-codegraph-image.sh NEW_ABSOLUTE_OCI_TAR' >&2; exit 2; }
case "${BUILDKIT_HOST:-}" in unix:///*|kube-pod://new-ace-buildkit*) ;; *) echo 'Explicit trusted New ACE BuildKit endpoint required' >&2; exit 2;; esac
buildctl --addr "$BUILDKIT_HOST" build --frontend dockerfile.v0 --local context="$root/infra/oci-images" --local dockerfile="$root/infra/oci-images" --opt filename=Dockerfile.codegraph --opt platform=linux/amd64 --output "type=oci,dest=$1"
sha256sum "$1"
