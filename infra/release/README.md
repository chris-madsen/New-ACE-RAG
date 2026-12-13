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
