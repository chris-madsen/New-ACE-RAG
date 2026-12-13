# New ACE — Functional PRD

**Stage S / Requirements · 2026-12-13 · Owner decisions Q1–Q9 and infrastructure/UI clarification**

Status: owner requirements agreed in the conversation; this document is the synthesized wording for review. Architecture, actual compatibility, and implementation evidence remain unapproved/unverified. Source: [AI SDLC Flow](../sdlc/flow.md), [SDLC routing](../sdlc/README.md), [repository layout](../architecture/repository-layout.md). Companion: [Non-functional PRD](PRD-nonfunctional.md). Terms: [Glossary](GLOSSARY.md).

## Problem and outcome

Native coding agents spend significant context on finding relevant code, repetitive tool results, schemas, and repeated investigation. Existing Hybrid-RAG/CBM experiments show uneven economics. Build a separate CodeGraph-first ACE that reduces end-to-end tokens without sacrificing task correctness, supports deeper analysis when necessary, and enables a future dark factory without locking the core to a scheduler or gateway.

Users: developer/operator working interactively, Architect designing a change, Programmer executing/fixing it, independent reviewer, external task orchestrator, benchmark operator. Hermes is the initial runtime. Old ACE is unchanged.

## Agreed scope and priorities

P0 = foundation/MVP; P1 = subsequent optimization experiments; P2 = post-MVP extensions. Priority does not imply enabling an unproven tool by default.

| ID | Priority | Capability and user-facing acceptance |
| --- | --- | --- |
| FR-01 | P0 | As a developer I can use original pinned CodeGraph discovery in the native Hermes loop; evidence shows actual model-selected explore calls and fresh source references. Native file, search, terminal, edit and test capabilities remain available. No fake tool result or replacement graph. |
| FR-02 | P0 | As a developer I can retrieve concise context with authorized exact-source expansion; stale, unsupported, partial, denied, failed and successful-empty outcomes are distinguishable. |
| FR-03 | P0 | As a programmer I can use RTK for supported commands and recover original relevant output, errors and exit status; it is enabled in a default profile only after passing incremental benchmarks. |
| FR-04 | P0 | As a programmer I can use Headroom on applicable context/result seams, preserving source and diagnostic fidelity and avoiding redundant compression; admission to defaults requires independent quality and incremental economics. |
| FR-05 | P0 | As an agent I can request Serena/LSP exact semantic verification; risk-triggered checks cover unresolved calls, interfaces, overloads, generics, public API/reference changes and stale graph data. A graph may omit edges without warning; high-risk operations cannot rely solely on model confidence or graph warnings. Runtime-dependent behavior remains uncertain unless verified. |
| FR-06 | P0 | As a user I can select Architect or Programmer independently of Turbo or Max Intelligence. Architect defaults to Max Intelligence; Programmer defaults to Turbo. Both cross-combinations work. Effective role, mode and current stage are visible. |
| FR-07 | P0 | As an interactive user I have independent Role (Architect/Programmer), Mode (Turbo/Max Intelligence) and SDLC (Auto/explicit route) selectors in one Hermes application/session surface, with effective selection visible and active task preserved. CLI shortcuts include /architect, /programmer, /turbo and /max-intelligence plus SDLC route/stage commands. Prefer native profiles/personality/capability presets and commands, including investigation of Better Capabilities and its editions. Verify actual effective tool policy, not only a prompt label. If safe live mutation is unavailable, preserve task/checkpoint across a controlled session transition in the same application. No mid-turn race or silent reset. Exact implementation seam is an architecture decision. |
| FR-08 | P0 | As an agent I can deepen analysis within task policy based on risk, failed tests, source coverage and remaining budget. Escalation is observable; no hidden spend or permission increase. Turbo does not mandate LSP after every explore. Max Intelligence may use additional checks and optional diagnostics when approved. |
| FR-09 | P0 | As an Architect I can produce a compact versioned handoff containing decision, task/revision, files/symbols, constraints, acceptance checks and unresolved evidence. As a Programmer I can reuse it without replaying the entire Architect conversation, revalidating changed source. |
| FR-10 | P0 | As a user I can choose Auto, Full SDLC, Feature, Hotfix, Direct or a specific existing stage. Route by intent and risk, load only relevant skills; preserve existing artifacts, do not restart R/S/A/P/X on resume. A high-risk hotfix must not bypass material G02 or egress gates. |
| FR-11 | P0 | As a user I can execute role pipelines using native Hermes profiles and optional Kanban, with dependency-ready isolated workers, handoff, review, return-for-fix and evidence-based completion. Use a single operational orchestrator per workflow. OpenSpec tasks.md remains the canonical acceptance ledger. No mandatory Kanban for interactive solo execution. |
| FR-12 | P0 | As a benchmark operator I can run exactly two persistent suites, Minimal and Full, with matched Native and candidate arms and incremental comparison against prior accepted stack; retain exact versions, receipts, quality verdicts and failures. See NFR-01–05. |
| FR-13 | P0 | As an operator I can develop using a pinned Nix/Flakes environment and deploy/run New ACE and benchmark workers on the Kubernetes/k3s reference platform inherited from Hybrid-RAG. The ACE library/runtime must not require cluster APIs for standalone agent execution and deterministic tests. Core model transport is independent; Bifröst, Grafana and external databases remain optional core dependencies. Current authorized native subscription route remains available for matched trials, with no silent egress or credential bypass. |
| FR-14 | P0 | As a future orchestrator I can invoke an isolated ACE-capable Hermes worker through a stable task/profile/workspace/lifecycle/usage boundary, without knowing CodeGraph internals. External factory implementation/PoC is P2; use native interfaces first. |
| FR-15 | P1 | As a programmer I can experiment with Ponytail, Caveman, SWE-Pruner, TokenEconomizer and FastContext separately; defaults include only measured beneficial configurations. Include all auxiliary model cost and prevent duplicate retrieval/compression. |
| FR-16 | P2 | As a debugger I can access optional Alloy/OpenTelemetry, Grafana MCP and DebugMCP with bounded authorized diagnostics, read-only telemetry by default and explicit debugger privileges. |
| FR-17 | P2 | As an operator I can integrate a selected external dark factory using the worker boundary. Compare candidates from Hybrid-RAG issue #444; no factory selected yet. |
| FR-18 | P2 | As an agent I can retrieve authorized project documents and temporal project memory from independent providers after MVP, with provenance, revision/validity and original evidence. Vertex RAG and Graphiti/FalkorDB are candidates inherited from old ACE; actual provider choice and data policies require separate decisions. No mandatory cloud, database or memory service in MVP. |

