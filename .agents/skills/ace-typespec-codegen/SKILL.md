---
name: ace-typespec-codegen
description: Design, extend and verify ACE TypeSpec-first public contracts and generated API boilerplate, preserving functional DDD, exhaustive mappings, policy and protocol compatibility.
---

## New ACE adaptation (binding for this skill)

Read the root [AGENTS.md](../../../AGENTS.md) and [New ACE SDLC](../../../docs/sdlc/README.md). Invoke this skill only for the selected stage, not as permanent prompt context. The detailed migrated procedure below retains the original methodology. Where it mentions legacy ACE product architecture, accepted CBM/Bifröst-only rules, already-installed checks or old paths, those are historical references, NOT New ACE requirements. New ACE uses CodeGraph; provider-native Hermes is the first runtime; gateway-independent core; approved existing subscription route for live trials. No new runtime or wire contract before architecture decision. Use actual repository-supported commands; old npm/pnpm script names are references only until ported and verified. Missing commands are NOT-RUN; do not install the legacy stack or claim PASS.

For the greenfield foundation, S produces functional/non-functional PRDs and then OpenSpec proposal.md plus behavior specs with acceptance IDs. A consumes those specs and produces architecture/model/ADRs and design.md, with TypeSpec only for selected versioned contracts. P/X adds tasks and phase briefs. Do not generate placeholder design or tasks in S; reconcile changed requirements at their owning stage. For later features with an existing accepted OpenSpec change update it in place. Reuse existing artifacts and do not rerun earlier stages. Do not copy old domain models or create duplicate trackers. Detailed historical procedures are under docs/sdlc/reference; current authority is README/AGENTS and accepted New ACE decisions.

# ACE TypeSpec Contract-First Codegen

Read root \`AGENTS.md\`, the accepted OpenSpec change, ADR and [full codegen plan](../../../docs/sdlc/reference/TYPESPEC-CODEGEN-COVERAGE.md). This project-owned skill implements ACE's contract-first generation and verification procedure.

## When to invoke
- Adding/changing a public Gateway Projection operation or error.
- Changing Gateway or native Hermes JSON schema after evaluating TypeSpec compatibility.
- Adding generated SDK/server/validator, permission metadata or DTO mappers.
- A PR changes generator/compiler, schema or output files.

## Procedure
1. Confirm existing source-of-truth and version; inspect actual runtime and current public wire fixtures.
2. Event Storming and OpenSpec define semantics; TypeSpec owns public shape; immutable ADTs/pure functions own business behavior.
3. Define/update TypeSpec operation and tagged result/errors with explicit required/optional/null and version semantics.
4. Run pinned emitters (if installed) and verify emitted OpenAPI/JSON Schema.
5. Regenerate supported SDK, server interface, schema validators, mock interfaces and docs **only where a maintained generator is selected**.
6. Inspect mechanical mappings. Added fields and enum values MUST be covered; if there is no correct source mapping, fail generation or test, never emit a placeholder.
7. Confirm generated access metadata and independently test actual send-time policy enforcement.
8. Validate wire→decoder→domain ADT→pure function/Effect→encoder/SDK roundtrip, including invalid/denied/partial/unavailable and old client cases.
9. Run generation→diff clean, compatibility check against base and any actual provider/agent E2E required.
10. Report tool names/versions, commands/exits, generated files, mapping completeness, unsupported emitter features, exact SHA, real tests and NOT-RUN gates.

## Don't
- Don't write business invariants into generated handlers or generated mapping templates.
- Don't implement an alternate Gateway transport in place of official SDK.
- Don't add a handwritten duplicate public schema source.
- Don't call uninstalled TypeSpec emitters or imagined plugins PASS.
- Don't infer protocol compatibility from TypeScript compiler success alone.
- Don't silently default an unmapped field.
- Don't make TypeSpec directives your only security enforcement.
- Don't overwrite existing working clients while migrating.

## Output
\`\`\`markdown
# TypeSpec codegen evidence
OpenSpec AC/ADR:
Public contract owner/version:
Changed .tsp:
Generated artifacts / generator versions:
Mapper field coverage:
Allowed schema variants:
Breaking changes and owner approval:
Commands + exit at source SHA:
Provider E2E real / mock / NOT-RUN:
Gates TSP-01..08:
Remaining unsupported syntax/adapter work:
\`\`\`
