# Repository layout — infrastructure foundation

Keep one obvious location per artifact; not a copy of the old monorepo. The initial committed layout contains only real files. Infrastructure is physically grouped under infra/; GitHub workflow entrypoints stay in .github/workflows. Future product directories are created with their first actual artifact. Language/build tooling and package boundaries are decided in A, not by folder names.

```text
New-ACE-RAG/
  README.md                 concise product entry and links
  AGENTS.md                 short routing and durable rules
  .agents/
    skills/                 canonical project skills; one directory per skill
    *-manifest.json         pinned upstream integrity + license metadata
  docs/
    README.md               documentation map
    AGENTS.md               documentation-specific rules
    product/                FR/NFR PRDs and glossary (S)
    architecture/           domain/context model, views and layout (A)
    adr/                    one decision ledger (A)
    sdlc/                   process entry, provenance, inherited reference material
    operations/             actual setup/runbooks after working implementation
    research/               source-pinned findings, not process manuals
    reviews/                dated findings, not task tracking
  architecture/             executable fitness rules and rule tests (when justified)
  openspec/                 one canonical change/spec store (S behavior, A design, P/X plan)
  src/                      core + ports + native runtime adapters (after A)
  tests/                    deterministic unit/contract/integration tests
  benchmarks/               reproducible Harbor configs/rubrics/analysis
  scripts/                  bounded tooling only
  infra/
    nix/                    flake, lock, development/build toolchain
    hermes/                 pinned native runtime, profile policy and qualification
    oci-images/             Dockerfiles, artifact inputs
    helm/                   chart pins and values
    k8s/                    task policy, GitOps manifests
    scripts/                infrastructure tooling
    ci/                     shared CI checks
    worktrees/              inherited lifecycle and CoW tests
    pnpm/                   package-manager bootstrap and tests
    patches/                historical runtime compatibility patches
    release/                release evidence and promotion tooling
  pnpm-workspace.yaml       native repository-wide pnpm settings
  .github/                  scoped CI and PR templates when installed
```

Prefer deep cohesive modules; no service per bounded context. No global prompt copies, duplicate task trackers, root-level design files, checked-in graph indexes, model weights, secrets, raw provider traces or build artifacts. Separate reusable process reference from current product documents and immutable benchmark evidence from source. Keep all canonical skill files at the native discovery path, not split into parallel Hermes/Codex versions. Record provenance for external code and generated contracts; TypeSpec only where the accepted architecture calls for it. Scope module boundaries by observed interfaces; do not choose a language or framework in this layout proposal.
