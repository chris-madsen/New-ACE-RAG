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

**Review calibration (owner clarification, 2026-12-13):** do not mistake missing runtime proofs for defects in an as-yet-unimplemented architecture. Start with Hermes + original CodeGraph operating locally and observe real tool calls and useful token/quality signals. The more demanding Harbor isolation, native Kanban protection, role-switching UI, full benchmark and deployment qualification belong to the phases that need them, not to an artificial pre-prototype checklist. The one immediate structural fix is to remove F04 as a hard predecessor of F05; see [merged PR #7](https://github.com/chris-madsen/New-ACE-RAG/pull/7).

| Dimension | Assessment | Why |
| --- | --- | --- |
| Product scope / FR-NFR trace | **Good, provisional** | Distinct FR/NFR and 36 ACs; targets and deferred scope explicit. |
| DDD and decomposition | **Good start, needs precision** | Reasonable bounded contexts, but some consistency boundaries and state proofs are conceptual. |
| Native/upstream reuse | **Good intent, unqualified seams** | Reuse avoids reinvention; source-level compatibility is not runtime proof. |
| Security and concurrency | **Sound direction; test when integrated** | Defer advanced threat qualification until Harbor/managed execution; retain basic isolation and no secret/egress bypass. |
| Benchmark design | **Strong principles; measurements pending** | Prototype with diagnostic trials first; exact suites and time targets matter at the benchmark acceptance stage. |
| Implementation readiness | **Proceed with F01 prototype; staged gates later** | There is no New ACE runtime yet. Missing formal evidence is expected; do not report it as an architecture failure. |

## Later-stage integration questions — not blockers to the first local prototype

At architecture stage, **absence of working integration tests is expected, not an architecture defect**. The first milestone is native Hermes + original CodeGraph operating on a real local checkout, with actual tool use and useful evidence. Do not make production security hardening, Kubernetes, native Kanban, UI switching, full-suite benchmarking or independent planning attestations prerequisites for that first vertical slice.

| Topic | What is required now | Later phase / actual question |
| --- | --- | --- |
| **R-01 — CodeGraph workspace** | F01: exercise native CodeGraph tools against the intended local source checkout. | F02/Harbor: ensure CodeGraph, LSP and terminal share one task worktree; verify isolation and reconnect behavior when the separate worker actually exists. [Runtime view](../architecture/views/runtime.md). |
| **R-02 — Kanban** | No Kanban dependency for first functionality. Keep OpenSpec as the canonical acceptance source. | F09: guard worker completion and release of successor tasks at the native mutation seam. [ADR-005](../adr/ADR-005.md). |
| **R-03 — Role/mode/UI** | Not required to demonstrate first CodeGraph functionality. | F07: test all supported combinations and observe actual tool permissions, switching and task state; do not claim unsupported Desktop behavior. [ADR-004](../adr/ADR-004.md). |
| **R-04 — Benchmarks** | Start with short honest diagnostics: source quality, native baseline, actual tokens and obvious regressions. | F03/F11: freeze and grade Minimal/Full, investigate the existing 180-second feasibility concern, account for retries. [NFRs](../product/PRD-nonfunctional.md). |
| **R-05 — Provider/OAuth** | Use only the already authorized model route when live calls are permitted; do not pass secrets into untrusted workspaces. No new security infrastructure upfront. | At F02/integration, validate exact routing, retries and concurrency when those flows are wired. [ADR-006](../adr/ADR-006.md). |
| **R-06 — Planning/acceptance artifacts** | Missing X briefs and independent A/B/C evidence are not reasons to halt a local proof of functionality. | At the appropriate SDLC stage, produce executable phase briefs and truthful independent-plan/G02 evidence, without assuming these already exist. [SDLC](../sdlc/README.md). |

These are **future work at existing phase owners**, not a new backlog or additional gates. Only a **demonstrated** integration incompatibility justifies reopening the affected architectural decision.

## Design refinements for relevant implementation slices

### H-01 — Define a falsifiable evidence-completeness and freshness contract

**Evidence:** [docs/architecture/model.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/model.md#L38-L62); [openspec/changes/new-ace-foundation/specs/code-context/spec.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/openspec/changes/new-ace-foundation/specs/code-context/spec.md). `Verified(items, coverage)`, `VerifiedEmpty(coverage)`, `SourceObservation` and `assess_coverage(required_sources, observations)` are a useful ADT start, but the **origin of the required source set**, completeness scope (file/symbol/query vs whole graph), index generation fencing, and proof that CG and LSP observed the same dirty-tree snapshot are underspecified. Static absence of an edge can never establish universal semantic absence.

**Refinement:** define scope as required-source identities and evidence classes; bind every observation to immutable content/manifest identity and provider generation; `VerifiedEmpty` only when every required provider/source returned valid current empty for the **declared query scope**; otherwise `Partial/Unresolved`. Specify TOCTOU revalidation on materialization and before high-risk acceptance, including untracked/same-metadata changes and stale asynchronous completion. Test empty, partial, missing-edge, concurrent edit and cancel/restart cases. **Owner:** CE / F01/F06.

### H-02 — Risk checks on proposed agent edits do not cover every shell write path

**Evidence:** [docs/architecture/views/runtime.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/runtime.md#L73-L97); [docs/architecture/views/quality-governance.md](https://github.com/chris-madsen/New-ACE-RAG/blob/d857b25c549406cf1f007bd71715dd45339855d4/docs/architecture/views/quality-governance.md#L60-L66). The design already recognizes that an edit-intent hook cannot classify arbitrary shell writes. The missing closure is the exact **post-change protected reconciliation rule**.

**Refinement:** before managed high-risk acceptance, inspect actual diff and touched public interfaces at the authoritative worktree/head, compare against classified scope, and run independent compiler/LSP/test evidence or explicitly block acceptance when unsupported. Do not turn low-risk exploration into mandatory graph+LSP duplication. Test `sed`/script-generated edits, unreported graph missing edges and changed worktree after verification. **Owner:** CE + EW / F06/F09.

### H-03 — Headroom/RTK hard dependency: FIXED in main

**Original defect:** At reviewed baseline `d857b25c549406cf1f007bd71715dd45339855d4`, `F05` (Headroom) incorrectly depended on `F04` (RTK), despite either optimizer being optional and independently rejectable.

**Resolution:** [PR #7](https://github.com/chris-madsen/New-ACE-RAG/pull/7) was merged. The [current canonical tasks DAG](../../openspec/changes/new-ace-foundation/tasks.md) has `F03 → F05` and **no `F04 → F05` edge**. A rejected/disabled RTK does not stop Headroom testing; after F03, both may be tried independently, and an admitted RTK is only included in a later Headroom ablation when appropriate. F11 records admitted/rejected/disabled outcomes rather than requiring both optimizers enabled. **Status:** RESOLVED in the plan; implementation and measured admission are future work.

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
| **Done in architecture plan** | Independent RTK/Headroom dependency fixed in [merged PR #7](https://github.com/chris-madsen/New-ACE-RAG/pull/7); experiment with each once the F03 baseline exists. | P/F03/F04/F05 | F05 no longer waits for F04; each trial can be admitted or rejected independently |
| **Next** | Record practical first-run token usage and response quality against Native for a few representative tasks; diagnose actual regressions instead of building all benchmark machinery first. | F03 | Honest diagnostic table, limitations disclosed |
| **Later as integrated** | Add Serena risk-triggered checks and independent Role/Mode controls. Qualify actual Hermes support when touching those features. | F06/F07 | Working integration and user-observable behavior |
| **Later as integrated** | Integrate Harbor workers, protected native Kanban and security/concurrency checks at the boundaries that actually need them; adapt upstream rather than invent a new system. | F02/F09 | Task identity/worktree, provider and managed acceptance evidence |
| **Formal readiness** | Complete phase briefs, independent planning where required, benchmark suites, timing budgets, source/usage proofs and deploy/rollback gates. | X/F10/F11/G02 | Qualified acceptance; no fake PASS or production claim |

The priority order distinguishes **first functioning prototype** from later production qualification. It does not waive authorization for an actual private-source provider send or endorse leaking credentials. It does avoid forcing complete hardening, full benchmark or Kanban proofs before the first local tool call.

## Final verdict

**Architectural direction: retain.** There is no evidence that New ACE needs to be redesigned around another agent loop, custom code index, generic context gateway, extra scheduler or event bus. The proposed modular functional domain design is defensible and covers the approved scope.

**Architectural sufficiency for implementation discovery: yes, proceed with a minimal local CodeGraph/Hermes vertical slice.** The earlier list of unverified integrations is a future engineering/acceptance checklist, **not** a reason to block initial functionality. The identified Headroom/RTK DAG defect has already been corrected in [merged PR #7](https://github.com/chris-madsen/New-ACE-RAG/pull/7). Address other risks when their phases are implemented and observed, without inventing extra gateways, stores or gates. Keep ADR acceptance, live provider permissions and production qualification honest and distinct; no release or verified savings is claimed by this document.

**Change provenance:** The original PR #7 contained this review and the independent F04/F05 DAG correction as separate commits; this follow-up updates only the review text.