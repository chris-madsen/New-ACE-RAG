# New ACE foundation — architecture design

**Status: PROVISIONAL / NEEDS_RESEARCH / INDEPENDENCE_NOT_ATTESTED.** A-stage candidate on source `0e6fd28b17170c837ecefd60a39ab28d52f444d4`. No G02 or dependent implementation approval. Behavior unchanged from [proposal](proposal.md) and seven [capability specs](specs/). All 36 ACs are covered below. See [architecture description](../../../docs/architecture/README.md).

## Context and goals

AS-IS: repository has PRDs, behavior specs, skills and research only; no New ACE runtime. Prior diagnostic benchmark used Hermes 7d251d3 and original CodeGraph via thin bridge, not the proposed production integration. Current candidate source Hermes 9527545 / CodeGraph 6b9839f is inspected, not qualified. Source facts, reuse paths and remaining pin/compatibility work: [upstream evidence](../../../docs/research/architecture-source-evidence.md).

TO-BE: native Hermes Python extension with original CodeGraph discovery, risk-targeted Serena/LSP, independently qualified RTK and in-process Headroom, independent interactive role/mode/SDLC controls, optional protected native Kanban and existing reference infrastructure. No new agent loop, graph/index, scheduler, proxy, mandatory external DB or service per domain. Preserve native subscription route and original auth/security controls. Post-MVP document RAG, temporal memory, diagnostic and external factory integrations stay deferred.

## Design ownership and models

[Strategic/tactical functional DDD and Event Storming](../../../docs/architecture/model.md) defines immutable ADTs, pure policy interfaces, effectful adapters and ownership. [Runtime views](../../../docs/architecture/views/runtime.md) contain C4 context/container/component, investigation and switching diagrams. [DFD and deployment](../../../docs/architecture/views/security-deployment.md) describe trusted runner/task boundaries and Nix/k3s. [Quality and governance](../../../docs/architecture/views/quality-governance.md) defines native lifecycle, role pipelines, benchmarking and Meyer DbC/fitness. These are parts of this architecture description, not competing plans.

### Decisions and alternatives

- [ADR-001](../../../docs/adr/ADR-001.md): Native Hermes extension, not a second runtime. Proposed; rationale and rollback in ADR.
- [ADR-002](../../../docs/adr/ADR-002.md): Original graph and risk-based semantic verification. Proposed; rationale and rollback in ADR.
- [ADR-003](../../../docs/adr/ADR-003.md): One optimization per eligible surface. Proposed; rationale and rollback in ADR.
- [ADR-004](../../../docs/adr/ADR-004.md): Independent interactive role, mode and SDLC controls. Proposed; rationale and rollback in ADR.
- [ADR-005](../../../docs/adr/ADR-005.md): Native Kanban with protected canonical acceptance. Proposed; rationale and rollback in ADR.
- [ADR-006](../../../docs/adr/ADR-006.md): Trusted task and provider isolation. Proposed; rationale and rollback in ADR.
- [ADR-007](../../../docs/adr/ADR-007.md): Inherited reproducible platform and evidence-gated release. Proposed; rationale and rollback in ADR.
- [ADR-008](../../../docs/adr/ADR-008.md): Two benchmark scopes and protected economics. Proposed; rationale and rollback in ADR.

Prefer native Python/uv and upstream binaries, reuse legacy pure policy/projector and platform utilities only after source compatibility review. No TypeSpec now: no newly selected public versioned wire contract. Reuse existing native MCP and trusted Harbor IPC with their existing schemas; if new protocol is required, record material decision and TypeSpec applicability before implementation. Internal Python value types are not a second wire authority.

### Owner-authorized type-safety quality policy

[ADR-009](../../../docs/adr/ADR-009.md) applies before further core implementation. Closed Python unions, frozen dataclasses, Protocol ports and exhaustive matches preserve functional DDD. External data is decoded once at strict Pydantic boundaries; invariant checks, icontract and Hypothesis supplement static guarantees. Existing TS strict remains; inherited JS has JSDoc/checkJs, type-aware lint and guarded unknown inputs. The unconditional verification job enforces Basedpyright, Ruff, TypeScript Native, ESLint, shrinking diagnostic allowances and import contracts with negative tests. The initial typed Harbor usage receipt seam does not complete AC-019 or any live agent acceptance. No other proposed ADR is accepted by this quality policy.

## Early feasibility gates

