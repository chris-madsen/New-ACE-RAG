# Nix development shell

Use `nix develop ./infra/nix --no-write-lock-file`. Existing Nix installation is preferred; `../scripts/bootstrap-local-nix.sh` is a pinned Ubuntu x86_64 bootstrap for fresh authorized machines only. The lock reuses the legacy nixpkgs input; no host services are installed by the flake. Shell evaluation is not proof of a fresh full build.

Reuses the exact pnpm 11.29.0 package and patched Riftri 0.7.1 source build from Hybrid-RAG. `nix build ./infra/nix#ace-riftri --no-link` and `nix build ./infra/nix#ace-pnpm --no-link` select the existing artifacts; Nix evaluation resolved their existing store paths. The original release control is `ace-riftri-upstream`.
