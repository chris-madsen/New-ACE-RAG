#!/bin/sh
# Warm deterministic checks. Dependency installation and OCI builds are separate.
set -eu
cd "$(dirname "$0")/../.."
sh scripts/verify-pr.sh
node --test infra/ci/release-contract.test.mjs
if command -v kubectl >/dev/null 2>&1; then
  kubectl kustomize infra/k8s/harbor >/dev/null
else
  echo 'Kustomize render NOT-RUN (kubectl missing)'
fi
