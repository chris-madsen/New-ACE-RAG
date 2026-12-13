# Foundation research and candidate sequencing

Historical design inputs from the initial owner discussion, not an accepted architecture or task ledger. [PRDs](../product/PRD-functional.md) and [OpenSpec](../../openspec/README.md) govern scope.

## Integration roadmap (candidate slices, to be finalized by P/X)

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

## Initial architecture seams to validate in A

- **Agent Runtime Adapter:** task/agent/run identity, role, mode, budget, cancellation/result/usage, authorized workspace revision. Hermes owns its native loop, not ACE.
- **Context Provider:** CodeGraph default; optional LSP checks, exact source and bounded expansion, explicit unavailable/stale/partial/policy-denied outcomes. Provider-native indexing and lifecycle first.
- **Optimization policy:** ordered, non-overlapping native hooks/skills; original results recoverable, no hidden model invocation or persistent extra schemas unless justified.
- **Knowledge handoff:** source SHA/worktree, decisions, references, constraints, acceptance checks; revalidate on changed source. No full-history copying or cross-worktree leakage.
- **Security and accounting:** independent model route, fail-closed authorization, least privilege, exact physical usage evidence; no mandatory Bifröst dependency in core and no production bypass.
- **Factory boundary:** external orchestrator owns tasks, scheduling, retries, approvals and workflow state; ACE provides context/profile capabilities and lifecycle evidence. Harbor only evaluates. Reuse factory's native runtime adapters where available.

These are design inputs, not final API shapes, deployment topology or accepted ADRs.

## Preliminary research references

Owner discussion 2026-12-13 (provided transcript, not republished); prior real CodeGraph/Hermes comparisons are diagnostic single runs, with incomplete quality verification, differing model/runtime from upstream, and timeout retries. They justify a CodeGraph-first experiment, not final superiority. [CodeGraph](https://github.com/colbymchenry/codegraph), [Serena](https://github.com/oraios/serena), [RTK](https://github.com/rtk-ai/rtk), [Headroom](https://github.com/headroomlabs-ai/headroom), [SWE-Pruner](https://github.com/Ayanami1314/swe-pruner), [TokenEconomizer](https://github.com/microsoft/TokenEconomizer), [Ponytail](https://github.com/DietrichGebert/ponytail), [Caveman](https://github.com/JuliusBrussee/caveman), [FastContext](https://github.com/microsoft/fastcontext), [Grafana Alloy](https://github.com/grafana/alloy), [Grafana MCP](https://github.com/grafana/mcp-grafana), [DebugMCP](https://github.com/microsoft/DebugMCP). Candidate compatibility and licensing remain to be verified against exact pins; published claims are not acceptance evidence.
