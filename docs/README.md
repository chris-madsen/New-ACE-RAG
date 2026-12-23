# New ACE documentation

One authoritative location for each artifact. Architecture describes the system; requirements define outcomes; OpenSpec defines verifiable behavior and owns implementation acceptance. Do not repeat their contents in root README or create a parallel task ledger.

| Area | Entry point | Authority / status |
| --- | --- | --- |
| Product intent | [Functional PRD](product/PRD-functional.md), [Non-functional PRD](product/PRD-nonfunctional.md), [Glossary](product/GLOSSARY.md) | Agreed scope and targets; refinements traceable to legacy audit |
| Behavior and acceptance | [OpenSpec](../openspec/README.md) | Active foundation change: specs, provisional design, tasks and phase briefs (F01–F11); G02 pending |
| Architecture description | [Architecture](architecture/README.md) | Proposed model, views and repository layout (NACE-AD-001 edition 0.2) |
| Decisions | [ADR register](adr/README.md) | Rationale and supersession; ADR-001–008 proposed, ADR-009 accepted (quality scope only) |
| Development governance | [SDLC](sdlc/README.md), [stage flow](sdlc/flow.md), [AGENTS](../AGENTS.md) | Risk-based stage selection and evidence requirements |
| Operations and assurance | [Benchmark workflow](operations/benchmark-workflow.md), [local CodeGraph diagnostic](operations/local-codegraph-prototype.md) | Planned workflow and diagnostic observations; working runbooks added when verified |
| Research | [CodeGraph baseline](research/codegraph-baseline.md), [Foundation reuse notes](research/foundation-reuse-notes.md), [legacy requirements reconciliation](research/legacy-spec-reconciliation.md) | Source-specific historical facts and candidate decisions |
| Reviews | [Architecture review](reviews/2026-12-13-new-ace-architecture-review.md) | Dated source-specific findings; never a second acceptance ledger |

Use [docs-scoped instructions](AGENTS.md). Explicit owner decisions and accepted ADRs govern design; PRDs and applicable OpenSpec define scope/behavior; code and observed evidence establish actual readiness. Historical records do not override newer authority. No empty view files, obsolete duplicated documentation root or root-level implementation plan.