## Workflows

### Interactive and role pipeline

Role selects responsibility; mode selects depth/economics; SDLC route selects process. These are independent. User can switch explicitly. Defaults apply at task start, not as a hidden override of explicit selection. An effective configuration receipt identifies requested and applied role/mode/route, enabled capabilities and escalation. Preserve worktree, canonical task and approved constraints at handoff. No concurrency against the same writable worktree/profile state without proven isolation. For real parallel workers use separate Hermes profile/session state and isolated worktrees; share only validated revision-bound artifacts.

Example: Architect/Max Intelligence prepares plan and ACs; Programmer/Turbo executes a ready phase; independent review or benchmark finds a regression; Programmer fixes the affected phase and verifies again. If deeper debugging is required, Programmer uses Max Intelligence under policy without becoming Architect. The operator can perform the same stages manually in one application.

### SDLC selection

| Route | Stages | Example |
| --- | --- | --- |
| Full / T2 | R → S (PRDs + OpenSpec behavior) → A (design/ADRs) → P → X → I → V | New capability or material architecture/security decision |
| Feature / T1 | R → P (focused S/A as needed) → I → V | Contained change under accepted contracts |
| Hotfix | Focused P → I → V, escalate to T2 if warranted | Reproduced local regression |
| Direct / T0 | Inspect → edit → verify | Docs or trivial non-material change |
| Explicit stage/resume | Selected stage and verified prerequisites | Implement existing phase, resume architecture |

The owner-approved foundation order is PRDs, OpenSpec proposal and behavior specs, architecture/model/ADRs and design.md, TypeSpec only when a selected versioned wire contract warrants it, dependency DAG/phase briefs, implementation/verification. Use transferred SDLC skills on demand. A new task has one canonical plan. Independent reviewers must actually be independent. No automated approval, duplicate task ledger or production claim from structural checks.

### Benchmark workflow

Minimal: three original CodeGraph prompts (Gin, Excalidraw, OkHttp) plus one fixed short real code-change fixture selected from existing D1–D5 or SWE-bench in A/P. Full: all seven original CodeGraph prompts, D1–D5, fixed SWE-bench Verified sample, semantic correctness, multi-role workflow and infrastructure/isolation checks. Both retain unchanged native baselines and exact source evidence. When optimizing a specific bottleneck, select the affected Minimal case; run complete Minimal before accepting a new stable configuration. Full is nightly/occasional and milestone/release qualification; do not make a long matrix a prerequisite of every edit.

## Out of scope for MVP

Rewriting the existing ACE, mandatory Bifröst or a Kubernetes dependency inside ACE Core, a new parser/index/LLM proxy/scheduler, implementing all factory candidates, full documentation RAG/temporal memory, custom language servers, native Windows/macOS qualification, production certification, and compulsory installation of every optimizer. Post-MVP features are explicit future work, not abandoned.

## Legacy acceptance refinements

The [legacy specification reconciliation](../research/legacy-spec-reconciliation.md) refines FR-01/02/05, FR-09–14 and related acceptance criteria: canonical read-only source access, verified coverage and cancellation, protected native role pipelines, trusted worker identity, and immutable deployment evidence. These are reviewable refinements of approved scope; no new mandatory graph, gateway, scheduler or post-MVP service. Deferred document and memory requirements remain recorded for later changes.

## Requirements-to-verification handoff

The PRD owns user outcomes; architecture determines interfaces, ownership, platform and safe switching mechanism. Each FR and linked NFR maps to OpenSpec scenarios during S; A/P/X specifies independent acceptance oracles. No invented provider features or installed scripts. Pending exact fixture IDs, quality rubrics, performance measurement boundaries and provider version pins are qualification/design inputs, not additional owner interviews unless materially conflicting. See NFR document for metrics. No implementation authorized by this requirements document alone.
