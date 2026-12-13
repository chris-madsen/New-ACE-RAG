# Quality, workflow and assurance — proposed

Concern: quality-gated context economy, protected phase completion, bounded latency and resource usage. The PRDs and OpenSpec own numerical acceptance thresholds.

## Native role pipelines and consistency

OpenSpec owns phase scope, dependencies, ACs and acceptance; Hermes Kanban owns operational task state. Reuse old ACE native SDLC policy/binding/projector/guard on compatible pinned Hermes, after removing CBM-specific checks and old product assumptions. No custom dispatcher or parallel acceptance DB. Protected graph publication uses native transaction/staged unclaimable cards; compare exact expected identity on replay. Distinguish code-ready and acceptance-ready dependencies, conflict/write scope, resource availability. A worker cannot grant itself approval by altering card, DB, files or tests. If native APIs do not enforce gate release, qualify the existing guarded native patch in isolated checkout; do not treat a prompt or observer hook as enforcement.

```mermaid
stateDiagram-v2
  [*] --> Waiting
  Waiting --> Ready: dependencies and scope valid
  Ready --> Claimed: native claim + identity
  Claimed --> Running: protected worker bound
  Running --> Review: evidence submitted
  Review --> Accepted: independent bound PASS
  Review --> Ready: scoped rework / new attempt
  Running --> Paused: authorized pause
  Paused --> Ready: valid resume
  Running --> Cancelled: authorized cancel
  Running --> Failed: bounded failure
  Failed --> Ready: authorized retry
  Accepted --> [*]
  Cancelled --> [*]
```

This is the protected acceptance lifecycle mapping, not a second persisted FSM. Native cards can have additional operational states. Completed effects are not replayed; stale claim or policy fingerprint rejects successor release. Refill free eligible slot without batch barrier. Full / Feature / Hotfix / Direct route from actual risk, explicit stage and verified prerequisites; unknown risk cannot silently shorten route. No stage-only expansion into implementation. Compact handoff preserves task, revision, references, decisions, constraints, ACs and unresolved evidence.

```mermaid
sequenceDiagram
  participant O as Owner / Architect
  participant P as OpenSpec + protected policy
  participant K as Native Kanban
  participant W as Programmer profile
  participant R as Independent verifier
  O->>P: Freeze scoped phase graph and authorization
  P->>K: Project ready native cards
  K->>W: Claim dependency-ready isolated task
  W-->>R: Exact-head result and evidence
  R->>P: Bound gate outcome
  alt accepted
    P->>K: Permit eligible successor
  else failed or stale
    P->>K: Scoped rework or block
  end
```

## Benchmark architecture

Exactly two permanent suites. Minimal = original Gin, Excalidraw, OkHttp + fixed short code-edit task. Full = all seven originals, frozen D1–D5 (read-only retrieval, not code-edit cases), fixed SWE-bench Verified sample, semantic/multi-agent/isolation cases. Reuse old ACE `scripts/freeze_swebench_harbor_tasks.py` (pinned dataset revision c104f840cc67f8b6eec6f759ebc8b2693d585d4a; deterministic hash selection, default 10 cases × 3 repeats), independent hidden oracle and source pins. Actual sample IDs/runtime remain to freeze before scoring. A small existing cross-file **code-edit** fixture `benchmarks/harbor/ace-retrieval-impact` at Hybrid-RAG@4e0c679 is a candidate for fast tuning: connection retry vs payment regression; original verifier exists. It is synthetic, not a real OSS issue or a D1–D5 task. Do not silently substitute it for the agreed real-code-change Minimal fixture; qualify a fast real SWE-bench case or obtain explicit scope approval. Use the existing fixture only for offline/diagnostic preflight until resolved. Full includes predeclared holdout inside Full, not third suite.

