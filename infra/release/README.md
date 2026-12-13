# Release evidence

The protected PR and runtime identity contract is reused from Hybrid-RAG. It is not a publisher. Stable release state, GHCR promotion, protected rollback and E2E receipts will be introduced only with an actual qualified New ACE image and deployment. No old release pointer is imported.

## Release numbering and ledger (inherited ACE contract)

Use `major.infra.logic`, not SemVer increment rules. Only the owner changes
major; a new major resets both other counters. Infrastructure increments the
middle counter, business logic the last, both increments both. No-impact
changes do not allocate a version. Failed allocations remain consumed even
after rollback. The original implementation and selected contract tests are
adapted from Hybrid-RAG at 68bcf196bc39405dc650f9439625553476ec6a20.

The ledger uses the old `infra/deployment/releases/local-k3s/` layout:
`version-policy.json`, `state.json`, immutable `versions/<version>.json`,
and `e2e-results/`. The single existing target registry is retained at
`infra/release/deployment-targets.json`. Initial state is 0.0.0 with no active
or stable version. The first combined candidate is 0.1.1; GitHub can mark its
release as pre-release without changing the version number.

The reused version/state functions and impact classifier are qualified by
deterministic CI. This does not yet publish OCI images, enforce PR declarations
at the workflow boundary, allocate a real bundle, or install/rollback the
platform. Bootstrap baseline snapshot and the old publication/promotion
workflow still need adaptation to actual New ACE image and chart identities.

## 0.1.1 experimental publication

The first explicit release request at `infra/deployment/releases/local-k3s/requests/0.1.1.json` records the owner-approved combined increment and hashes of the server-local exact benchmark/clean-build control archive. The existing OCI publication workflow now builds both runtime components from the merged main commit, publishes by digest, retains SPDX and registry provenance, then assembles the old-style version bundle and creates GitHub pre-release v0.1.1. The source tag and published version must not be overwritten. Release metadata contains the shared Hybrid-RAG platform pin, not a second platform or credentials. The published images are newly built artifacts, not the diagnostic images used to obtain earlier token counts.

The generated `0.1.1.json` and `state.json` are retained in the GitHub Release; record those exact bytes in the version ledger after publication verification. Publication consumes the version but does not advance activeVersion/stableVersion. No deployment or E2E pass is implied. Local control archives must be retained separately until uploaded to an authorized artifact store.

## Subsequent release requests and ledger reconciliation

Add exactly one new `requests/<major.infra.logic>.json` on main via ordinary
reviewed PR. The publication workflow computes impact since the last recorded
source using the inherited ACE classifier, validates the requested version and
major policy, and refuses an existing release or tag. Manual workflow dispatch
accepts the same exact request version for recovery; no manual tag creation.

After a successful publication, the independent ledger workflow checks asset
checksums, checks the tag against the publication source, regenerates the
immutable bundle using that trusted source, and compares its exact bytes before
staging the version and state. It opens an ordinary PR using the existing
repository-scoped ACE CI/CD App if configured; otherwise uses the standard
workflow token (subject to repository Actions PR settings). Verified bytes are
also retained as a workflow artifact. No direct main push or fabricated E2E,
active/stable change. The ledger workflow can be dispatched with an already
published version to recover an interrupted reconciliation.
