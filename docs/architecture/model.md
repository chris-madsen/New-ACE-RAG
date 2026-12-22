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

Current Python package `src/new_ace/` uses the hexagonal layers enforced by `pyproject.toml` Import Linter contracts (`ADR-009`): `domain/` (pure immutable value objects, invariants and `Protocol` ports, zero IO/boundary imports) and `adapters/` (effectful validation/mapping adapters for external boundaries). Native Hermes runtime plugins live in `integrations/hermes/` (`ace-workspace-routing`, `harbor_task_terminal`). Earlier planning labels (`evidence/`, `policy/`, `workflow/`, `hermes/`) map onto `domain/` (pure rules), `adapters/` (boundary codecs), and `integrations/hermes/` (native plugins) as each slice lands. Benchmark/release scripts live in `benchmarks/` and `infra/`, not imported by runtime. Reuse native command/MCP schemas, no wrapper tool for each provider. CE interface is scoped evidence assessment, not a replacement search API. Python/uv owns dependency lock; Node/Rust upstream tools are pinned artifacts, not reimplemented. A new TypeScript service, generic DI framework, external state store or TypeSpec contract is not justified yet.

Keep stateless operations stateless. Selection and managed acceptance need explicit guarded lifecycle (see views); index, inference streaming, worker dispatch and release reconciliation use upstream state machines. No custom FSM framework. Each owning seam has deterministic tests over observable interface plus separate native integration and real-agent qualification.

## Context map and consistency ownership (review H-05)

```mermaid
flowchart LR
  EP["Execution Policy"] -->|"effective capability policy"| CE["Context & Evidence"]
  EP -->|"scoped route"| EW["Engineering Workflow"]
  CE -->|"attributed evidence"| EW
  CE -->|"observation references"| ER["Evaluation & Release Evidence"]
  EW -->|"frozen task / phase identity"| ER
  ER -->|"bound independent verdict, not authority"| EW
  CG["CodeGraph / Serena"] -->|"native published interfaces"| ACL["Evidence anti-corruption mapping"]
  ACL --> CE
  H["Hermes profile / turn / Kanban"] -->|"native lifecycle and state"| EP
  H --> EW
  P["Platform trust / Harbor / model route"] -->|"independent authorization and receipts"| CE
  P --> EW
  P --> ER
```

Arrows express contract/data direction, not import dependencies or deployment units. CE consumes upstream CodeGraph/Serena contracts via thin ACL; EP and EW consume Hermes native lifecycle; EW consumes ER verification via a bound receipt, not ER orchestration code. Git/worktree bytes and platform authorization remain external authoritative inputs. No domain context owns another context's persistence.

## Big Picture Event Storming

```mermaid
flowchart LR
  A["Task requested"] --> B["Route selected"]
  B --> C["Scope authorized"]
  C --> D["Source observed"]
  D --> E["Evidence obtained / partial"]
  E --> F["Decision / handoff bound"]
  F --> G["Worker claimed"]
  G --> H["Change observed"]
  H --> I["Verification submitted"]
  I --> J{"Independent gate"}
  J -->|"reject or stale"| K["Rework required"]
  K --> G
  J -->|"accept"| L["Phase accepted"]
  L --> M["Experiment reconciled"]
  M --> N["Release qualified or rejected"]
  classDef event fill:#fce5cd,stroke:#b45f06,color:#222
  class A,B,C,D,E,F,G,H,I,K,L,M,N event
```

Solo investigation may finish after E; local code edit need not use Kanban. Full SDLC traverses the applicable sequence; no compulsory event publication, persistent event log or queue. Hot spots: unknown coverage at E; changed source at F/I; claim expiry at G; incomplete usage at M. Actor, command, policy and external-system details remain in the Event Storming table above.

## Tactical consistency boundaries

