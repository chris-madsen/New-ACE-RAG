# Nix development shell

Use `nix develop ./infra/nix --no-write-lock-file`. Existing Nix installation is preferred; `../scripts/bootstrap-local-nix.sh` is a pinned Ubuntu x86_64 bootstrap for fresh authorized machines only. The lock reuses the legacy nixpkgs input; no host services are installed by the flake. Shell evaluation is not proof of a fresh full build.

Reuses the exact pnpm 11.29.0 package and patched Riftri 0.7.1 source build from Hybrid-RAG. `nix build ./infra/nix#ace-riftri --no-link` and `nix build ./infra/nix#ace-pnpm --no-link` select the existing artifacts; Nix evaluation resolved their existing store paths. The original release control is `ace-riftri-upstream`.

### One toolchain authority, two execution paths

The locked nixpkgs input and the existing pnpm package select Python, Node,
uv and pnpm. The lean shell and the full development shell reuse the same
package list. The lean shell excludes Riftri, BuildKit, Helm and other
release/deployment tools.

```sh
nix develop ./infra/nix#ci --no-write-lock-file
bash infra/ci/install-quality-deps.sh
sh infra/ci/verify.sh
bash infra/ci/quality-checks.sh
```

The version receipt `toolchain-versions.json`, root `.node-version`,
`node-version` and `python-version` here are generated from the flake,
not independent pins. After changing the flake or lock, run:

```sh
bash infra/nix/sync-toolchain.sh --write
bash infra/nix/sync-toolchain.sh --check
```

Commit the changed receipts together with the lock, and coordinate pnpm's
packageManager and dependency lock updates if its version changes. The
ordinary deterministic CI consumes these exact receipts, checks the actual
Python/Node/uv versions and uses the same checked-in test scripts as Nix.
If hosted setup cannot provision a selected version, it executes the actual
Nix shell; failures of tests are never bypassed by the fallback. Manual
workflow dispatch can explicitly choose Nix. The separate locked Nix
qualification runs on toolchain, dependency and CI changes and weekly;
it compares all generated versions against a fresh flake evaluation,
realizes the minimal shell using Nix's signed public binary cache, installs
locked dependencies, then records warm complete verification time.

No custom binary-cache service, mutable Nix store cache, or prebuilt OCI CI
image is required initially. Cold runner bootstrap, shell realization and
dependency installation are timed separately from warm checks; a new cache
or image is warranted only by measured benefit. Hosted binaries are
version-aligned, not claimed byte-identical to Nix builds. The actual Nix
arm is the reproducibility oracle.

The existing Node dependency installation remains `npm ci` against its
checked-in lock: shared pnpm storage is qualified but full npm graph and
cross-platform migration parity is not certified. The Nix shell exposes the
pinned pnpm for that later migration. External Hermes source qualification
keeps its reviewed upstream-compatible uv pin independently of New ACE's
own uv; this is not a second first-party version authority.
