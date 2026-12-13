# Nix development shell

Use `nix develop ./infra/nix --no-write-lock-file`. Existing Nix installation is preferred; `../scripts/bootstrap-local-nix.sh` is a pinned Ubuntu x86_64 bootstrap for fresh authorized machines only. The lock reuses the legacy nixpkgs input; no host services are installed by the flake. Shell evaluation is not proof of a fresh full build.

Reuses the exact pnpm 11.29.0 package and patched Riftri 0.7.1 source build from Hybrid-RAG. `nix build ./infra/nix#ace-riftri --no-link` and `nix build ./infra/nix#ace-pnpm --no-link` select the existing artifacts; Nix evaluation resolved their existing store paths. The original release control is `ace-riftri-upstream`.

### Node toolchain

Node 24.22.2 LTS is available from the existing locked nixpkgs input.
All CI setup-node steps read the exact root `.node-version`. The flake
asserts its Node 24 package matches the mirrored `infra/nix/node-version`
because the flake source is scoped to that directory. A deterministic test
compares both files. Coordinate any Nix update changing Node with these pins.