Freeze manifest: prompt/source tree, agent/model/effort, exact profile/tool surface, policy, environment/OCI digest, cache and timeouts, oracle identity. Native stays normal; no test-only behavior patch. Compare Native, original CodeGraph, preceding accepted stack ±one optimizer. A cached accepted matched Native result is valid only for exact unchanged inputs; periodic refresh Full. Different runs/attempts preserved with actual usage including failures, retries/subagents/auxiliary. Unknown or invalid usage cannot prove savings. Report all attempts, total per accepted task, pass rate, per-task changes, median/spread for repeats, costs, disk/CPU/RAM/latency. Treatment registration is not activation; observe actual model-visible result and provider attempt. Quality source oracles and code behavior tests independent, protected from workers; no blind grading by producing agent. Separate original prompts and source-grounded variants.

180s complete Minimal candidate wall clock (including acceptance), 30s normal warm affected deterministic PR, Full 8h, warm retrieval p95 2s excluding inference. Prepare images/indices before iteration with separate measured cold cost; run 2 then 4 isolated eligible workers (no provider bypass), avoid serial setup or whole-suite rerun on each tiny fix. Include queue/prep, agent, verifier in timing receipt; report excluded prewarming explicitly, do not hide wall time. Prior 181s Excalidraw Native and variable provider latency make budget unproven. Measure candidate complete invocation; if fails, optimize then present measured tradeoff rather than weakening fixture/quality or dropping case. Qualify resource footprint with existing cluster capacity and legacy workload isolation.

## Meyer DbC and architecture fitness

| Owning seam | Require | Ensure / invariant | Frame / exceptional postcondition | Cheapest oracle + higher evidence |
| --- | --- | --- | --- | --- |
| CE scoped native retrieval | authorized root, scope, current observation | evidence exact and required coverage verified, no stale-as-current | source unchanged; denied/partial/cancelled explicit, no late result assigned to next call | path/symlink, dirty race, empty and digest fixtures; real CG/LSP integration and actual agent tool evidence |
| EP selection/optimization | allowed request, safe turn, supported transform | observed effective policy; preserve result semantics and original access | no other profile/history/grants mutated; reject/bypass on uncertainty | tagged transition matrix, failed config, exit/error/expansion round trip; native commands and model-visible transform |
| EW handoff/gate | exact task/claim/profile/worktree/inputs; approved stage | protected gate accepts only bound independent verdict, no duplicate release | unrelated phase unchanged; stale, forged, cancelled or changed tests cannot advance | native projector/replay and negative mutation tests; 1 slot then 2/4 actual overlap and reviewer rework |
| ER reconciliation | frozen matched arms, expected attempt IDs, independent oracle | one counted usage per physical attempt, correct denominator, truthful UNKNOWN | no held-out oracle leaked or rewritten; missing quality/usage invalidates savings | arithmetic/identity/receipt negatives, actual Harbor paired trials |
| Platform authorization/release | authorized source/destination, exact attempt/bundle | protected send and immutable bundle identity | no credentials in task, no forbidden sends, legacy unaffected; failure retains prior stable | negative policy/egress tests, exact provider and deployed E2E after approval |

Fitness rule proposals: domain modules cannot import Hermes/provider/cluster adapters; workflow may not own scheduler/DB; runtime cannot import benchmark fixture/oracle; no credential flow to task; no new model route; native artifact version pin and effective capability receipts required. Use appropriate existing Python dependency/lint tooling and adapted legacy checks; do not copy TS ast-grep rules unchanged. Fast deterministic affected tests, full native/Harbor checks separate. The initial executable type-safety and import contracts are authorized in ADR-009 and wired into deterministic CI. They enforce the implemented domain/adapter and runtime/oracle boundaries; remaining fitness rules require their real runtime seams. No broader product acceptance follows.

## Governance and evidence

