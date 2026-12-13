# New ACE SDLC — selective skill routing

The [stage flow](flow.md) defines the artifact-production sequence. This is the compact operational entrypoint. The inherited detailed skill set lives at `.agents/skills`; [provenance](skill-provenance.json) records the source snapshot. `reference/` contains detailed historical procedures, examples and templates; their old runtime assumptions, paths and command names are not active New ACE policy. For any full historical reference not included locally, inspect the pinned Hybrid-RAG source from the provenance record.

| Intent / risk | Read on demand | Output |
| --- | --- | --- |
| T0 docs, simple answer | AGENTS; inspect relevant files | scoped edit/check or answer; no full SDLC |
| Research R | ace-sdlc; reference/source/commands/research_codebase.md | source facts, pin, gaps; reuse completed research |
| Requirements S | ace-sdd-prepare, grill-me, grilling, grill-with-docs, to-spec; domain-modeling if domain ambiguity | FR/NFR PRDs, then OpenSpec proposal and behavior specs before A; update existing change for later features |
| Specs (S, before A) | pinned OpenSpec CLI; ace-sdd-prepare staged mode | proposal and behavior/ACs; design/tasks deliberately absent |
| Architecture A | ace-architecture-design, domain-modeling, codebase-design; relevant full design command | domain model, views, proposed ADRs, design.md, G02 crosswalk; ace-typespec-codegen only for selected versioned wire |
| Plan P/X | ace-to-tickets, to-tickets, ace-phase-plan; ace-plan-refinement for material T2; ace-stage-handoff for stacked PRs | tasks.md DAG, one brief per phase, independent A/B synthesis C where needed |
| Implement I | openspec-apply-change, tdd; Ponytail if relevant; full implement_backend.md | one phase, RED/GREEN, four gates, scoped Harbor and PR |
| Verify V | openspec-verify-change, code-review; sync/archive only after acceptance | independent evidence and owner-controlled acceptance |
| Contained regression | T1/Hotfix focused P/I/V, tdd or code-review as needed | minimal fix + short matched benchmark; no R/S/A restart |

Use the exact stage and fresh inputs. A skill is instructions, not proof of execution or a scheduler. Actual host skill invocation is NOT-OBSERVED unless traced. Keep the upstream skill body and license; the ACE compatibility overlay governs contradictory instructions. Use pinned CLI status/instructions/strict validation when OpenSpec is installed; do not auto-initialize a second store. A new task has one canonical tasks.md, no parallel issue ledger. For T2 use isolated fresh A/B contexts on identical inputs and one C synthesis; no fabricated independence. Use separate BUILD, ARCH, SEC, PLAN reviews; missing checks NOT-RUN. Before any write inspect actual HEAD, scoped AGENTS, open PRs and dirty worktree; prefer isolated worktree/branch, no auto merge. For material T2 choices record G02 before dependent edit; owner instruction to implement already accepted phase covers scoped offline work, not new decisions or egress.

## Install / discovery

Use native Hermes project-skill discovery, not a second installer or global copied prompts. Clone the repo, run the agent from its worktree, and in the intended Hermes profile explicitly trust that reviewed project using `hermes skills trust <absolute-project-root>` **if supported by the installed version**. In the pinned Hermes source inspected for this bootstrap, `.agents/skills` is a supported project directory and trust is per root. Each separate worktree may need explicit trust. Do not trust arbitrary clones or copy skills into shared/global profiles. Confirm actual discovery and stage invocation; an index of names/descriptions is not the same as loading all bodies. For older Hermes versions use its documented project-scoped external skills directory only after verifying behavior. For Codex use native repo-local `.agents/skills`. When a host does not support native skill invocation, read and apply the relevant project instructions explicitly and record that invocation was not observed.

## Historical reference usage

`reference/source/commands/` and `reference/source/templates/` retain full procedures, not shortened substitutes. `reference/source/standards/` and `reference/source/agents/` are reusable review/design guidance, not additional runtimes. Legacy script names, old domain contexts and diagrams are illustrative until the architecture/implementation adds real counterparts. No build tooling is installed by this migration.

## Active gate boundary (H-09)

The inherited [catalog](reference/QUALITY-GATES-CATALOG.md) and [selection guidance](reference/quality-gate-selection.md) are historical. The only observed planning validators so far are pinned OpenSpec CLI and the adapted temporary legacy phase checker; this is not installed CI or product verification. Select actual scope-appropriate checks, preserve NOT-RUN and exact-head evidence, and install generic checks with owning implementation phases. For a first local offline prototype do not require later provider/Harbor/Kanban/release oracles; never confuse diagnostic proof with final phase acceptance or bypass egress authorization.
