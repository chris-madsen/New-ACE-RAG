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

## CI/CD migration audit (2026-12-13)

Compared Hybrid-RAG at 68bcf196bc39405dc650f9439625553476ec6a20 with
New-ACE-RAG at af96e66f65bf4e99597c50edf91aa9ca8395781b.
Old ACE had 25 workflow files; New ACE had 6. This is not a one-for-one
migration because the old application, CBM, Bifrost builds and TypeSpec
contracts are not New ACE components.

| Legacy capability | New ACE status |
|---|---|
| Dependabot weekly reviewed updates | Restored for Actions, Nix and Docker; upstream source pins and JSON build args still need coordinated updates |
| PR template | Restored unchanged |
| Node toolchain | Upgrade inherited Node 22 to locked Node 24.22.2 in Nix and CI |
| SBOM and provenance | Retained; update old Node 20 Actions to Node 24 releases |
| GitHub App release PR identity | Code reused; installation/Actions variables and secret not configured in New ACE. First ledger was generated by workflow and its PR opened with authorized GitHub connector |
| Harbor publish/runtime, OAuth, release ledger | Reused/adapted; publication works, deployment qualification and rollback pending |
| OpenSpec | Reused |
| Riftri and pnpm | Core packages and tests reused; full native filesystem/worktree CI matrix not fully migrated |
| Betterleaks, actionlint, zizmor | Legacy reusable checks not migrated; no new mandatory gates introduced here |
| Lychee offline/remote Markdown checks, reviewable PR documentation policy | Not migrated, template restored |
| OSV, dependency usage reports | Not migrated; inspect actual pinned Hermes/Harbor locks, not unrelated legacy manifests |
| CodeQL, targeted mutation | Not migrated; adapt to new domain code when present |
| GHCR retention | Not migrated; must protect all published New ACE releases, pilot images and attestation graphs before enabling deletion |
| Full scheduled CI, static typing/lint, property tests | Partial deterministic CI only; adapt once corresponding domain packages exist |
| GitOps promotion, platform E2E and rollback | Not yet qualified; shared platform remains under old ACE ownership |
| CBM, Bifrost server/plugin, old memory providers, TypeSpec and legacy TS/Rust/Go app contracts | Intentionally not copied |

The upstream SBOM action v0.24.4 commit dfcb83b97731532d72be422cbc51ee64adb6fd56
declares node24. The attestation composite v4.2.2 commit
4d101475d8b20a2381f78447822ac1eab6504dd8 uses actions/attest v4.2.1
(commit 508db95dd578ae2727ebd6217d5ba78e4fbda05d), also node24. The preceding
pins used node20. All other directly referenced JavaScript Actions were
verified as node24 before this change. Existing release v0.1.1 stays immutable;
this infrastructure change belongs to the next release.

### Shared engineering reuse follow-up

Restored the original pinned Betterleaks, Zizmor, Actionlint installers,
security and Lychee workflows with fixtures, CodeQL SARIF gate and tests,
OSV reports, native TypeScript 7 compiler identity plus retained TS 6 API,
strict type checking, ESLint, Knip, nightly deterministic and targeted
mutation checks, pnpm worktree qualification and Riftri upstream control.
Adapted package manifests/locks to the engineering-only dependency graph;
no old application runtime dependencies. The previous npm/pnpm discrepancy
was one newly released minimatch version: pin both to 11.0.12 without disabling
pnpm release-age policy. GHCR retention reuses the planner and graph tests,
protects every recorded remote release, and inventories only (no deletion).

GitOps promotion/rollback preparation verifies exact tagged configuration
bytes, consumes the pinned chart and image references and renders candidate
inputs. It does not update active/stable state or apply live jobs; shared
platform admission, real Harbor E2E and a stable version are required before
actual promotion or rollback. The ACE CI/CD App identity is still an external
setup prerequisite: install the existing App for New-ACE-RAG and configure
ACE_CICD_APP_ID / ACE_CICD_APP_PRIVATE_KEY through the authorized repository
settings. Never copy key bytes into Git. The release ledger workflow now
reports missing configuration explicitly instead of trying an unauthorized
workflow token. First release 0.1.1 remains immutable.

### Qualification follow-up

Both pnpm project and global worktree storage/smoke checks completed on Linux
with the same 215 package identities and SHA-512 lock integrity. The second
installation was offline (1 s in each layout); evidence in
docs/research/evidence/new-ace-pnpm-qualification-2026-12-13.json. No
cross-platform migration certification is implied. GHCR retention now also
runs a read-only inventory when its implementation changes on main.
The existing ACE App ID is recorded in release-automation-app.json; configure
its repository installation and Actions variable/secret via the owner's
authorized GitHub settings. A new 0.2.1 publication request checkpoints the
infrastructure changes and provides a second artifact for a later real
rollback qualification. Publication is independent of stable deployment.

GHCR live inventory workflow 49160321310 returned 0 deletion candidates,
three OCI manifests per package including attestation objects. Scheduled
retention is now limited to untagged verified orphans, preserving all tagged
roots (including unknown experimental tags), all release ledger roots and any
archived benchmark roots actually present in the registry. Deletion is deferred
while a release request is not recorded; complete graph and unchanged inventory
checks remain inherited. Push and manual dispatch remain read-only. No real
manifest deletion has occurred yet.

### Real two-version release qualification

The v0.2.1 immutable bundle was downloaded with all 19 assets, checksummed,
re-generated byte-for-byte from its exact tag and both GHCR manifests verified.
The release-ledger workflow passed verification but lacked the installed ACE
App credentials to open its PR. The verified bundle/state are recorded
unchanged here. Published v0.1.1 completed an isolated Flux HelmRelease/Harbor
Gin job on the actual GHCR digest with artifact integrity reward 1 and native
CodeGraph Explore. A separate New ACE GitOps qualification target under
infra/k8s/flux/local-k3s/release-qualification is intentionally job-based:
exact release values plus platform-owned workspace bindings, local pinned
Gin task image, distinct output claim per attempt. It does not modify the old
ACE application deployment or claim production-wide stable status.

The two-version controlled rollback drill succeeded: Flux applied New ACE
0.2.1 qualification manifests at 171bc46, then reverted desired state via
PR #30 to the exact 0.1.1 published digest at 162ff82. Both completed real
Harbor Gin runs with integrity reward 1 and native CodeGraph Explore.
The local-k3s ledger active/stable pointer now denotes the isolated qualified
runtime target, not full product quality or token savings certification.
Highest assigned version remains 0.2.1; neither successful version is marked
failed. Failure-triggered unattended production rollback remains unqualified.
GHCR inventory 49162662445 verified both releases and their manifest graphs,
12 manifests, zero deletion candidates. The scheduled prune is restricted to
verified untagged orphans. Existing App repository installation and key remain
an external administrative prerequisite for automatic release-ledger PRs.


## Standalone Runner cleanup (2026-12-14)

The original Harbor adapter inadvertently made the legacy Bifröst endpoint,
workspace signer, routing key and retired ContextEngine options mandatory.
The standalone adapter removes those active dependencies. Retain the shared
OAuth grant and refresh Lease, isolated Kubernetes terminal, original CodeGraph,
native Hermes, Nix, release tooling and generic worktree support. Remove the
Bifröst image pin from new platform receipts and omit its signing plugin from
new OCI payloads. Existing immutable legacy qualification/rollback manifests
and their evidence remain untouched. Direct native routing is fixed to the
provider's subscription endpoint; a public-source reference benchmark does
not qualify private-data final-send controls.
