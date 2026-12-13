# New ACE foundation

## Why

Native coding agents and the previous CBM-based ACE show avoidable context and tool overhead, with uneven token economics. A separate CodeGraph-first ACE must achieve measurable savings at equivalent or better accepted-task quality, while preserving native Hermes behavior and the established reproducible platform.

## What Changes

- Introduce pinned CodeGraph retrieval, exact-source expansion, Serena/LSP risk-based verification, RTK and Headroom as independently qualified integrations.
- Provide independent Architect/Programmer roles, Turbo/Max Intelligence modes, and Auto or explicit SDLC routing, with convenient in-application selectors and CLI shortcuts.
- Enable isolated role pipelines, compact verified handoffs, independent review and external orchestrator compatibility.
- Establish Minimal and Full benchmark scopes, independent correctness gates, usage evidence and the approved latency/economics targets.
- Reuse the Nix/k3s platform, secure deployment and Harbor infrastructure without changing legacy ACE.
- Preserve later optimization experiments and post-MVP extension commitments in their approved priority; no mandatory post-MVP service in the foundation.

## Capabilities

### New Capabilities

- `code-context`: original graph discovery, exact evidence, semantic verification and freshness.
- `context-optimization`: safe command/result optimization and measured admission.
- `agent-profiles`: independent role/mode selectors, effective policy and bounded escalation.
- `sdlc-workflow`: risk-based stage selection, resume and independent gates.
- `agent-collaboration`: isolated workers, handoff, role pipelines and external worker boundary.
- `benchmark-evidence`: quality, token accounting, Minimal/Full performance and regression acceptance.
- `runtime-platform`: pinned native runtime, language compatibility, reproducible infrastructure and security.

### Modified Capabilities

None. This is a new repository; existing Hybrid-RAG capabilities are not modified.

## Impact

New repository only. Hermes and the upstream components, CI/OCI artifacts and reference k3s deployment are affected through later approved design and implementation. Core has no mandatory gateway, cluster API or external DB dependency. Existing subscription egress controls remain in force. No product implementation or infrastructure mutation in this requirements stage.

Source requirements: [Functional PRD](../../../docs/product/PRD-functional.md), [Non-functional PRD](../../../docs/product/PRD-nonfunctional.md), [Glossary](../../../docs/product/GLOSSARY.md), approved decisions Q1–Q12 at requirements commit `94278d8e44baafddcfec8f0bdbeb1a6d063925d4`. Priority P0 is the foundation; FR-15 (P1 experiments), FR-16–18 (P2 diagnostics/factory/document RAG/temporal memory) are deferred product requirements, not mandatory foundation implementation. Their boundary and traceability remain explicit in the specs; separate later OpenSpec changes will qualify concrete providers and behavior before implementation. No SWE fixture, role switching implementation, quality rubric or protocol is selected here. Architecture produces design.md and ADRs after these behavior specs; tasks.md and phase briefs follow. G02 and actual qualification remain pending.
