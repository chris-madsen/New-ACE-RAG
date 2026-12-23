# New ACE architecture description

**AD:** NACE-AD-001, edition 0.2 (review refinements, proposed). **Requirements baseline:** `0e6fd28b17170c837ecefd60a39ab28d52f444d4`. No product runtime is implemented in this repository yet. The architecture describes a proposed target, not a deployed system or certification.

The structure adopts ISO/IEC/IEEE 42010:2022 concepts used by Hybrid-RAG, not a claim of formal conformance. The canonical change is [New ACE foundation](../../openspec/changes/new-ace-foundation/design.md).

| Artifact | Concern / purpose |
| --- | --- |
| [Architecture model](model.md) | Strategic DDD, Event Storming, tactical functional model, module seams |
| [Runtime and integration views](views/runtime.md) | C4 context/container/component, sequences, role/mode switching |
| [Security and deployment views](views/security-deployment.md) | DFD/trust boundaries, worktree and provider isolation, Nix/k3s/GitOps |
| [Quality and governance views](views/quality-governance.md) | Kanban lifecycle, benchmark design, DbC and fitness functions |
| [Upstream qualification](../research/architecture-source-evidence.md) | Observed source facts, reusable mechanisms and gaps |
| [Decision register](../adr/README.md) | ADRs (proposed and accepted), alternatives, consequences and status |
| [AC crosswalk](../../openspec/changes/new-ace-foundation/design.md#acceptance-crosswalk) | All 36 behavioral ACs to owner, interface, decision and oracle |
| [Repository layout](repository-layout.md) | Target placement; create source modules only with implementation |

Stakeholders: developer (low overhead and intuitive controls); Architect (reliable evidence and decisions); Programmer (correct scoped edits); reviewer (independent oracles); operator (reproducible, secure release/recovery); external orchestrator (native worker lifecycle); evaluator (matched complete cost and quality). Their concerns are addressed by the linked views and AC crosswalk. Conflicting interests (latency vs semantic coverage, compression vs fidelity, concurrency vs security) are explicit in ADRs. Correspondence: task/workspace/turn/attempt identities in runtime, security and quality views refer to the same scoped run; an operational card or a tool receipt never grants canonical acceptance or provider permission.

ADR-001–008 remain proposed until owner review; [ADR-009](../adr/ADR-009.md) is accepted for the type-safety quality policy only. No broader G02 approval, deployment, actual benchmark, or independent planning synthesis is claimed.

## Review reconciliation

[Architecture review](../reviews/2026-12-13-new-ace-architecture-review.md) H-01–H-09 is addressed in the owning model, runtime/quality views, source inventory, ADRs and phase plans. First local native CodeGraph prototype is an early diagnostic, not full F01 acceptance; Kubernetes, Kanban, UI, complete Minimal/Full and independent plan evidence are not prerequisites for that first offline tool call. All required later gates remain in force. See [design](../../openspec/changes/new-ace-foundation/design.md) for phase-specific qualification. No new scope, service or store.