1. **G / T**: actual original CodeGraph MCP native lifecycle and scoped workspace in local and trusted runner/task topology. If remote native MCP is unavailable, qualify existing transport or propose minimal adapter. No privileged source mount, duplicate index or new general tool gateway. Validate graph freshness and exact-source evidence before claiming it.
2. **L**: qualify real Serena/LSP operations and risk-triggered verification in same workspace, without graph-warning dependency; unsupported semantic behavior explicit.
3. **O**: native RTK hook actual command mutation/approval and Headroom library transform/retention. Pin exact versions/licensing; disable unproven optimizer. No second proxy.
4. **U / W**: actual UI and native command capability lifecycle; test safe turn boundary or checkpoint/resume, then legacy protected native guard/projector compatibility and worker isolation. No prompt-only authority; no unqualified Kanban status mutation.
5. **B**: exact short real code-change fixture and frozen independent rubrics, Full SWE sample, actual current runner and matched Native. Prior D1–D5 are retrieval only; do not silently substitute synthetic edit. Prove complete Minimal within 180 seconds and ordinary warm affected checks 30 seconds; actual compliance unknown. Retain agreed workloads and quality; measured miss requires owner review, not scope reduction.
6. **T**: inherited Nix/k3s and trusted runner/egress exact identities, credentials, refresh CAS, final-send authorization, isolated releases. Offline before authorized live trial; separate owner egress approval.

Codes G (graph slice), L (semantic), O (optimization), U (controls), W (workflow), B (bench evidence), T (platform trust) are provisional ownership buckets, NOT tasks or a phase DAG. P/X creates executable slices after design review. Do not wait for all integrations before testing original CodeGraph. Owner-approved numerical targets remain unchanged.

## Acceptance crosswalk

Every AC maps to its proposed owner and decision, intended seam, provisional responsibility, deterministic oracle and actual provider/agent/platform oracle. Deterministic checks are not installed yet. No row implies PASS.

| AC | Owner | ADR | Interface/state | Responsibility | Deterministic oracle | Native / agent / provider oracle |
| --- | --- | --- | --- | --- | --- | --- |
| AC-001 | CE | 002 | native MCP explore | G | pinned server/schema and native tool availability | actual original call and source-backed result |
| AC-002 | CE | 002 | EvidenceRef / exact read | G | digest/range expansion and stale rejection | real worktree evidence |
| AC-003 | CE | 002 | risk/coverage | L | high-risk no-warning and unsupported cases | real LSP/compiler oracle |
| AC-004 | CE | 002 | native index scope | G | dirty workspace and generation races | real refresh/restart |
| AC-005 | EP | 003 | RTK pre-tool seam | O | rewrite, exit/errors and originals | actual command and matched incremental run |
| AC-006 | EP | 003 | result transform | O | protected output and restoration | observed model-visible transform |
| AC-007 | ER | 008 | optimizer admission | O | quality/usage rejection rules | matched preceding stack ablation |
| AC-008 | EP | 004 | selection | U | all role/mode pairs/defaults | actual profile receipt |
| AC-009 | EP | 004 | turn-boundary switch | U | pending/applied/rejected and task continuity | actual CLI/Desktop selection |
| AC-010 | EP | 004 | risk and escalation | U | budget/permission deny | observed bounded escalation |
| AC-011 | EW | 005 | scoped route | W | T0/T1/T2/hotfix and risk floor | actual native stage execution |
| AC-012 | EW | 005 | artifact fingerprint | W | stale/foreign inputs and scope | actual stage resume |
| AC-013 | EW | 005 | gate receipt | W | wrong head/forged/NOT-RUN | independent exact-head reviews |
| AC-014 | EW | 005 | Handoff | W | changed-revision and bounded references | actual architect/programmer handoff |
| AC-015 | EW | 005 | native Kanban | W | dependencies/rework, solo no scheduler | native worker pipeline |
| AC-016 | EW | 005 | native worker interface | W | identity/cancel/replay | scoped invocation and lifecycle |
| AC-017 | Platform/EW | 006 | worktree/profile isolation | T | cross-scope denied | actual 2/4 workers and resource evidence |
| AC-018 | ER | 008 | suite manifest | B | exact workload/arm IDs, baseline invalidation | complete Minimal/Full |
| AC-019 | ER | 008 | usage reconciliation | B | cache subsets, missing and failures | actual provider receipts |
| AC-020 | ER | 008 | quality/economics verdict | B | reject ungraded/unknown, threshold arithmetic | independently accepted matched runs |
| AC-021 | ER | 008 | timing receipt | B | clock boundaries, budget failures | 180s/30s/8h/2s measurements |
| AC-022 | ER | 008 | trial identity | B | manifest, activation and redaction | exact Harbor actual calls |
| AC-023 | Platform | 007 | artifact/release | T | lock/config and isolation | standalone + exact k3s run |
| AC-024 | CE | 002 | language matrix | L | unsupported/prerequisite cases | real language engines Linux/WSL |
| AC-025 | Platform | 006 | approved model route | T | deny/no fallback/least privilege | actual final-send evidence |
| AC-026 | Platform | 007, 009 | provenance | T | pin/license, strict types, fitness and no duplicate runtime | actual release artifact and type-safety gates |
| AC-027 | EP | 007 | optional providers absent | G | no mandatory external dependency | standalone foundation without extensions |
| AC-028 | CE | 002 | canonical exact read | G | escape, same-metadata race, bytes roundtrip | real source isolation |
| AC-029 | CE | 002 | coverage/cancel | G | failed required source, late/stale outcome | native restart/cancellation |
| AC-030 | CE | 002 | source/provenance | L | native evidence reuse and exact semantic distinctions | actual explore/LSP result provenance |
| AC-031 | Platform | 006 | physical attempt | T | untrusted data, replay, stream/partial | authorized native route actual wire |
| AC-032 | Platform | 006 | trusted runner | T | no secret or fallback shell, refresh CAS | task pod isolation and concurrent refresh |
| AC-033 | Platform | 007 | immutable bundle | T | failed/drifting candidate, no stable pointer | exact deployed E2E/rollback |
| AC-034 | ER | 008 | holdout and usage | B | protected tests/unknown and wrong-arm records | frozen actual matched evaluation |
| AC-035 | EW | 005 | independent planning/gates | W | scope, protected tests and input identities | attested separate contexts and actual checks |
| AC-036 | EW | 005 | protected native claims | W | atomic/replay/overlap/forged receipt | native refill, reject and recover |