| Boundary / aggregate root (logical) | Value objects and invariant | Authoritative owner / atomicity |
| --- | --- | --- |
| Evidence observation (CE) | QueryScope, SourceObservation, EvidenceRef, provider generation, cancellation identity. Evidence is valid only for declared scope and observed bytes, never universal graph completeness | Native provider index and scoped Git/filesystem observation. Immutable observation receipts; no transaction across unrelated engines. Revalidate relevant bytes and generation; uncertain races yield Partial/Stale. |
| Effective session selection (EP) | Session ID, turn epoch, requested and effective config digest, explicit mode, policy version. Exactly one confirmed effective config per turn | Hermes native session/turn owner; serialized turn-boundary application or controlled restart; compare epoch/config before publishing receipt. |
| Managed phase assignment (EW) | Logical phase, attempt/run/claim, immutable input and candidate identity, protected verdict. Only current authorized attempt can release successors | Native Kanban transaction and protected gate; OpenSpec acceptance evidence bound to immutable artifact. No distributed transaction with mutable worktree. Freeze candidate at review and fence further writes before successor release. |
| Trial (ER) | Frozen comparison manifest, physical attempt identities, quality/usage outcomes. Count each physical attempt once; unknown is not zero | Harbor/protected provider and verifier receipts. Deterministic reconciliation on immutable identities; finalized aggregate invalidated if inputs/receipt completeness change. |

These are minimal consistency boundaries, not instructions to persist new aggregate objects. Domain rules consume native observations; only add adapter state if required by a proven seam.

## Process-level / design-level Event Storming: two concurrency walkthroughs

### EP — role change during an in-flight turn

```mermaid
sequenceDiagram
  participant U as Operator
  participant H as Hermes turn owner
  participant P as Pure selection policy
  U->>H: Select role or mode (session, epoch)
  H->>P: Validate request and policy
  P-->>H: Pending or rejected
  Note over H: Current turn keeps its effective config
  H->>H: Reach safe turn boundary and checkpoint task
  H->>H: Apply native config or controlled resume
  alt observed capabilities match expected config
    H->>P: Confirm epoch and actual config
    P-->>U: Effective selection applied
  else failed restart, mismatch or stale request
    H->>H: Restore and verify prior config
    P-->>U: Rejected or unavailable
  end
```

- State: Effective(config, epoch) → Pending(request, expected_epoch) → Applying → Effective(new_config, next_epoch), Rejected(previous verified config), or Unavailable. Commands RequestSelection and ConfirmSelection reject a mismatched session/epoch, forbidden capability or stale confirmation. Do not mark prior config effective if restoration cannot be observed. Queue or explicitly reject a second request; it cannot overwrite an applying request silently.
- Pure decision: validate explicit-mode precedence, permitted capabilities and expected epoch; effects only after current turn is complete/cancelled through native lifecycle. Checkpoint contains task and approved references, never another profile's history/credentials. Apply, observe, compare and publish at the serialized native boundary. If restart fails, restore and observe previous state, otherwise block next turn until operator recovery. Late callbacks cannot publish a previous epoch.
- Oracle: request while inference/tool execution active; assert unchanged current-turn tools; simulate failed restart and failed restoration; check rejected/unavailable vs falsely applied; concurrent request and stale confirmation cannot change state. Actual native UI/CLI test in F07. No private global mutable tool catalog.

### EW — reviewer acceptance races source changes / expired claim

```mermaid
sequenceDiagram
  participant W as Worker
  participant K as Native Kanban / protected gate
  participant R as Independent reviewer
  W->>K: Submit candidate head + run / claim
  K->>K: Fence writes and freeze candidate
  K->>R: Exact candidate and immutable inputs
  R-->>K: Bound verdict
  K->>K: Recheck claim, scope, candidate and current inputs
  alt all current and independent PASS
    K->>K: Protected native transition / successor release
  else changed source, expired claim or late result
    K->>K: Reject stale verdict; rework or new attempt
  end
```

- State: Running(assignment) → Review(frozen candidate) → Accepted(bound verdict) or Rework/Blocked. SubmitEvidence and AcceptPhase reject wrong run/profile/claim, changed input, expired ownership, unprotected writes, or missing independent verdict. LateWorkerResult is ignored for acceptance but retained as attempt evidence.
- Pure decision validates expected and observed assignment, input digest, candidate and oracle identity. Protected owner quiesces worker writes or reviews immutable candidate; check actual diff (including untracked/renamed files and interface changes), classify risk and attach required semantic/test proof. At native transaction/fence recheck current claim or protected review ownership, current authorized input identity and immutable candidate. Compare-and-set transition and dependent release through existing native guard. A DB transaction alone cannot make external mutable source atomic: only release the exact frozen candidate under a protected write fence; if that is unavailable, block managed acceptance. Subsequent change invalidates dependent evidence, not the historic verdict on old bytes.
- Oracle: source changes during review, expired/reclaimed claim, duplicate and late old-run receipt, shell-created public API change, changed protected tests, and missing evidence cannot release successor. Successful exact candidate releases each eligible successor once. F06/F09 own these probes, not F01 prototype.
