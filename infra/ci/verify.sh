#!/bin/sh
# Warm deterministic checks. Dependency installation and OCI builds are separate.
set -eu
cd "$(dirname "$0")/../.."
sh scripts/verify-pr.sh
node --experimental-strip-types --test infra/ci/*.test.mjs infra/worktrees/tests/git-worktree-lifecycle.contracts.test.ts infra/pnpm/tests/pnpm-layout-qualification.test.mjs
if command -v kubectl >/dev/null 2>&1; then
  kubectl kustomize infra/k8s/harbor >/dev/null
else
  echo 'Kustomize render NOT-RUN (kubectl missing)'
fi
