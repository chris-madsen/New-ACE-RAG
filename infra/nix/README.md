# Nix development shell

Use `nix develop ./infra/nix --no-write-lock-file`. Existing Nix installation is preferred; `../scripts/bootstrap-local-nix.sh` is a pinned Ubuntu x86_64 bootstrap for fresh authorized machines only. The lock reuses the legacy nixpkgs input; no host services are installed by the flake. Shell evaluation is not proof of a fresh full build.
