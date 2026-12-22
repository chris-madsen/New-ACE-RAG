# Infrastructure

All infrastructure definitions and build/release tooling live here. Run Nix from the repository root with `nix develop ./infra/nix`. GitHub Actions entrypoints remain in `.github/workflows` by platform convention; their shared scripts belong in `infra/ci`. Root `scripts/` is for local product diagnostics, not deployment.

- `hermes/`: pinned native runtime, shared subscription binding and offline qualification.
- `nix/`: pinned development/build environment; no host service installation.
- `oci-images/`: Dockerfiles and immutable upstream image/tool inputs. OCI builds use BuildKit, not a Docker daemon.
- `helm/`: pinned upstream chart reference and workload values.
- `k8s/`: scoped manifests and GitOps boundary. No automatic apply.
- `scripts/`: exact source fetch and infrastructure tooling.
- `ci/`: local/CI verification entrypoints and the [type-safety quality gate](ci/type-safety/README.md).
- `deployment/`: release-bundle preparation, deployment candidate tooling and local-k3s release ledger.
- `worktrees/`: inherited PR-aware lifecycle and CoW qualification.
- `pnpm/`: inherited runtime/bootstrap and layout qualification.
- `patches/`: historical Hermes compatibility patches (not activated).
- `release/`: reusable evidence contracts, eventual promotion tooling.

See [reuse inventory](reuse.md). Do not duplicate the old host platform, import old credentials or activate legacy GitOps resources. Initial artifacts are local/render candidates, not a production deployment.

Observed validation: pinned Nix flake realization, warm deterministic CI and type-safety gates, OCI builds and GHCR publications (`0.1.1`, `0.2.1`, `0.3.2`), GHCR retention dry-run inventory, and local-k3s Flux deployment and rollback drills (`0.2.1` to `0.1.1`) are recorded in [reuse inventory](reuse.md) and `infra/deployment/releases/local-k3s/state.json`. Experimental release `0.3.2` is not promoted to stable; production CD qualification remains pending.

Reused tools: [CoW worktrees](worktrees/README.md), [pnpm](pnpm/README.md).
