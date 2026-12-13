# Architecture model — proposed

## Strategic DDD

New ACE is a native context-engineering extension of Hermes, not a new inference runtime. The core domain is **verified context economy**. Supporting domains: execution policy, engineering workflow/acceptance, and evaluation. Generic/external domains: Git/worktree lifecycle, provider-native indexing, LSP, compression, inference, credentials, packaging and scheduling. Documentation/memory are later contexts; do not introduce their stores now.

| Bounded context | Owns | Delegates / relationship |
| --- | --- | --- |
| Context & Evidence (CE) | Scope, evidence identities, required-source/risk decision, truthful coverage and exact expansion | CodeGraph owns parsing/index/rank/continuation; Serena owns LSP lifecycle; Git/native workspace owns bytes. Thin anti-corruption mapping, no shadow index |
| Execution Policy (EP) | Independent role/mode/route selection, effective configuration and authorized escalation; admissible optimizer policy | Hermes owns sessions, tool catalog, skills, turn loop and commands; RTK/Headroom own transforms |
| Engineering Workflow (EW) | Scope, canonical artifact fingerprints, protected gate rules, compact handoff | OpenSpec owns acceptance; native Kanban owns operational cards/claims/refill; reuse legacy guard/projector where necessary |
| Evaluation & Release Evidence (ER) | Matched experiments, reconciled usage, independent verdicts, exact-bundle qualification | Harbor executes environments; provider receipts own usage, Flux/Helm own reconciliation, CI/registry own artifact publication |
| Platform trust (external) | Workspace/process access, egress, OAuth, release/secret ownership | Existing protected runner, OpenBao/ESO, provider route, Nix/k3s; ACE does not authenticate to ChatGPT |

These contexts are cohesive in-process Python modules plus existing native systems. A context is not a service, new database or event bus. Dependencies: EP chooses policy for CE and EW; CE emits evidence references to EW/ER; EW submits native tasks and sends accepted artifact identity to ER; ER returns verification evidence, not policy grants. Platform trust independently constrains all effects. No reverse dependency from CE to benchmark or workflow infrastructure.

## Event Storming

Past-tense events are conceptual transition outcomes, not a mandate to implement event sourcing.

| Actor / command | Domain event or rejection | Policy / consistency boundary / hot spot |
| --- | --- | --- |
| Operator selects role/mode/route | Selection requested → effective selection applied / rejected | At turn boundary; requested != effective until confirmed; explicit mode survives role change |
| Agent explores scoped source | Source observed → evidence obtained / coverage partial | Native engine result and verified source identity; concurrent dirty edit invalidates observation |
| Agent proposes risky change | Semantic check required → verified / unresolved | Independent risk classification (not LLM confidence); exact references; unsupported high-risk operation cannot claim verified acceptance |
| Agent runs command | Rewrite applied / bypassed → command result observed | Existing approval and terminal backend; no second command execution for expansion |
| Result optimizer processes output | Original retained → compressed / bypassed | Protected source/error/exit metadata immutable; no inaccessible marker |
| Architect publishes handoff | Handoff bound / stale | Frozen task, source, AC and decision fingerprints |
| Owner authorizes scoped phase | Assignment prepared → native graph projected | Stable logical phase identity, transactional publication or staged non-runnable projection; no duplicate ledger |
| Kanban worker claims | Claim bound → work observed | Actual profile/run/worktree and allowed write scopes; exclusive conflicts, parallel refill |
| Reviewer verifies | Evidence rejected / accepted → eligible successors released | Trusted reviewer checks actual exact-head result, not worker assertions |
| Operator cancels or retries | Cancellation recorded / new attempt linked | No replay of completed accepted effects; late results fenced |
| Evaluator freezes suite | Arm pinned → attempts reconciled → outcome independently scored | Model/source/fixture/artifact identities; unknown usage stays unknown |
| Release operator promotes | Bundle tested → stable advanced / rollback requested | Immutable manifest and observed Flux/pod identities before/after; legacy resources unchanged |

## Tactical functional model

