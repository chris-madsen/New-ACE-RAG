# New ACE foundation — architecture review

**Date:** 2026-12-13  
**Reviewed repository:** `chris-madsen/New-ACE-RAG`  
**Reviewed main commit:** `d857b25c549406cf1f007bd71715dd45339855d4`  
**Review type:** static architecture, requirements-to-design, threat-boundary and implementation-readiness review  
**Decision (owner-prioritized): KEEP THE ARCHITECTURE; START WITH A WORKING LOCAL PROTOTYPE.** The review identifies one concrete plan/DAG inconsistency (Headroom's unnecessary RTK dependency) and later integration/qualification risks. Absence of production proofs is expected at architecture stage and must **not** block a local Hermes + original CodeGraph prototype. G02/release/provider claims remain separate.

## Scope, evidence and limitations

Reviewed the functional and non-functional PRDs, glossary, architecture model and three views, ADR-001–008, foundation OpenSpec proposal/design and all seven behavior specifications, the single provisional tasks DAG, SDLC instructions, reuse/legacy reconciliation, and upstream-source evidence. Also inspected selected pinned Hermes plugin/MCP/terminal, CodeGraph installer and RTK hook source to check the plausibility of proposed seams.

This is **not** a code implementation review: this commit contains no New ACE runtime, executable phase briefs, benchmark runner, or deployed system. No local or cluster commands, provider calls, independent A/B planning sessions, benchmark runs, permissions checks or actual BUILD/ARCH/SEC/PLAN gates were executed. Existing numbers are diagnostic historical evidence, not newly reproduced measurements. This review is independent critique by one reviewer/context, **not an attested independent architecture candidate or G02 approval**.

Primary sources: [docs/product/PRD-functional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-functional.md), [docs/product/PRD-nonfunctional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-nonfunctional.md), [docs/architecture/model.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/model.md), [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md), [docs/architecture/views/security-deployment.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/security-deployment.md), [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md), [openspec/changes/new-ace-foundation/design.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/design.md), [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md), [docs/research/architecture-source-evidence.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/research/architecture-source-evidence.md). Links are pinned to the reviewed SHA.

## Executive assessment

The architecture is **directionally strong and notably better than an architecture consisting only of a list of tools**. CodeGraph-first exploration, risk-based Serena verification, upstream-first integration, Hermes-owned runtime/scheduler, bounded optimizer admission, exact source and physical-send trust, independent quality-first benchmarks, and the decision not to create a gateway/index/scheduler/database are well-motivated. The four logical bounded contexts are coherent in a Python modular monolith; proposed DDD/Event Storming/DbC, C4/DFD/deployment views and eight proposed ADRs are appropriately separated from PRDs and behavioral specifications. All 36 behavioral AC IDs have design ownership/crosswalk and provisional phase allocations. Deferral of documentation RAG, temporal memory, external factories and diagnostics is explicit, rather than a silent omission.

**Review calibration (owner clarification, 2026-12-13):** do not mistake missing runtime proofs for defects in an as-yet-unimplemented architecture. Start with Hermes + original CodeGraph operating locally and observe real tool calls and useful token/quality signals. The more demanding Harbor isolation, native Kanban protection, role-switching UI, full benchmark and deployment qualification belong to the phases that need them, not to an artificial pre-prototype checklist. The one immediate structural fix is to remove F04 as a hard predecessor of F05; see [PR #8](https://github.com/chris-madsen/New-ACE-RAG/pull/8).

| Dimension | Assessment | Why |
| --- | --- | --- |
| Product scope / FR-NFR trace | **Good, provisional** | Distinct FR/NFR and 36 ACs; targets and deferred scope explicit. |
| DDD and decomposition | **Good start, needs precision** | Reasonable bounded contexts, but some consistency boundaries and state proofs are conceptual. |
| Native/upstream reuse | **Good intent, unqualified seams** | Reuse avoids reinvention; source-level compatibility is not runtime proof. |
| Security and concurrency | **Sound direction; test when integrated** | Defer advanced threat qualification until Harbor/managed execution; retain basic isolation and no secret/egress bypass. |
| Benchmark design | **Strong principles; measurements pending** | Prototype with diagnostic trials first; exact suites and time targets matter at the benchmark acceptance stage. |
| Implementation readiness | **Proceed with F01 prototype; staged gates later** | There is no New ACE runtime yet. Missing formal evidence is expected; do not report it as an architecture failure. |

## Later-stage verification risks — not blockers to the first local prototype

The items below are useful integration test questions for **their respective phases**, not prerequisites to getting the first Hermes + CodeGraph slice running. The original review over-prioritized security/acceptance machinery at architecture stage. If a probe reveals a genuine incompatible interface, that is the point to revisit the affected ADR; otherwise avoid additional custom machinery.

### R-01 — Task-scoped CodeGraph/Serena execution seam: verify at Harbor integration

**Evidence:** [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md#L21-L49); [docs/architecture/views/security-deployment.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/security-deployment.md); [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md#L68-L84). The design places Hermes in a trusted runner and graph/LSP/terminal in a separate task domain. CodeGraph's upstream installer configures a local stdio MCP server; neither its installation nor Hermes between-turn MCP refresh proves that the MCP process runs in the **same isolated task worktree** as the terminal, without trusted runner file/credential access.

**Failure mode:** graph indexes the runner checkout or a stale/shared worktree while the agent edits a task checkout; a simplistic host mount leaks secrets or expands privilege; cancellation/reconnect attributes stale results to a new task. This invalidates FR-01/02/05 and AC-001/004/017/028/029/032.

**Required closure:** before F03, demonstrate local and Kubernetes task-pod end-to-end using the **actual pinned** Hermes + original CodeGraph MCP, native terminal and changed/untracked source; prove same canonical root and bytes, denied out-of-scope paths, no credentials/sockets in task, independent concurrent worktrees, cancellation and restart. Choose existing supported transport if possible. If impossible, propose a minimal transport change in ADR/G02 **before** implementing a custom broker. **Owner:** A feasibility gate, F01/F02. **Status:** NOT-VERIFIED.

### R-02 — Kanban acceptance authority: important for managed pipelines, not F01

**Evidence:** [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md#L5-L48); [docs/adr/ADR-005.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-005.md); [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md#L135-L148). The design correctly declares OpenSpec authoritative and native Kanban operational, but protected claim-to-acceptance enforcement depends on a legacy guard patch or an upstream transaction not qualified for the selected Hermes revision.

**Failure mode:** agent/direct Kanban API or alternative mutation path marks a phase complete or exposes successors despite missing independent gate, wrong profile/worktree, stale head, or protected test changes. Prompt or fail-open observer hooks cannot enforce this.

**Required closure:** enumerate *all* native task mutation/dispatch paths and their authority; define a single protected transaction/fencing seam and exact persisted task/claim/input/reviewer identities. Test forged receipts, direct card edits, replay, worker crash, duplicate projected cards, conflicts and 2/4-way refill on the pinned version. If a Hermes patch is truly necessary, record patch provenance, narrow upstream delta, compatibility pin and upgrade/rollback test. Do not equate card status with acceptance. **Owner:** ADR-005 / F09, with F02 trust. **Status:** NOT-VERIFIED.

### R-03 — Interactive switching: implement and verify when building F07

**Evidence:** [docs/product/PRD-functional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-functional.md#L21-L28); [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md#L98-L116); [docs/adr/ADR-004.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-004.md); [docs/research/architecture-source-evidence.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/research/architecture-source-evidence.md). Native command registration and a between-turn MCP refresh exist, but **do not prove** safe removal of previously exposed tools, capability mutation, Desktop selectors or task-preserving checkpoint/resume. Better Capabilities is a candidate, not an installed compatibility guarantee.

**Failure mode:** UI displays a changed label while old tools, permissions or budget remain effective; profile switching leaks history or loses task state; a capability is changed mid-turn.

**Required closure:** test the four role/mode combinations, all SDLC routes and pending/failed changes on an actual Hermes CLI and Desktop build. Record a requested-vs-observed configuration fingerprint, active tool inventory/authorization, safe turn epoch, and task-preserving checkpoint/resume. If the supported Desktop seam cannot implement the required UI, return a narrowly framed choice to G02 rather than shipping CLI-only as complete FR-07. **Owner:** ADR-004 / F07. **Status:** NOT-VERIFIED.

### R-04 — Minimal benchmark timing and quality: measure in F03/F11

**Evidence:** [docs/product/PRD-nonfunctional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-nonfunctional.md#L28-L47); [docs/product/PRD-nonfunctional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-nonfunctional.md#L102-L124); [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md#L50-L59). Minimal requires Gin, Excalidraw, OkHttp and one **real** code-change case. Historical Excalidraw Native alone took 181 s including setup; no selected fixed edit case, frozen quality rubrics, repeat design or qualified complete candidate timing exists. Original aggregate CodeGraph savings are ungraded, exclude unknown original timed-out spend, and cannot be advertised as accepted-task savings.

**Failure mode:** 180 s is met only by dropping cases, excluding time, choosing favorable retries, reusing mismatched baselines or weakening the oracle; aggregate savings hides severe OkHttp/Tokio regressions.

**Required closure:** freeze the real short case, independent source-grounded rubrics/holdout and all-arm identities; distinguish *candidate invocation vs full matched experimental cycle* in the 180 s contract; prewarm separately and report it, measure queue/preparation/provider/verification and wall clock; qualify reuse of an independently accepted Native reference with exact invalidation; run actual matched repeats and report per-case regressions, acceptance rate, usage completeness and uncertainty. If infeasible, provide measured alternatives to the owner rather than editing the requirement silently. **Owner:** ADR-008 / F03/F11. **Status:** NOT-VERIFIED; explicit existing feasibility warning.

### R-05 — Authorized final-send and concurrency: keep inherited controls, verify in F02

**Evidence:** [docs/architecture/views/security-deployment.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/security-deployment.md); [docs/adr/ADR-006.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-006.md); [openspec/changes/new-ace-foundation/specs/runtime-platform/spec.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/specs/runtime-platform/spec.md). The selected live route reuses authorized native subscription Responses through existing Bifröst and scoped OpenBao CAS; the standalone core remains gateway-independent. This separation is correct. But the new runner, model transport, exact final-byte/source authorization and refresh-only coordination are not yet qualified as a **single real path**.

**Failure mode:** a retry uses a stale authorization; task pod sees OAuth/runner socket; an unexpected provider fallback occurs; entire sessions serialize on a credential lease; a streaming error is counted as rolled back or zero tokens.

**Required closure:** pin actual runner, source policy, model route and physical-send proof surfaces. Run offline negative tests for replay, bad destination, denied source, revoked/rotated token, cancellation, partial stream, missing usage and forbidden fallback. After explicit live egress approval, test real send identity and two concurrent workers including refresh contention. Keep all credentials outside task. **Owner:** ADR-006/007 / F02. **Status:** NOT-VERIFIED; no authorization inferred from design.

### R-06 — A/B/C and phase briefs: planning artifacts for later formal acceptance

**Evidence:** [openspec/changes/new-ace-foundation/design.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/design.md#L82-L89); [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md#L68-L71); [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md#L54-L66). The candidate explicitly marks independence not attested, G02 pending, and P provisional. The phase ledger points to `phases/F01.md`–`F11.md`, but these files are not present in the reviewed tree.

**Required closure:** complete stage X with source-pinned, executable briefs (real paths, RED/GREEN tests, STOP/rollback, prerequisites and oracles). If independent A/B is required, use two genuinely isolated fresh contexts on the same frozen R/S inputs, then compare and synthesize canonical C; a second pass in the same context does not count. Do not create a second task ledger. Record G02 decisions explicitly before dependent changes. Independent offline research that does not assume unapproved decisions can proceed. **Owner:** A/P/X/G02. **Status:** CONFIRMED MISSING / correctly disclosed.

## High-priority design refinements (can be resolved in owning slices, without rewriting the architecture)

### H-01 — Define a falsifiable evidence-completeness and freshness contract

**Evidence:** [docs/architecture/model.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/model.md#L38-L62); [openspec/changes/new-ace-foundation/specs/code-context/spec.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/specs/code-context/spec.md). `Verified(items, coverage)`, `VerifiedEmpty(coverage)`, `SourceObservation` and `assess_coverage(required_sources, observations)` are a useful ADT start, but the **origin of the required source set**, completeness scope (file/symbol/query vs whole graph), index generation fencing, and proof that CG and LSP observed the same dirty-tree snapshot are underspecified. Static absence of an edge can never establish universal semantic absence.

**Refinement:** define scope as required-source identities and evidence classes; bind every observation to immutable content/manifest identity and provider generation; `VerifiedEmpty` only when every required provider/source returned valid current empty for the **declared query scope**; otherwise `Partial/Unresolved`. Specify TOCTOU revalidation on materialization and before high-risk acceptance, including untracked/same-metadata changes and stale asynchronous completion. Test empty, partial, missing-edge, concurrent edit and cancel/restart cases. **Owner:** CE / F01/F06.

### H-02 — Risk checks on proposed agent edits do not cover every shell write path

**Evidence:** [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md#L73-L97); [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md#L60-L66). The design already recognizes that an edit-intent hook cannot classify arbitrary shell writes. The missing closure is the exact **post-change protected reconciliation rule**.

**Refinement:** before managed high-risk acceptance, inspect actual diff and touched public interfaces at the authoritative worktree/head, compare against classified scope, and run independent compiler/LSP/test evidence or explicitly block acceptance when unsupported. Do not turn low-risk exploration into mandatory graph+LSP duplication. Test `sed`/script-generated edits, unreported graph missing edges and changed worktree after verification. **Owner:** CE + EW / F06/F09.

### H-03 — The optimizer DAG conflates qualification with default activation

**Evidence:** [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md#L10-L19); [openspec/changes/new-ace-foundation/tasks.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/tasks.md#L94-L115); [docs/adr/ADR-003.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-003.md). At the reviewed source commit F05 has a hard F04 dependency and F11 depends on F04/F05, while the product rule allows RTK and Headroom to be **rejected and disabled** independently. This is a genuine DAG defect: Headroom experimentation must not require successful RTK qualification or admission. A minimal correction has been proposed in [PR #8](https://github.com/chris-madsen/New-ACE-RAG/pull/8); it is not assumed merged into the reviewed main commit.

**Refinement:** represent an optimizer trial result explicitly as `Admitted(config,evidence) | RejectedDisabled(reason,evidence) | Unqualified`. F05 needs the F04 **disposition**, not RTK enabled; compare Headroom against whichever stack was accepted. F11 requires resolved safe dispositions and still checks requirements, not forced optimizer enablement. Update the existing tasks DAG/briefs, not create a new backlog. **Owner:** EP + ER / P/X F04/F05/F11.

### H-04 — Raw output recovery requires a concrete storage/permission interface

**Evidence:** [docs/adr/ADR-003.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-003.md); [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md); [docs/research/architecture-source-evidence.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/research/architecture-source-evidence.md). Hermes terminal output and transform hooks can modify text; upstream RTK rewrites commands before execution; Headroom compression needs a reliable original source. A redacted/truncated spill pointer is not always equivalent to original bytes, and replaying a command to expand output is unsafe for non-idempotent effects.

**Refinement:** specify at the actual native seam which output is **exact**, **redacted** or **diagnostic**, how original retrieval is authorized and retained, TTL/cleanup and size limits, when transform bypass is mandatory, and observable exit/error invariants. Test multiple transforms, absent/unauthorized spill, command error, UTF-8/line boundaries, and command executed once. If no safe original recovery exists, disable that compression class. **Owner:** EP / F04/F05.

### H-05 — Add two concrete consistency-boundary walkthroughs to functional DDD

**Evidence:** [docs/architecture/model.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/model.md). Strategic DDD, Event Storming and pure signatures are present, but `EffectiveSelection`, `Assignment`, `Trial` and `EvidenceOutcome` do not yet define the minimal aggregate/atomicity owner for every state transition and cross-context race.

**Refinement:** in the existing model, walk (1) role change during an in-flight turn and failed restart, and (2) reviewer acceptance concurrent with source change, claim expiry and a late worker result. For each, record state, command, rejected transitions, pure decision, authoritative store/CAS or fence, effects/order, invariant, recovery and independent oracle. Keep native stores as owners; do **not** introduce event sourcing, a new DB or service per context. **Owner:** EP/EW/ER / A before F07/F09.

### H-06 — Version-pin and qualify each upstream surface per environment and language

**Evidence:** [docs/research/architecture-source-evidence.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/research/architecture-source-evidence.md); [docs/product/PRD-nonfunctional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-nonfunctional.md#L55-L62). CodeGraph and Hermes source revisions were inspected, but selected runtime releases differ from historical diagnostic runs; RTK/Serena/Headroom/Better Capabilities licenses, API behavior and per-language support remain open.

**Refinement:** one reproducible compatibility matrix with component commit/release/digest/license, actual installed location, local vs task-pod behavior, relevant Python/Rust/Node versions, language/server prerequisites, semantic operations actually supported and known exclusions. Unsupported is not verified. Benchmarks must invalidate stored baselines on material runtime changes. **Owner:** F01/F02/F04–F07/F10.

### H-07 — Make optimizer/role economics and independent quality verdict mathematically unambiguous

**Evidence:** [docs/product/PRD-nonfunctional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-nonfunctional.md#L8-L24); [openspec/changes/new-ace-foundation/specs/benchmark-evidence/spec.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/specs/benchmark-evidence/spec.md). Quality-first and all-traffic accounting are excellent requirements; the aggregation/variance/confidence rules, default mode comparison and minimum independently accepted sample remain unspecified.

**Refinement:** freeze comparison units (same task/model/effort/native tool allowances and role responsibility), one-call vs cumulative accounting, retries/cached/reasoning subsets, handling zero accepts and missing receipts, per-case regression policy, repeats/CI or variance threshold, paired seed/order effects where possible, and Max Intelligence quality-improvement criterion before promotion. Original question answered with zero source reads must not pass a source-grounded rubric by default. **Owner:** ER / F03/F11.

### H-08 — Separate public worker interface commitment from internal dataclasses

**Evidence:** [docs/product/PRD-functional.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/product/PRD-functional.md); [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md#L118-L121); [docs/adr/ADR-001.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/adr/ADR-001.md). It is reasonable to defer TypeSpec because no new external wire is selected. Yet FR-14 promises a stable task/profile/workspace/lifecycle/usage boundary for an external factory.

**Refinement:** state which currently pinned **native** invocation/result/cancellation contract fulfills that boundary for MVP, including schema/version/identity and compatibility tests. Do not invent a public API merely for hypothetical factories. If an actual new versioned IPC/wire is unavoidable, return to A, record an ADR and use TypeSpec at that time. **Owner:** EP/EW / F09, P2 factory.

### H-09 — Distinguish historical reference instructions from active New ACE gates at point of use

**Evidence:** [docs/sdlc/reference/QUALITY-GATES-CATALOG.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/sdlc/reference/QUALITY-GATES-CATALOG.md#L1-L38); [docs/sdlc/reference/QUALITY-GATES-CATALOG.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/sdlc/reference/QUALITY-GATES-CATALOG.md#L64-L72); [docs/sdlc/README.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/sdlc/README.md). The SDLC router says inherited references are historical, but the catalog still labels legacy TS/npm/Bifröst workflows **ACTIVE**. An agent reading it directly could incorrectly claim New ACE checks exist.

**Refinement:** put a prominent New ACE-specific non-normative/historical banner in the affected migrated reference entry points or add short linked scope metadata; verify actual installed commands before any PASS. Reuse documentation authority rather than duplicating the catalog. **Owner:** SDLC documentation / T0.

## Medium-priority observations

1. **Documentation and memory deferred appropriately.** FR-18 explicitly retains provenance/conflict/deletion obligations for later. Avoid adding a database or graph memory now; defer provider, residency and deletion design to its own approved change. See [docs/research/legacy-spec-reconciliation.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/research/legacy-spec-reconciliation.md).
2. **Observability needs ownership, not a new stack.** The views mention runtime receipts, model rounds, bytes and timings; F03 should first reuse protected Harbor traces, with stable correlation IDs across task, turn, tool invocation, physical model attempt and verifier. Grafana/Alloy are rightly P2; no need to block F01 on them.
3. **Platform reuse is reasonable.** Nix/k3s/BuildKit/Flux/OpenBao separation is a sound direction; mark all Helm and rollback identity proofs as future F10 evidence. Do not treat inherited source files or the legacy cluster as an installed New ACE release.
4. **README and document ownership are good.** Keep root README marketing-oriented; PRD owns targets, OpenSpec owns behavior/tasks, ADRs own rationale, reviews hold non-normative findings. This file must not become an alternative acceptance ledger.

## Recommended next actions — prototype first

| Priority | Action | Existing owner | Exit criterion |
| --- | --- | --- | --- |
| **Now** | Run local Hermes with pinned original CodeGraph and ordinary native tools; observe an actual `explore` call. No Harbor/Kanban/production-hardening prerequisite. | F01 / AC-001 | One usable source-backed agent investigation, truthful activation and native fallback |
| **Now** | Apply the real F04→F05 DAG correction from [PR #8](https://github.com/chris-madsen/New-ACE-RAG/pull/8); prototype small independent RTK and Headroom experiments after the comparison base exists. | P/F03/F04/F05 | Headroom trial works whether RTK is admitted or rejected |
| **Next** | Record practical first-run token usage and response quality against Native for a few representative tasks; diagnose actual regressions instead of building all benchmark machinery first. | F03 | Honest diagnostic table, limitations disclosed |
| **Later as integrated** | Add Serena risk-triggered checks and independent Role/Mode controls. Qualify actual Hermes support when touching those features. | F06/F07 | Working integration and user-observable behavior |
| **Later as integrated** | Integrate Harbor workers, protected native Kanban and security/concurrency checks at the boundaries that actually need them; adapt upstream rather than invent a new system. | F02/F09 | Task identity/worktree, provider and managed acceptance evidence |
| **Formal readiness** | Complete phase briefs, independent planning where required, benchmark suites, timing budgets, source/usage proofs and deploy/rollback gates. | X/F10/F11/G02 | Qualified acceptance; no fake PASS or production claim |

The priority order distinguishes **first functioning prototype** from later production qualification. It does not waive authorization for an actual private-source provider send or endorse leaking credentials. It does avoid forcing complete hardening, full benchmark or Kanban proofs before the first local tool call.

## Final verdict

**Architectural direction: retain.** There is no evidence that New ACE needs to be redesigned around another agent loop, custom code index, generic context gateway, extra scheduler or event bus. The proposed modular functional domain design is defensible and covers the approved scope.

**Architectural sufficiency for implementation discovery: yes, proceed with a minimal local CodeGraph/Hermes vertical slice.** The earlier list of unverified integrations is a future engineering/acceptance checklist, **not** a reason to block initial functionality. The immediate corrective architecture work is the independent Headroom/RTK DAG, proposed in [PR #8](https://github.com/chris-madsen/New-ACE-RAG/pull/8). Address other risks when their phases are implemented and observed, without inventing extra gateways, stores or gates. Keep ADR acceptance, live provider permissions and production qualification honest and distinct; no release or verified savings is claimed by this document.

**No files modified by this review except this review artifact.**