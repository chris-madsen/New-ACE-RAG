# New ACE — AI SDLC Flow

**Status:** bootstrap execution plan, proposed for owner review.  
**Repository:** New-ACE-RAG (greenfield, separate from Hybrid-RAG).  
**Current stage:** S — Requirements. Preliminary R is available from the owner discussion on 2026-12-13; source-level qualification of selected integrations is still required at the relevant seam. This document is a flow, not an accepted PRD, ADR, implementation plan, or claim of working software.

[Engineering rules](AGENTS.md) · [SDLC skill routing](docs/sdlc/README.md) · [Proposed repository layout](docs/architecture/repository-layout.md)

## Mission and constraints

Build a lightweight, CodeGraph-based Adaptive Context Engine for coding agents. Hermes is the initial runtime. Optimize **total tokens per independently accepted task**, not the output of one search tool. Preserve implementation quality, exact source evidence and security. Reuse working upstream components instead of building another graph engine, LSP stack, tool-search system, proxy or scheduler.

- Keep existing [Hybrid-RAG](https://github.com/chris-madsen/Hybrid-RAG), CBM, production gateway, deployment and benchmarks intact. New experiments have isolated worktrees, images, identities and configuration.
- CodeGraph is the selected starting engine for New ACE, not a proven winner on every task. Use its original explore operation and integration first; do not reimplement the graph or ranking.
- Bifröst is **not a required dependency of New ACE Core**. Retain the existing authorized native Responses subscription route for live reference benchmarks; do not modify Bifröst, add a second proxy, change billing or silently bypass source/egress policy. Any alternate direct-provider route requires its own approved design and security/compatibility evidence. The legacy ADR-021 remains in force in Hybrid-RAG.
- Separate agent role from execution mode: Architect / Programmer and Max Intelligence / Turbo. Both roles can select either mode under the task policy.
- Dark factories are external control planes. Design a minimal runtime/context contract now; do not build a factory or integrate every candidate before the core works.
- No feature is accepted merely because its upstream README reports savings. Pin versions and demonstrate actual model-visible activation, quality, incremental economics and operational cost.

## Source of process

Adapt the existing Hybrid-RAG SDLC rather than inventing a second process. Read the actual canonical documents and full selected skills before each relevant stage:

- [AGENTS.md](https://github.com/chris-madsen/Hybrid-RAG/blob/main/AGENTS.md) — authority, reuse, English repository prose, quality and PR rules.
- [Operational AI SDLC](https://github.com/chris-madsen/Hybrid-RAG/blob/main/docs/operations/ai-assisted-sdlc.md)
- [Staged SDLC pipeline](https://github.com/chris-madsen/Hybrid-RAG/blob/main/docs/operations/staged-sdlc-pipeline.md)
- [Intent-first stage entry/resume](https://github.com/chris-madsen/Hybrid-RAG/blob/main/docs/operations/implementation-entry-resume.md)
- [ACE SDLC skill](https://github.com/chris-madsen/Hybrid-RAG/blob/main/.agents/skills/ace-sdlc/SKILL.md) and [full prompts](https://github.com/chris-madsen/Hybrid-RAG/blob/main/docs/research/sdlc/PROMPTS-ACE.md)
- [Pinned Matt Pocock skills and compatibility policy](https://github.com/chris-madsen/Hybrid-RAG/blob/main/docs/research/sdlc/MATT-POCOCK-SKILLS.md)
- [Benchmark/economics issue #171](https://github.com/chris-madsen/Hybrid-RAG/issues/171) and [factory research #444](https://github.com/chris-madsen/Hybrid-RAG/issues/444).

During S, record the exact upstream Git revisions and skill manifests used. Reuse licensed pinned skill texts and applicable checks/templates with notices and a New ACE compatibility overlay. Do not copy CBM-only or Bifröst-only product constraints into the new repository by accident. Do not claim that a referenced skill, check, CI workflow or scheduler is installed here until verified.

Authority: explicit owner decisions → accepted New ACE PRDs/ADRs → applicable OpenSpec contracts → local AGENTS.md → actual source/tests as implementation evidence → provisional plans. This is a material T2 greenfield change. Subsequent contained regressions use T1/Hotfix; documentation-only edits use T0. Retain the original G02 material-choice review, independent BUILD/ARCH/SEC/PLAN gates and owner merge/release control. No automatic merge.

## 1. Stage flow

```mermaid
flowchart TD
    R["R — Preliminary research reused; close only material factual gaps"] --> S["S — GrillMe + grill-with-docs: FR/NFR PRDs"]
    S --> A["A — Domain model, architecture views, ADRs"]
    S --> PA["Independent candidate A: free-form design and plan"]
    A --> O["OpenSpec behavior; TypeSpec only for selected wire contracts"]
    O --> P["P — to-tickets: canonical dependency DAG"]
    P --> X["X — executable phase briefs"]
    PA --> C["Synthesize A/B into one canonical C"]
    X --> C
    C --> G{"G02: owner decision on new material choices"}
    G -->|Accepted scope| I["I — small implementation slices"]
    I --> V["V — RED/GREEN, four gates, scoped Harbor"]
    V --> B{"Quality + token economics"}
    B -->|Regression| F["Diagnose / minimal fix"]
    F --> I
    B -->|Pass| N["Next integration / exact-head verification"]
    N --> I
    N --> L["Freeze evidence, review PR, release candidate"]
    G -->|Changes needed| A
```

Planning may overlap review on stacked branches, with provisional status and input fingerprints. Owner authorization is required for dependent new material design choices and live egress; do not repeat already resolved approvals on every phase. Start/resume at the requested stage; repair stale inputs only in their owning stage. The following deliverables are planned paths, not files claimed to exist.

| Stage | Method and deliverables | Exit / gate |
| --- | --- | --- |
| R — Research | Reuse owner discussion and existing benchmark artifacts. Prepare short fact-only `docs/research/codegraph-baseline.md` with source pins, observed successful tool calls, results/limitations, candidate gaps and links to immutable evidence. Inspect upstream code/tests/licenses only for relevant unanswered questions. | Sufficient evidence for requirements; facts vs hypotheses explicit. No repeat landscape survey. |
| S — Requirements | Run pinned `grill-me` / `grilling`, then `grill-with-docs` against actual upstream docs and the developing PRDs. Resolve the owner's functional and non-functional choices, glossary, out-of-scope and measurable ACs. Produce `docs/product/PRD-functional.md` and `PRD-nonfunctional.md` in the same directory; trace FR/NFR/AC IDs. Use `to-spec` for requirement synthesis; a single requirements authority, not parallel competing task trackers. | Reviewable PRDs; material unresolved choices explicitly marked. Use at most two rounds of three independent questions per grilling pass per existing overlay; no questions answered by source or prior owner decision. |
| A — Architecture | `ace-architecture-design`, `domain-modeling`, `codebase-design`; Event Storming, bounded contexts, immutable ADTs/pure invariants, explicit effectful resource lifecycle, Meyer DbC. Use C4 context/container and key component, sequence/DFD views with trust boundaries; FSM only where justified. `docs/architecture/README.md`, model views, `docs/adr/` (proposed/accepted status); compare reuse alternatives. Existing TypeScript/Effect convention is a reference, not a reason to introduce a second runtime when a native Hermes plugin suffices. Decide implementation language/deployment via evidence and ADR. | Reviewable domain model, ownership, failure/partial states, compatibility and source-policy design. No coding against unresolved new material architecture. |
| OpenSpec — S/A contract finalization | Following the requested PRD → architecture → specs order, materialize the approved behavior in one canonical OpenSpec change `openspec/changes/new-ace-foundation/`: proposal, design, capability specs with scenarios/ACs. Reconcile PRDs/architecture instead of duplicating requirements. Use pinned CLI status/instructions and strict validation. TypeSpec only if A selects a versioned public machine/wire interface; generate DTO/schema/SDK and validate drift. No new HTTP API just to satisfy TypeSpec. | AC → decision → interface → deterministic and applicable real-provider oracle. No fabricated commands or approvals. |
| P — Plan | `ace-to-tickets`: dependency-aware vertical slices, code vs integration vs write-conflict dependencies, ACs and RED/GREEN. Canonical `tasks.md` is the only implementation completion ledger. Aim ~700–1,200 handwritten changed lines incl. tests when appropriate; smaller complete slices preferred for native adapters and risk seams. | DAG reviewable; independent chunks ready; no parallel writes to same files. |
| X — Detailed phases | `ace-phase-plan` with `phases/<ID>.md`: exact files, upstream functions/tests, contracts, commands, expected outcomes, negative cases, rollback and dependencies. For material T2 run `ace-plan-refinement` PREPARE after R/S: fresh isolated free-form A vs skills-led B (A/P/X on identical inputs), then SYNTHESIZE canonical C after X. No second permanent plan or ledger. | Validate actual OpenSpec/phase linkage and G02 crosswalk, review independence only if attested. Obtain specific owner decisions before dependent code; do not wait on unrelated review to prepare ready slices. |
| I — Implement | `openspec-apply-change` limited to one approved phase, pinned upstream-first, `tdd`, full `implement_backend.md`. RED→GREEN where applicable; narrow tests, then bounded PR verification and separate BUILD/ARCH/SEC/PLAN. Parallel isolated workers only for dependency-ready phases; single integration owner. | Focused PR, exact head/checks, observed integration evidence or explicit NOT-RUN. |
| V — Verify | `openspec-verify-change`, independent review, cross-phase tests and actual Hermes/Harbor acceptance. Inspect trajectories, tool failures, token receipts, source fidelity and quality. Fix and rerun affected slice; full milestone verification only on stable integration head. | No open required failures; quality gate before economics claim. Owner decides merge/release separately. |

The skill/layout bootstrap supplies AGENTS.md and the inherited project-local skills. Add applicable CI/check commands with the first real requirements/tooling or implementation change; do not copy all old runtime or CI machinery. Initial documentation commit is the empty-repository bootstrap exception. Use stacked S/A/P/X PRs where review overlaps; later changes via isolated branches/PRs. Check branch protection before claiming it is enforced. Record exact base/head, parent artifacts, status, commands and next step in PR/checkpoint. No month-long pre-implementation pipeline: reuse fresh artifacts; do not rerun R/S/A/P/X for a local fix.

## 2. Scope for the requirements interview (not a frozen PRD)

| Area | Functional requirement candidates | Non-functional / acceptance questions |
| --- | --- | --- |
| Core | Native Hermes + CodeGraph explore; preserve normal file/terminal/search/edit/test tools; pluggable context provider; explicit failure/partial/expansion | Stable schemas, low tool overhead, exact current source, incremental updates, cold/warm performance, isolation, compatibility |
| Modes / roles | Architect defaults to Max Intelligence; Programmer defaults to Turbo; role and mode independent; explicit escalation and bounded budget; compact plan handoff | No unnecessary instructions or duplicate retrieval, comparable quality, all usage attributed to task/role |
| Semantic verification | Serena / real LSP via maintained integration; verify risky calls/references/rename/API changes; consume real graph uncertainty where available | Unknown coverage is not complete; deterministic risk triggers rather than model confidence alone; measure accuracy and overhead; prewarm supported language dependencies |
| Optimization | RTK command rewriting with full output recoverable; Headroom targeted compression; separate Ponytail, Caveman, SWE-Pruner, TokenEconomizer and FastContext experiments | Preserve errors, exit codes, test evidence, code/line fidelity, cache behavior; no unmeasured stack of compression layers |
| Runtime diagnostics | Optional Grafana MCP, Alloy/OTel, DebugMCP/DAP; reuse existing telemetry where possible | Read-only telemetry by default, explicit debugging privileges, scoped queries, bounded output; no required extra infrastructure for Turbo |
| Knowledge / factory | Verified plans/ADRs/docs and revision-scoped shared context; minimal external runtime adapter; lifecycle/usage receipts | Worktree isolation, no stale/foreign context, cancellation, concurrency, replay/idempotency; no duplicate scheduler or index by default |
| Transport | Native approved model route; gateway-independent core; optional Bifröst adapter | Preserve auth, data-class/destination policy, final-send checks, privacy, no hidden fallback; direct route separately qualified |

Owner choices to settle in S: target savings floor and acceptable Max Intelligence overhead; quality oracle and regression thresholds; MVP languages/platforms; approved runtime/model and benchmark resource budgets; priority of documents/memory versus code retrieval. Propose defaults with evidence, not a new long interview. The legacy 5x goal is a hypothesis, not a guaranteed MVP gate unless explicitly selected.

## 3. Integration roadmap (candidate slices, to be finalized by P/X)

The order is a proposed fast path, not an accepted implementation DAG. Parallelize offline dependency/license inspection and benchmark preparation without competing writers.

| Slice | Deliverable / incremental comparison |
| --- | --- |
| F01 | Minimal native Hermes + pinned CodeGraph using its actual maintained integration, profile and truthful activation receipts. Baseline Native vs bare CodeGraph vs existing ACE. Reuse Harbor, existing seven original CodeGraph questions, existing test fixtures and runner where compatible. No new scheduler or gateway. |
| F02 | RTK native hook: compare CodeGraph vs CodeGraph+RTK, prove actual rewrites, preserve errors/exit status. |
| F03 | Headroom at a supported Hermes tool-result seam; compare previous accepted stack + Headroom, protect source/diagnostics and authorized exact expansion. Avoid redundant compression of RTK or CodeGraph output. |
| F04 | Role/mode profiles and compact artifact handoff. Turbo starts with proven optimizers; Max Intelligence prioritizes correctness and expanded verification. Verify profile selection and actual tool visibility, use native lazy tools only when measured useful. |
| F05 | Serena/LSP targeted verification and coverage-risk policy. Test unresolved dispatch, generics, overloads, interface implementations, rename/references and stale indexes against known source/compiler/LSP oracles. Missing edges may have no warning; require higher-risk verification even without graph warning. No universal completeness claim or forced double lookup. |
| F06 | One-at-a-time trials: Ponytail, Caveman, SWE-Pruner, TokenEconomizer, then FastContext as optional fallback (including all auxiliary model cost). Inspect upstream supported APIs and pin licenses before use; reject if quality/economics regress. Do not modify CodeGraph internals unless a measured gap requires an ADR. |
| F07 | Optional runtime diagnostics with Grafana Alloy/OTel, existing Grafana backends, read-only Grafana MCP and DebugMCP; qualify on a genuine runtime bug, not all code searches. |
| F08 | Small external factory PoC (Paperclip is the first candidate to investigate, not selected yet; see #444). Verify standalone and external worker invocation, two roles, handoff, isolated worktrees, usage, cancel/resume; shared immutable revision indexes only when supported and safe. Expand to other factories, documentation/temporal memory only on evidence and approved scope. |

F01 is the first usable vertical slice. F02/F03 each independently earn inclusion. F04/F05 deliver the two meaningful profiles; F06–F08 are incremental capabilities, not blockers to testing the first slice. No speculative custom cache, ranking, orchestration, event bus or microservice per domain.

## 4. Benchmark and fix loop

Use the existing Harbor evaluation path, not a new benchmark framework. Preserve the existing authorized provider path during comparisons. Freeze source commit/tree, question, model (reference: GPT-6 Luna medium), Hermes version/config, tool schemas/native access, policy, environment, cache policy, timeout, dependency/image digests and quality rubric. Count actual calls including nested generic tool invocations. CodeGraph CLI must not contaminate the Native arm. Do not disable native Read/Grep/terminal in the baseline.

**Three levels of evidence:**

1. Fast inner loop: deterministic contract/activation tests and one representative short paired task (e.g. Gin/Excalidraw as appropriate or existing D fixture). Profile rounds, repeated reads and tool-result bytes to diagnose. Do not run full multi-hour matrices for every small edit.
2. Milestone: original CodeGraph seven repositories (Gin, Excalidraw, Tokio, OkHttp, Alamofire, Django, VS Code), plus existing D1–D5 regression suite when relevant. Retain original questions unchanged. Separate source-grounded variants and real implementation/bugfix tasks; require independent source-backed correctness and test acceptance. A Native answer from memory without repository inspection is reported, not silently equated with a verified investigation.
3. Qualification: repeated matched runs (proposed four per arm as in CodeGraph authors' study, subject to S budget); report medians, spread, failures, retries, acceptance rate, total cost/tokens per accepted task and latency/throughput. Compare Native, original CodeGraph, old ACE, and candidate; for a new optimizer compare the same preceding accepted stack with/without that component. For multi-role work compare whole workflows including planning, handoffs, subagents, retries and failed tasks, not just Programmer's tokens.

Measure total input including cached reads and cache creation + output (reasoning where included by the provider, avoid double counting); separate uncached, cached, auxiliary, physical retries, cost, wall time, indexing/warmup time, peak RAM/CPU and tool activation. Unknown usage is UNKNOWN, not zero. Preserve raw evidence privately, publish only approved redacted aggregate data. Missing activation, timed-out attempts or insufficient quality must not become successful savings claims. Record retry conditions separately; no cherry-picking only best runs.

**Loop after architecture and executable phase approval:**

```text
Implement smallest complete change
  -> relevant deterministic RED/GREEN and actual tool preflight
  -> short matched benchmark and independent quality check
  -> diagnose regressions from real traces
  -> fix and rerun affected tests
  -> when stable: bounded milestone matrix / exact-head four gates
  -> reviewable PR + evidence; owner merge decision
  -> next dependency-ready slice
```

Stop a failed optimization from entering default profiles. If gain is not measurable, disable or revert it; investigate only when trace evidence suggests a tractable fix. If a fix changes an accepted contract or material risk, return to its owning S/A/P/X artifact; otherwise use focused T1/Hotfix P/I/V without restarting the whole SDLC. Parallel capacity must be measured from actual resource and provider pressure; no global auth/gateway changes to make a benchmark pass.

## 5. Initial architecture seams to validate in A

- **Agent Runtime Adapter:** task/agent/run identity, role, mode, budget, cancellation/result/usage, authorized workspace revision. Hermes owns its native loop, not ACE.
- **Context Provider:** CodeGraph default; optional LSP checks, exact source and bounded expansion, explicit unavailable/stale/partial/policy-denied outcomes. Provider-native indexing and lifecycle first.
- **Optimization policy:** ordered, non-overlapping native hooks/skills; original results recoverable, no hidden model invocation or persistent extra schemas unless justified.
- **Knowledge handoff:** source SHA/worktree, decisions, references, constraints, acceptance checks; revalidate on changed source. No full-history copying or cross-worktree leakage.
- **Security and accounting:** independent model route, fail-closed authorization, least privilege, exact physical usage evidence; no mandatory Bifröst dependency in core and no production bypass.
- **Factory boundary:** external orchestrator owns tasks, scheduling, retries, approvals and workflow state; ACE provides context/profile capabilities and lifecycle evidence. Harbor only evaluates. Reuse factory's native runtime adapters where available.

These are design inputs, not final API shapes, deployment topology or accepted ADRs.

## 6. Next action and definition of done

**Next requested stage: S.** Start with GrillMe and grill-with-docs on the known inputs, write FR/NFR PRDs in English and open the reviewable requirements PR. Architecture may progress provisionally after coherent requirements; resolve G02 for new material decisions and move directly to implementable OpenSpec slices after approval. No implementation in this bootstrap documentation change.

MVP candidate done when Hermes + CodeGraph, proven incremental optimizers and role/mode profiles run on approved local/reference workloads, with independently accepted quality and measured token economics, reproducible pinned artifacts, documented setup/rollback and no required policy or isolation failure. Optional semantic/runtime/factory capabilities have their own acceptance gates. Final thresholds are set in PRDs; do not assert production readiness, full factory savings or a fixed calendar estimate before evidence.

### Preliminary research references

Owner discussion 2026-12-13 (provided transcript, not republished); prior real CodeGraph/Hermes comparisons are diagnostic single runs, with incomplete quality verification, differing model/runtime from upstream, and timeout retries. They justify a CodeGraph-first experiment, not final superiority. [CodeGraph](https://github.com/colbymchenry/codegraph), [Serena](https://github.com/oraios/serena), [RTK](https://github.com/rtk-ai/rtk), [Headroom](https://github.com/headroomlabs-ai/headroom), [SWE-Pruner](https://github.com/Ayanami1314/swe-pruner), [TokenEconomizer](https://github.com/microsoft/TokenEconomizer), [Ponytail](https://github.com/DietrichGebert/ponytail), [Caveman](https://github.com/JuliusBrussee/caveman), [FastContext](https://github.com/evalstate/fastcontext), [Grafana Alloy](https://github.com/grafana/alloy), [Grafana MCP](https://github.com/grafana/mcp-grafana), [DebugMCP](https://github.com/microsoft/DebugMCP). Candidate compatibility and licensing remain to be verified against exact pins; published claims are not acceptance evidence.