Use immutable Python dataclasses, enums and tagged result unions (candidate implementation conventions, not code). Rules stay in domain functions, adapters perform I/O. Use exhaustive state matching and explicit error values; no god-service or generic repository abstraction. Native stores own their existing durable state.

```text
WorkspaceRef = (repo_id, canonical_root, worktree_id, source_observation)
SourceObservation = (revision, observed_digest, coverage, observed_at)
EvidenceRef = (workspace, path, byte_digest, range, method, provider_id)
EvidenceOutcome = Verified(items, coverage) | VerifiedEmpty(coverage)
                | Partial(items, missing, reason) | Stale | Unsupported
                | Unavailable | Denied | Cancelled
Risk = Low | RequiresSemanticCheck(reason) | Unresolved(reason)
Selection = (role, requested_mode, explicit_mode, route, policy_version)
EffectiveSelection = (selection, observed_capabilities, turn_epoch)
Assignment = (task, phase, run, claim, actual_profile, workspace, input_digest, write_scope)
GateOutcome = Pass(bound_receipt) | Fail(reason) | Unknown(reason) | NotRun
Handoff = (task, revision, references, decisions, constraints, ACs, unresolved)
Usage = Known(provider_fields, attempt_id) | Unknown(reason)
Trial = (suite_id, task_id, arm_id, attempt_id, manifest_digest, verdict, usage)
```

Pure contracts (conceptual signatures; no new wire DTOs):
- CE: `classify_risk(operation, targets, observation, policy) -> Risk`; `assess_coverage(required_sources, observations) -> EvidenceOutcome`; `validate_evidence(expected, observed) -> Result`. The inputs include intent/operation and current source facts, not model confidence alone. Source change or unknown membership cannot become verified empty.
- EP: `request_selection(current, command, policy) -> Result[PendingSelection, DomainError]`; `confirm_selection(pending, observed, epoch) -> Result[EffectiveSelection, DomainError]`; `choose_transform(result_metadata, policy) -> Bypass | Eligible`. No implicit grants, hidden budget override or lossy fallback.
- EW: `select_route(intent, risk_floor, known_inputs) -> ScopedRoute`; `validate_assignment(expected, observed) -> Result`; `may_release(phase, evidence, current_inputs) -> Result`. Reuse legacy pure policy/binding logic; keep Kanban dispatch and DB in Hermes.
- ER: `reconcile_usage(expected_attempts, provider_events) -> Known | Unknown`; `evaluate(quality, usage, frozen_baseline) -> AcceptedMetric | Incomplete | Rejected`. Sum per-call input+output, not cumulative snapshots; cached/reasoning subsets counted once; all failure cost retained.

Effects: adapter obtains scoped observation → pure rule → actual native operation with scoped cancellation → recheck observation / authorization → map outcome → retain redacted identity/evidence. For selection, validate prospective config, apply through native lifecycle, observe actual tools and publish effective receipt only on match. For managed gate release, recheck current claim/input/evidence inside protected native transaction or fence; a worker cannot write the gate or board authority. For artifacts, use atomic file writes and versioned digests via maintained libraries. No extra DB unless native lifecycle cannot fulfill an accepted contract and a new ADR justifies it.

## Module placement and depth

Proposed Python package `src/new_ace/`: `evidence/` (scope/coverage/risk + native result mapping), `policy/` (selection and transform policy), `workflow/` (reuse/adapt protected rules, handoff and native projection), `hermes/` (plugin entry and actual native integrations). Benchmark/release scripts live in `benchmarks/` and `infra/`, not imported by runtime. Reuse native command/MCP schemas, no wrapper tool for each provider. CE interface is scoped evidence assessment, not a replacement search API. Python/uv owns dependency lock; Node/Rust upstream tools are pinned artifacts, not reimplemented. A new TypeScript service, generic DI framework, external state store or TypeSpec contract is not justified yet.

Keep stateless operations stateless. Selection and managed acceptance need explicit guarded lifecycle (see views); index, inference streaming, worker dispatch and release reconciliation use upstream state machines. No custom FSM framework. Each owning seam has deterministic tests over observable interface plus separate native integration and real-agent qualification.