A/B/C plan refinement: exact frozen S baseline; free A and skills-led B need separate fresh isolated contexts, identical input, no cross-access, private candidate evidence, C synthesis after X. Present architecture is a single-context proposed B-style design. Independent A/B preparation is not attested; no synthesis claim. Do not release dependent implementation until G02 decisions and applicable evidence. Owner decides merge/release. Structural validation != implementation != provider-wire != agent E2E != benchmark acceptance. Architecture views and ADRs summarize one canonical design; no alternate task ledger.

## Economics and independent verdict contract (H-07)

Pre-register workload identity, arm configuration, model/effort, role responsibility, native tools, cache policy, accepted quality rubric, repeat/order policy and required evidence. Comparison unit is the same task and responsibility (for a role pipeline the same whole task through acceptance, not Programmer-only against Native end-to-end). Modes may change policy, not silently change model/effort. Each physical provider attempt has a unique provider/attempt identity linked to task, turn, tool invocation and verifier. Count actual input plus output once; cached reads/creation and reasoning are provider-defined included subsets or separate additive fields only if documented, never double count. Reconcile cumulative counters into deltas with evidence; reject duplicates, wrong arm or unexplained gaps. Include all retries, failed tasks, auxiliary inference and subagent traffic.

For matched suite arm a, let T_a = sum of actual token spend across all frozen scheduled attempts (including failures) and A_a = count of independently accepted task outcomes, counted at most once per logical task repetition. Cost-per-accepted = T_a / A_a, undefined if A_a=0 or required usage unknown. Savings = 1 - (T_candidate/A_candidate)/(T_native/A_native), with positive baseline denominator. Report acceptance rates, per-case paired spend and quality, timeout/unknown counts, and aggregate. Do not compare unequal workload mixes, select best retries or hide a bad case in a weighted total. Any independently demonstrated required behavior/quality regression blocks promotion until fixed; token overspend on a specific case is a visible diagnostic, not automatically a failure of an aggregate threshold. A zero-source-read answer cannot satisfy a source-grounded oracle merely from plausible prose. Distinguish original prompt result from source-grounded variant.

Minimal is a fast diagnostic signal and required complete iteration gate; one matched run or exact accepted stored baseline can guide fixes, not prove generalizable superiority. Full freezes independent holdout, pre-registers repeat policy (candidate three matched repeats for selected SWE cases from existing selector; other cases and budget to qualify in F03), balances arm order where possible, reports paired distributions/median/spread, sample count and uncertainty. Use paired intervals only when sample and method support them; too few valid accepts or unresolved uncertainty cannot establish improved quality. Define per-task source/behavior rubric and meaningful improvement before judging; Max Intelligence may use up to 20% overhead only when independent evidence meets the predeclared improvement criterion, otherwise no overhead. All agreed numerical goals remain unchanged. Exact minimum accepted sample/variance margin and quality scoring rubric must be frozen before formal F03/F11 promotion, not retrofitted to observed results. No statistical confidence requirement for first local diagnostic.

## Optimizer output recovery (H-04)

At the actual native command/result seam classify observed output as Exact (original authorized bytes), Redacted (policy-filtered, not exact), or Diagnostic (structured/truncated summary, not exact). Retain only approved data; never treat an opaque spill pointer as proof of recoverability. Before transforming require a scoped native original handle or equivalent verified native exact read, bound to task/workspace/turn/invocation, byte digest, encoding, visibility, expiry and size cap. RetrieveOriginal(handle, authorized_scope) either returns the permitted original with verified identity or explicit Denied/Expired/Unavailable/NonExact; use existing protected native retention/spill where possible, not a new persistent store by default. Code expansion uses exact source at its bound observation, not changed source as an original. No secret bypass via expansion. Verify native storage TTL, cleanup on task expiry and bounded size at F04/F05; absent proven policy/retention, bypass affected transform class. Preserve actual exit/error and one execution; never rerun command to recover output. Test UTF-8/mixed newline boundaries, expired/foreign/unauthorized spill, command error and multiple transforms. If RTK rejected, Headroom can still be assessed independently on CodeGraph stack.
