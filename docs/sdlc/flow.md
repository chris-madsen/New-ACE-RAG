# AI-assisted SDLC flow

See [stage-specific skill routing](README.md) and [repository authority](../../AGENTS.md).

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
    S --> O["S — OpenSpec proposal and behavior specs"]
    O --> PA["Independent candidate A: free-form design and plan"]
    O --> A["A — Domain model, architecture views, ADRs, design.md; optional TypeSpec"]
    A --> P["P — to-tickets: canonical dependency DAG"]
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

Planning may overlap review on stacked branches, with provisional status and input fingerprints. Owner authorization is required for dependent new material design choices and live egress; do not repeat already resolved approvals on every phase. Start/resume at the requested stage; repair stale inputs only in their owning stage. This is the artifact-production sequence, not a mandatory restart on each task. Current behavior and thresholds are owned by the PRDs and OpenSpec.

| Stage | Method and deliverables | Exit / gate |
| --- | --- | --- |
| R — Research | Reuse owner discussion and existing benchmark artifacts. Prepare short fact-only `docs/research/codegraph-baseline.md` with source pins, observed successful tool calls, results/limitations, candidate gaps and links to immutable evidence. Inspect upstream code/tests/licenses only for relevant unanswered questions. | Sufficient evidence for requirements; facts vs hypotheses explicit. No repeat landscape survey. |
| S — Requirements | Run pinned `grill-me` / `grilling`, then `grill-with-docs` against actual upstream docs and the developing PRDs. Resolve the owner's functional and non-functional choices, glossary, out-of-scope and measurable ACs. Produce `docs/product/PRD-functional.md` and `PRD-nonfunctional.md` in the same directory; trace FR/NFR/AC IDs. Use `to-spec` for requirement synthesis; a single requirements authority, not parallel competing task trackers. | Reviewable PRDs; material unresolved choices explicitly marked. Use at most two rounds of three independent questions per grilling pass per existing overlay; no questions answered by source or prior owner decision. |
| S — OpenSpec behavior | Pinned CLI; create proposal.md and specs/**/spec.md in `openspec/changes/new-ace-foundation/` from PRDs before A. Stable ACs, positive/negative scenarios. | Behavior validated; design.md and tasks.md intentionally pending. |
| A — Architecture | `ace-architecture-design`, `domain-modeling`, `codebase-design`; Event Storming, bounded contexts, immutable ADTs/pure invariants, explicit effectful resource lifecycle, Meyer DbC. Use C4 context/container and key component, sequence/DFD views with trust boundaries; FSM only where justified. OpenSpec `design.md`, `docs/architecture/README.md`, model views, `docs/adr/` (proposed/accepted status); compare reuse alternatives. Existing TypeScript/Effect convention is a reference, not a reason to introduce a second runtime when a native Hermes plugin suffices. Decide implementation language/deployment via evidence and ADR. TypeSpec only for selected versioned public wire contracts. | Reviewable domain model, ownership, failure/partial states, compatibility and source-policy design. No coding against unresolved new material architecture. |
| P — Plan | `ace-to-tickets`: dependency-aware vertical slices, code vs integration vs write-conflict dependencies, ACs and RED/GREEN. Canonical `tasks.md` is the only implementation completion ledger. Aim ~700–1,200 handwritten changed lines incl. tests when appropriate; smaller complete slices preferred for native adapters and risk seams. | DAG reviewable; independent chunks ready; no parallel writes to same files. |
| X — Detailed phases | `ace-phase-plan` with `phases/<ID>.md`: exact files, upstream functions/tests, contracts, commands, expected outcomes, negative cases, rollback and dependencies. For material T2 run `ace-plan-refinement` PREPARE after R/S: fresh isolated free-form A vs skills-led B (A/P/X on identical inputs), then SYNTHESIZE canonical C after X. No second permanent plan or ledger. | Validate actual OpenSpec/phase linkage and G02 crosswalk, review independence only if attested. Obtain specific owner decisions before dependent code; do not wait on unrelated review to prepare ready slices. |
| I — Implement | `openspec-apply-change` limited to one approved phase, pinned upstream-first, `tdd`, full `implement_backend.md`. RED→GREEN where applicable; narrow tests, then bounded PR verification and separate BUILD/ARCH/SEC/PLAN. Parallel isolated workers only for dependency-ready phases; single integration owner. | Focused PR, exact head/checks, observed integration evidence or explicit NOT-RUN. |
| V — Verify | `openspec-verify-change`, independent review, cross-phase tests and actual Hermes/Harbor acceptance. Inspect trajectories, tool failures, token receipts, source fidelity and quality. Fix and rerun affected slice; full milestone verification only on stable integration head. | No open required failures; quality gate before economics claim. Owner decides merge/release separately. |

The skill/layout bootstrap supplies AGENTS.md and the inherited project-local skills. Add applicable CI/check commands with the first real requirements/tooling or implementation change; do not copy all old runtime or CI machinery. Initial documentation commit is the empty-repository bootstrap exception. Use stacked S/A/P/X PRs where review overlaps; later changes via isolated branches/PRs. Check branch protection before claiming it is enforced. Record exact base/head, parent artifacts, status, commands and next step in PR/checkpoint. No month-long pre-implementation pipeline: reuse fresh artifacts; do not rerun R/S/A/P/X for a local fix.

## Implementation feedback

Use the [benchmark workflow](../operations/benchmark-workflow.md). Reuse accepted inputs and only re-enter the stage owning a changed decision. Current work is tracked in the canonical OpenSpec change, not in this process document.
