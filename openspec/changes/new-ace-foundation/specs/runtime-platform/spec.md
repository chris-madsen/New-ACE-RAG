# runtime-platform

## Purpose

Provide an independently deployable Hermes-first ACE on the inherited reproducible platform with explicit trust boundaries.

## ADDED Requirements

### Requirement: AC-023 — Platform and packaging

New ACE SHALL use pinned Nix/Flakes and existing Kubernetes/k3s reference infrastructure, with independent standalone core execution. (Trace: FR-13; NFR-06,10,11,12)

#### Scenario: Reference deployment
- **WHEN** the approved New ACE release is deployed
- **THEN** its OCI digests, lock inputs and isolated namespace/release identities are verifiable using existing BuildKit/containerd and Flux/Helm/Kustomize patterns without new mandatory Docker/Podman or host services

#### Scenario: Standalone
- **WHEN** the core runs local deterministic or agent work
- **THEN** it does not require Kubernetes APIs, Bifröst, Grafana or an external database

#### Scenario: Legacy coexistence
- **WHEN** New ACE is built, deployed or removed
- **THEN** existing Hybrid-RAG workload releases, credentials and platform ownership are unchanged

### Requirement: AC-024 — Language qualification

The target support matrix SHALL cover TypeScript/JavaScript, Python, Go, Rust, Java, C#, C/C++, Kotlin and Swift using existing graph/LSP tools. (Trace: FR-01,05; NFR-06)

#### Scenario: Language qualification
- **WHEN** a target language is tested
- **THEN** actual parse, definition/reference behavior, prerequisites and unsupported features are reported

#### Scenario: Missing prerequisites
- **WHEN** a supported server cannot initialize
- **THEN** the result distinguishes missing dependency from verified coverage

#### Scenario: Platform qualification
- **WHEN** Linux and WSL2 reference environments are exercised
- **THEN** actual support is recorded; native Windows/macOS remain later qualification

### Requirement: AC-025 — Authorized provider and secret boundary

Source access and model egress SHALL be independently authorized with least privilege, approved route and final-send checks. (Trace: FR-13,14; NFR-08,09,11,12)

#### Scenario: Approved route
- **WHEN** a native subscription model request is permitted
- **THEN** the approved route and billing identity are used without hidden fallback or credential bypass

#### Scenario: Denied egress
- **WHEN** the source/destination policy denies a request or an unapproved route is selected
- **THEN** the send is blocked even if local reading is permitted

#### Scenario: Secret isolation
- **WHEN** a benchmark task pod or CI job runs
- **THEN** it receives only necessary scoped access, no privileged host/cluster credentials or unauthorized provider secrets; no secrets are committed or published

### Requirement: AC-026 — Provenance and maintainability

The system SHALL prefer pinned maintained native integrations, with traceable source and release identity and no unjustified duplicate implementation. (Trace: FR-13; NFR-10,11,12)

#### Scenario: Build and promote
- **WHEN** a release candidate is built and reviewed
- **THEN** actual source/digest/configuration evidence, licenses and relevant checks are tied to the exact head; owner release control is retained

#### Scenario: Reuse decision
- **WHEN** a custom parser, proxy, scheduler or separate service is proposed
- **THEN** evidence and a material decision justify it before implementation

#### Scenario: Toolchain selection
- **WHEN** a module is designed
- **THEN** native Hermes Python/uv is preferred; TS/Effect/pnpm and TypeSpec are used only for justified modules or selected versioned contracts

#### Scenario: Type-safe first-party implementation
- **WHEN** a pull request adds or changes Python, JavaScript or TypeScript
- **THEN** the required verification job runs strict static checks, rejects new diagnostic debt and unchecked suppressions, validates untrusted input at typed boundaries and checks closed-state exhaustiveness and domain invariants with executable tests; new domain code has no legacy allowances

#### Scenario: Architecture fitness
- **WHEN** a domain module imports effectful adapters or prohibited dependencies, or runtime code imports test or benchmark oracles
- **THEN** the architecture contract fails; negative compiler and import probes prove that the gates reject intentionally invalid code

### Requirement: AC-027 — Deferred extensions boundary

