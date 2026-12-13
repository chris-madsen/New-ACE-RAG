# Infrastructure reuse inventory

Source: Hybrid-RAG at 4e0c679771435643697cbdcf24d8e20f60dc4df1 (Apache-2.0). See the source repository for original licenses. Imported/adapted:

| Old path | New path / adaptation |
| --- | --- |
| flake.nix, flake.lock | nix/flake.nix, flake.lock — retain nixpkgs lock; remove CBM, Bifröst and unrelated pins; no systemd host definitions |
| infra/k8s/app-template.oci-ref | helm/app-template.oci-ref — exact |
| infra/k8s/harbor-sandbox/buildkit-values.yaml, buildkit-image.ref | helm/buildkit-values.yaml, oci-images/buildkit-image.ref — rename builder and pin digest |
| infra/k8s/harbor-sandbox/runner-image-inputs.json | oci-images/runner-image-inputs.json — exact candidate upstream source/base pins |
| infra/k8s/harbor-sandbox/candidate-namespace-resources.yaml | k8s/harbor/task-policy.yaml — new namespace names, no legacy pull secret |
| scripts/fetch-{hermes-runtime,harbor-kubernetes}-source.sh | scripts/ — relocated path, exact pinned sources |
| infra/deployment/protected-pr-contract.mjs | release/protected-pr-contract.mjs — exact |
| .github/workflows/ace-openspec.yml | PR verification — reuse pinned actions and strict validation; drop old phase names |

Not copied: legacy runner Dockerfile depends on CBM binary, activation hooks and old transport tests. The standalone CodeGraph image is new. F02 must adapt runner, OAuth and task transport as a complete tested unit; F10 must adapt release publisher, ESO and Flux ownership. Do not claim those pieces are deployed or copy old release artifacts. Shared host services remain owned by existing platform. No secrets transferred.

Also reused the pinned legacy Nix bootstrap (not executed here). The local OCI build script targets an explicitly provisioned BuildKit and emits an archive only. No automatic publishing, live provider action, or deployment is enabled.

## Reuse extension (Hybrid-RAG@817faf87ece9e968155cee237a0c510fc9a699a2)

- `nix/{pnpm,riftri,riftri-source}.nix` and original source lock, exact Riftri patches/license (relocated inside Nix flake), historical Hermes patches/license.
- `scripts/git-worktree-lifecycle.mjs`, its 15 contract tests, `test/riftri-source-qualification.sh`, `test/riftri-source-compatibility.py`, `test/riftri-ace-checkout-readiness.sh` (relocated paths and project label only). Existing source qualification workflow adapted to these paths and manual dispatch, not reimplemented.
- `integrations/hermes/ace-workspace-routing/pnpm_runtime.py`, `scripts/qualify-pnpm-layout.mjs`, existing layout test and global pnpm-workspace settings. Legacy dependency overrides and lockfiles remain in their original project.
- `infra/deployment/github-app-auth.mjs` and exact contract tests with relocated import.
- `scripts/deployment-plan.mjs`: original change selection, digest update and catch-up logic; only relocated paths and New ACE component/target configuration. No old deployment state or secrets. Candidate digest markers are intentionally zero until an actual reviewed publication; not Kubernetes manifests.
- `.github/workflows/ace-harbor-runner-publish.yml`: existing pinned checkout, Nix bootstrap, trusted BuildKit startup/shutdown, Skopeo digest-preserving publication and SBOM/attestation steps adapted to CodeGraph image only, manual main dispatch. No automatic cluster promotion.

The full legacy deployment-release/e2e scripts, trusted Runner with OAuth/terminal integration, and Flux release promotion are coupled to legacy components and remain to be adapted together in F02/F10. Do not claim a migrated or active CD system from a candidate image workflow. No provider, cluster, operator profile or old repository changes here.

## Hermes runtime and shared subscription reuse

Source Hybrid-RAG at 817faf87ece9e968155cee237a0c510fc9a699a2.
Imported historical patch receipts 0003–0008, the exact old native source
checks, original Harbor OAuth Lease/OpenBao/usage modules, task-terminal plugin
with its upstream Dispatch license, and existing workspace-routing plugin
(without optional CBM bootstrap). The imported Python tests have only path
adaptations and selected non-CBM routing cases. Close the inherited HTTPError
response before rethrowing the same redacted error; this fixes the resource
warning observed in the migrated test. The original shared auth record and
Lease coordinates are retained, not migrated into a separate credential store.
See hermes/README.md. Runner Helm values reuse the existing trusted identity,
with separate New ACE image/input/job names and unpublished digest marker.

## Release version policy and ledger

Source Hybrid-RAG at 68bcf196bc39405dc650f9439625553476ec6a20.
Ported version parsing/allocation, impact declaration/classification, state
transitions, failure/rollback contract and configuration-manifest hashing
from infra/deployment/deployment-release.mjs, with selected original tests.
Keep the same release ledger directory structure and independent counters;
adapt the component names, relocated path impact rules and target registry.
No old product versions, stable pointer, or credentials imported.