## Risks, migration and rollback

No migration of old ACE data/runtime. Start from isolated pinned Hermes native baseline, then original CG, incremental proven optimizers, controls/semantic/workflow in dependency-ready slices; actual order in P/X. Disable candidate plugin or optimizer to return to last verified profile; keep prior immutable OCI deployment and evidence. Never roll back source by replacing user dirty worktree. Preserve exact task scope and terminal failure when cancelling. Native source and provider policy remain separately authoritative.

Main unresolved risks: task-scoped MCP execution and native metadata coverage, UI capability control compatibility, RTK actual mutation semantics, Headroom original recovery, native protected gate enforcement, exact short coding fixture and timing feasibility, matched current runtime pin and egress qualification. ADRs are proposed, no custom implementation approved by this design alone.

## Plan-refinement checkpoint and verification

Freeze common neutral R/S inputs at exact source above (PRDs, proposal, specs, source research, owner requirements); record spec tree identity with PR. The skills-led candidate is drafted in this context using actual architecture/domain-modeling/codebase-design and plan-refinement instructions. Native Skill invocation NOT_OBSERVED. Independent fresh A/B contexts have not been run or attested; no candidate A or canonical C synthesis claimed. Prepare isolated A from unchanged frozen baseline before synthesis; B's design/plan/briefs provisional until C after X. No fabricated independent review or second permanent ledger. Current document permits review and provisional P/X only, not dependent code or live provider runs. G02 pending.

## Architecture review reconciliation (H-01–H-09)

Review baseline and disposition: [review](../../../docs/reviews/2026-12-13-new-ace-architecture-review.md). Refine the existing architecture, not the behavioral scope or approved numeric thresholds. See the owning sections:

| Finding | Canonical refinement | Owning phase |
| --- | --- | --- |
| H-01 | [Scoped evidence completeness](../../../docs/architecture/views/runtime.md#scoped-evidence-completeness-and-high-risk-closure-h-01h-02) | F01/F06 |
| H-02 | Actual diff and frozen candidate risk reconciliation, same runtime section | F06/F09 |
| H-03 | F05 independent of F04; rejected/disabled disposition valid; tasks and briefs reconciled | F04/F05/F11 |
| H-04 | [Native output recovery](../../../docs/architecture/views/quality-governance.md#optimizer-output-recovery-h-04) | F04/F05 |
| H-05 | [Context map, Big Picture Event Storming and consistency walkthroughs](../../../docs/architecture/model.md#context-map-and-consistency-ownership-review-h-05) | F07/F09 |
| H-06 | [Compatibility matrix](../../../docs/research/architecture-source-evidence.md#compatibility-qualification-matrix-h-06) | Each integration owner |
| H-07 | [Economics/quality contract](../../../docs/architecture/views/quality-governance.md#economics-and-independent-verdict-contract-h-07) | F03/F11 |
| H-08 | [Native worker boundary](../../../docs/architecture/views/runtime.md#native-worker-boundary-candidate-h-08) | F09 |
| H-09 | [Historical gate scope](../../../docs/sdlc/README.md#active-gate-boundary-h-09) | SDLC/F01/F10 |

**Prototype-first boundary:** after scoped owner authorization, F01 first proves a local original CodeGraph native MCP invocation on real source with ordinary tools retained and basic authorized scope. A live model-selected invocation and short matched diagnostic may follow only through the already authorized route with appropriate permission; no Harbor/Kanban/Desktop/Full benchmark requirement for this initial local proof. Distinguish diagnostic local evidence, code-ready predecessor artifacts, and final AC acceptance. F01's full real-agent evidence may be collected during F03; F02 proves isolated task/runner trust before Harbor execution. Neither diagnostic completion nor an offline code-ready predecessor is a final ACCEPTED phase. Preserve full qualification obligations and owner G02 for material choices; no fake independent planning. Only demonstrated incompatibility reopens the relevant design, not absence of production proof today. No new runtime or external wire selected; TypeSpec still N/A.