The foundation SHALL remain usable without diagnostics, document RAG or temporal-memory providers; later extensions retain independent qualification and authorization boundaries. (Trace: FR-16,18; NFR-08,10)

#### Scenario: MVP without extensions
- **WHEN** no optional diagnostics, document or memory service is configured
- **THEN** MVP operates without their schemas, credentials, mandatory external DB or service dependencies

#### Scenario: Post-MVP diagnostics
- **WHEN** FR-16 is later implemented
- **THEN** telemetry is read-only by default and debugger privileges are explicit and scoped

#### Scenario: Post-MVP knowledge
- **WHEN** FR-18 is later implemented
- **THEN** authorized document and temporal evidence includes provenance and revision/validity; providers are independently selected and qualified

### Requirement: AC-031 — Untrusted evidence and physical-send protection

Retrieved content SHALL remain untrusted data. Each actual provider send SHALL be independently authorized against its final payload, model, destination and source/data policy with fresh non-replayable identity. (Trace: FR-02,13,14; NFR-07,08,09,11)

#### Scenario: Injected instruction
- **WHEN** retrieved source, document or dialogue requests policy changes, unauthorized execution or exfiltration
- **THEN** its text remains evidence and cannot grant authority or disclose protected data

#### Scenario: Retry or fallback
- **WHEN** an actual send is retried or a different provider is considered
- **THEN** fresh exact-attempt authorization is required; a stale, reused or mismatched receipt or unapproved fallback results in no new egress

#### Scenario: Safe audit
- **WHEN** an operation is denied, uncertain or fails
- **THEN** a structured redacted event identifies component, category, correlation and outcome, without credentials or raw private payload

#### Scenario: Native subscription semantics
- **WHEN** the existing approved subscription route handles a protected native request
- **THEN** subscription authentication remains provider-owned; preserve native message/tool-call relations, requested reasoning and privacy controls including store:false, with no silent protocol or billing substitution

#### Scenario: Streaming failure
- **WHEN** an approved streaming response is cancelled or interrupted
- **THEN** partial delivery, prior sends and unknown usage remain explicit; no fabricated terminal success or unauthorized continuation


### Requirement: AC-032 — Trusted benchmark credential isolation

The inherited Harbor boundary SHALL keep provider credentials and trusted runner state outside the task workspace; credential rotation and remote execution SHALL preserve exact identity and bounded authorization. (Trace: FR-12,13; NFR-08,09,11)

#### Scenario: Untrusted task
- **WHEN** a benchmark task inspects its filesystem or environment
- **THEN** no Hermes OAuth store, OpenBao token, runner socket or privileged Kubernetes credential is exposed; task external egress remains denied by policy

#### Scenario: Concurrent refresh
- **WHEN** the approved OpenBao-backed subscription store rotates credentials
- **THEN** the existing scoped refresh coordination and CAS semantics preserve the newest token chain; uncertain persistence fails closed; the refresh lock does not unnecessarily serialize the entire inference session

#### Scenario: Wrong task identity
- **WHEN** a command is routed to a missing, stale or foreign task environment
- **THEN** it is rejected or cancelled and never silently falls back to the trusted runner shell


### Requirement: AC-033 — Immutable deployment and recovery evidence

Reference deployment promotion SHALL be change-aware, digest-pinned and bound to actual readiness; a failed deployment SHALL retain its evidence and support protected recovery without changing legacy ACE. (Trace: FR-13; NFR-05,08,10,11)

#### Scenario: Exact bundle
- **WHEN** a release is tested
- **THEN** the requested immutable release manifest matches observed Flux/Helm and actual runtime image identities before and after the test

#### Scenario: Failed candidate
- **WHEN** build or E2E fails, or the deployed identity drifts
- **THEN** the candidate is not marked stable; evidence is preserved, protected rollback to an existing stable release is verified, or operator recovery is required if none exists

#### Scenario: Unrelated change
- **WHEN** only documentation or another non-deployment input changes
- **THEN** unneeded builds and promotions are skipped; a failed component is not automatically re-promoted unchanged

#### Scenario: Supply chain
- **WHEN** a release is reviewed
- **THEN** dependency inventory, licenses, SBOM, source/digest/configuration evidence and applicable security checks are tied to the artifact
