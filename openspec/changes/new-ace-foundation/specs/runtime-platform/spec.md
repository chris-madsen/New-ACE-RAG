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
