# Nix development shell

Use `nix develop ./infra/nix --no-write-lock-file`. Existing Nix installation is preferred; `../scripts/bootstrap-local-nix.sh` is a pinned Ubuntu x86_64 bootstrap for fresh authorized machines only. The lock reuses the legacy nixpkgs input; no host services are installed by the flake. Shell evaluation is not proof of a fresh full build.

Reuses the exact pnpm 11.29.0 package and patched Riftri 0.7.1 source build from Hybrid-RAG. `nix build ./infra/nix#ace-riftri --no-link` and `nix build ./infra/nix#ace-pnpm --no-link` select the existing artifacts; Nix evaluation resolved their existing store paths. The original release control is `ace-riftri-upstream`.

### One toolchain authority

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
ordinary deterministic CI uses the actual lean Nix shell on every PR,
and manual dispatch. The nightly workflow also runs it. It checks generated versions against a
fresh flake evaluation, realizes the shell through Nix's signed public
binary cache, installs locked project dependencies, and runs the same
deterministic/type-safety scripts as a developer. Warm verification uses
Nix's offline mode after setup. Failures are blocking; there is no fallback
that can hide a failed check. Nightly mutation/quality checks, OCI release
preflight and staged release-ledger verification also enter this shell.
The privileged release workflows keep token-bearing publication and
ledger operations separate from Nix verification.

Short specialized hosted jobs that do not need the complete shell consume
the exact generated Node and Python version files, rather than independent
version pins. Hosted binaries are version-aligned, not byte-identical to
Nix builds. The actual Nix verification is the reproducibility oracle.

No custom binary-cache service, mutable Nix store cache, or prebuilt OCI CI
image is required initially. Cold runner bootstrap, shell realization and
dependency installation are timed separately from warm checks; a new cache
or image is warranted only by measured benefit.

The existing Node dependency installation remains `npm ci` against its
checked-in lock: shared pnpm storage is qualified but full npm graph and
cross-platform migration parity is not certified. The Nix shell exposes the
pinned pnpm for that later migration. External Hermes source qualification
keeps its reviewed upstream-compatible uv pin independently of New ACE's
own uv; this is not a second first-party version authority.
