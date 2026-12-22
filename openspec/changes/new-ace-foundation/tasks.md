# Tasks — New ACE foundation

**Stage P — provisional.** Input main `1c8e5cf1cfd52b473ee7a18579a882dc71ab1a75`, architecture PR #4 merged; proposed ADRs, G02 pending, independent planning not attested. [Design](design.md) and [specs](specs/) unchanged. This is the single acceptance ledger; no separate GitHub issue queue. 11 vertical slices; forecast 10,690 changed handwritten LOC (source/tests/other, added plus deleted; estimates only, not a quota). Generated/vendor bulk counted separately when selected and reviewed.

## Owner-authorized engineering prerequisite

- [x] Establish typed domain and boundary patterns, locked Python quality tools, strict JS/TS gates, legacy-debt ratchet, property and negative checker/import probes in the deterministic verification workflow (ADR-009). Applies to every subsequent phase; does not mark any F01–F11 acceptance complete. CI and exact-head review remain required.

> **Package layout note (ADR-009):** Existing code and `pyproject.toml` Import Linter contracts use `src/new_ace/domain/` and `src/new_ace/adapters/`, with native Hermes plugins under `integrations/hermes/`. Proposed `src/new_ace/{evidence,policy,workflow,hermes}/` paths below are historical phase-planning labels that map to those layers when each slice is implemented (see `docs/architecture/model.md`).

## Dependency DAG and LOC budget

| ID / title | Blocked by | Acceptance IDs | Forecast source/test/other = total LOC | Observable deliverable |
| --- | --- | --- | --- | --- |
| F01 — Native Hermes + CodeGraph vertical slice | none | AC-001, AC-002, AC-004, AC-027, AC-028, AC-029 | 420/400/260 = 1080 (~12 files) | Pinned local Hermes profile invokes original CodeGraph MCP, with native tools retained, current exact source and explicit scoped failure/cancellation. No optional providers required. |
| F02 — Trusted Harbor task and provider boundary | none | AC-017, AC-025, AC-031, AC-032 | 410/440/280 = 1130 (~11 files) | Actual task-scoped native terminal/MCP view, protected runner credentials, approved physical-send boundary and concurrent isolated workers. |
| F03 — Matched Harbor evidence and baseline | F01, F02 | AC-018, AC-019, AC-022, AC-034 | 450/380/280 = 1110 (~11 files) | First matched Native vs original CG diagnostic trial, frozen Minimal/Full manifests, independent quality and exact usage receipts. No new scheduler. |
| F04 — RTK native command optimization | F01, F03 | AC-005 | 230/260/120 = 610 (~5 files) | Actual supported terminal command is rewritten once through original RTK and executes in task workspace, preserving approval, returncode and recoverable output. |
| F05 — Headroom safe result compression and admission | F03 | AC-006, AC-007 | 330/370/130 = 830 (~6 files) | One eligible native result transform with recoverable original and measured per-optimizer default admission, avoiding double compression. |
| F06 — Risk-triggered Serena semantic verification | F01 | AC-003, AC-024, AC-030 | 440/450/180 = 1070 (~8 files) | High-risk change gets exact independent LSP verification even without CG warning; low-risk native query has no forced duplicate lookup; language support explicitly qualified. |
| F07 — Role, mode and SDLC controls | F01 | AC-008, AC-009, AC-010 | 440/360/200 = 1000 (~8 files) | Interactive same-application selectors and CLI shortcuts apply independent role/mode/route with actual effective capability receipt and preserved task. |
| F08 — Risk-based SDLC route and compact handoff | none | AC-011, AC-012, AC-014 | 330/350/160 = 840 (~6 files) | Resume exact existing stage, select correct risk route and carry compact source-bound handoff without replaying previous phases. |
| F09 — Protected native Kanban and independent acceptance | F02, F07, F08 | AC-013, AC-015, AC-016, AC-035, AC-036 | 460/460/260 = 1180 (~10 files) | Native Kanban dispatches dependency-ready isolated profiles, protected reviewer gate controls successor release, rework/cancellation/replay safe; actual independent planning evidence supported. |
| F10 — Reference GitOps deployment and immutable rollback | F01, F02 | AC-023, AC-026, AC-033 | 330/330/430 = 1090 (~11 files) | Separate reproducible New ACE release on existing k3s; immutable source/artifact/deployment evidence, protected stable promotion and rollback. |
| F11 — Integrated quality, latency and economics qualification | F03, F04, F05, F06, F07, F09, F10 | AC-020, AC-021 | 210/360/180 = 750 (~6 files) | Prove independent acceptance, measured economics and all approved budgets on exact integrated head, or record failure and targeted regression repair. |

## Execution frontier

```mermaid
flowchart LR
  F01["F01"]
  F02["F02"]
  F01 --> F03
  F02 --> F03
  F01 --> F04
  F03 --> F04
  F03 --> F05
  F01 --> F06
  F01 --> F07
  F08["F08"]
  F02 --> F09
  F07 --> F09
  F08 --> F09
  F01 --> F10
  F02 --> F10
  F03 --> F11
  F04 --> F11
  F05 --> F11
  F06 --> F11
  F07 --> F11
  F09 --> F11
  F10 --> F11
```

Start F01, F02, F08 independent offline in separate worktrees after scoped owner permission. F01 local offline proof is first priority; F02 is not a prerequisite to that proof. F01 code-ready and F02 trusted runner code/qualification unlock Harbor F03; F01 real-agent evidence can be collected in F03 without circular acceptance dependency. A short local diagnostic on the already authorized model route may precede Harbor F03, with permission and no final acceptance claim. F06/F07 offline after F01; F10 after F01/F02. F04 and F05 are independent candidate trials unlocked by F03, not a dependency chain. Each optimizer is evaluated incrementally against the preceding **accepted** stack; if RTK is rejected or disabled, Headroom can still be tested against the CodeGraph baseline. If RTK is admitted, Headroom's incremental trial compares that accepted configuration with and without Headroom. F11 requires an explicit admitted/rejected/disabled disposition and evidence for each trial, **not** both optimizers being enabled. F09 waits for F02/F07/F08. F11 integrates all terminal branches. Existing proposed runtime interfaces may be developed independently of external qualification, but integration/acceptance must wait for actual predecessor evidence. F06 and F07 may be written before F03, their actual agent/benchmark qualification depends on F02/F03 and relevant admitted optimizers; F08 native acceptance depends on F01/F07, not its offline completion. Avoid cycle by treating these as integration evidence gates, not prerequisites to publishing offline code. F02 standalone trust preflight can run before F01 but combined native graph/workspace proof is required before F03. No acceptance on assumed upstream capability.

No two agents write same worktree or overlapping paths. Each phase has owned file scope below; canonical tasks.md completion and shared lock/config updates serialized by integration owner. New shared dependency or path changes require explicit conflict edge/replan; do not let separate writers edit the same lockfile. Start with two qualified slots then four only after actual isolation/resource/egress qualification. Use native Kanban only after F09 qualifies; before that normal isolated PR worktrees, no new scheduler. Priority to F01/F02/F03 for earliest evidence. P1 optional optimizer experiments and P2 services not included in foundation acceptance; do not expand work to meet LOC estimates.

## Phase ledger

- [ ] F01 — [Native Hermes + CodeGraph vertical slice](phases/F01.md) — AC-001, AC-002, AC-004, AC-027, AC-028, AC-029
- [ ] F02 — [Trusted Harbor task and provider boundary](phases/F02.md) — AC-017, AC-025, AC-031, AC-032
- [ ] F03 — [Matched Harbor evidence and baseline](phases/F03.md) — AC-018, AC-019, AC-022, AC-034
- [ ] F04 — [RTK native command optimization](phases/F04.md) — AC-005
- [ ] F05 — [Headroom safe result compression and admission](phases/F05.md) — AC-006, AC-007
- [ ] F06 — [Risk-triggered Serena semantic verification](phases/F06.md) — AC-003, AC-024, AC-030
- [ ] F07 — [Role, mode and SDLC controls](phases/F07.md) — AC-008, AC-009, AC-010
- [ ] F08 — [Risk-based SDLC route and compact handoff](phases/F08.md) — AC-011, AC-012, AC-014
- [ ] F09 — [Protected native Kanban and independent acceptance](phases/F09.md) — AC-013, AC-015, AC-016, AC-035, AC-036
- [ ] F10 — [Reference GitOps deployment and immutable rollback](phases/F10.md) — AC-023, AC-026, AC-033
- [ ] F11 — [Integrated quality, latency and economics qualification](phases/F11.md) — AC-020, AC-021

## Per-slice scope and verification contract

### F01 — Native Hermes + CodeGraph vertical slice

- **Write scope (proposed files):** pyproject.toml; uv.lock; infra/nix/flake.nix; infra/nix/flake.lock; infra/nix/README.md; src/new_ace/__init__.py; src/new_ace/evidence/source.py; src/new_ace/evidence/coverage.py; src/new_ace/hermes/graph.py; profiles/native-codegraph.yaml; tests/test_graph.py; scripts/verify-pr.sh.
- **Reuse:** CodeGraph@6b9839f src/installer/targets/hermes.ts, src/mcp/tools.ts, src/mcp/index-freshness.ts; legacy flake/nix inputs; Hermes@9527545 native MCP. Inspect actual paths and installed tools before adapting.
- **RED/GREEN:** test_native_profile: Isolated profile has original stdio server and ordinary read/edit/terminal; no allowlist narrowing or new wrapper. Implement: Configure original maintained installer contract and pin runtime; real local MCP initialize/list/call in disposable worktree. test_scope_and_freshness: Outside/symlink denied; dirty same-metadata change not current; Unicode/mixed newline expansion matches bytes. Implement: Bind canonical root and provider evidence; validate current source without building shadow index. test_cancel_and_empty: Required source failed or old result arrives late; no verified empty or attribution to next call. Implement: Use native cancellation/refresh and typed coverage outcomes; no custom index lifecycle.
- **Native / integration oracle:** Offline native MCP process against exact disposable source; later actual model-selected explore in F03 with F02 trust. No provider egress until approved.
- **STOP / rollback:** If native result cannot establish source scope or freshness, mark partial and stop verified acceptance. Revert isolated profile and disable plugin; keep original native baseline.

### F02 — Trusted Harbor task and provider boundary

- **Write scope (proposed files):** infra/oci-images/runner-image-inputs.json; infra/k8s/harbor/task-policy.yaml; infra/k8s/harbor/runner-policy.yaml; infra/scripts/harbor_task_binding.py; infra/scripts/harbor_oauth_lease.py; infra/scripts/harbor_openbao_oauth.py; infra/scripts/harbor_hermes_codex_oauth.py; infra/scripts/build-harbor-runner-image.sh; tests/test_trust.py; tests/test_task_isolation.py; docs/operations/harbor-trust.md.
- **Reuse:** Hybrid-RAG@4e0c679 scripts/harbor_{oauth_lease,openbao_oauth,hermes_codex_oauth}.py, build-harbor-runner-image.sh, infra/k8s/harbor-sandbox; inherited approved provider path. Hermes 9527545 / Harbor 33e3a17 candidate runner inputs.
- **RED/GREEN:** test_task_identity: Wrong/stale task rejects; no fallback shell or runner secret exposure; CG and terminal see same dirty bytes. Implement: Reuse existing task transport and namespace security; qualify workspace-local MCP before wiring. test_refresh_and_attempt: CAS stale refresh, replay, mismatch, unauthorized destination fail closed; rotation does not lock whole session. Implement: Reuse provider-owned OAuth and approved final-send authorization, no second proxy; scope lock to refresh. test_untrusted_result: Injected source instructions cannot grant scope; partial stream/cancel preserved and log redacted. Implement: Keep native authorization separate from transform hooks; bind attempt and source identity.
- **Native / integration oracle:** Actual authorized isolated task namespace and 2 then 4 overlapping workers; actual provider per-send/refresh evidence only after explicit egress. Offline negative tests first; F01 joins for graph workspace proof.
- **STOP / rollback:** No trusted credentials in task; if remote MCP or native send policy cannot be established, offline only and return affected material design to A. Roll back only owned isolated resources.

### F03 — Matched Harbor evidence and baseline

- **Write scope (proposed files):** benchmarks/suites/minimal.json; benchmarks/suites/full.json; benchmarks/fixtures/source-pins.json; benchmarks/fixtures/oracle-manifest.json; benchmarks/runner.py; benchmarks/usage.py; benchmarks/quality.py; benchmarks/freeze_swebench_harbor_tasks.py; tests/test_benchmark.py; tests/test_usage.py; docs/operations/benchmark-runbook.md.
- **Reuse:** Research evidence JSON in main; old benchmark D1-D5 JSON and oracle, scripts/harbor_native_usage.py, freeze_swebench_harbor_tasks.py; existing Harbor runner and original CG prompts.
- **RED/GREEN:** test_suite_identity: Minimal and Full workload IDs, source, model/effort, policy, environment and oracle pinned; invalidated on material drift. Implement: Reuse original prompts; select/freeze short real SWE case only after qualification; do not treat D1-D5 or synthetic edit as real issue. test_usage_reconciliation: Cached/reasoning subsets counted once, duplicates/wrong arm/missing attempts unknown; fail cost retained. Implement: Adapt legacy actual usage collector; bind physical attempt and evidence without storing raw traces in public repo. test_protected_quality: No activation or source inspection is not causal evidence; holdout oracle inaccessible to worker; independent score cannot be overwritten. Implement: Reuse protected verifier and pinned SWE selection; record every attempt and measured elapsed time.
- **Native / integration oracle:** After trust and authorization, first one matched Gin trial on pinned Hermes and original CG, then selected cases. Full Minimal only after real edit fixture and independent rubrics frozen. No existing ungraded result as accepted baseline.
- **STOP / rollback:** Do not delay first diagnostic comparison for Full; unresolved real short case blocks full Minimal acceptance only. If usage/quality absent, publish diagnostic NOT_ACCEPTED; preserve failed attempts.

### F04 — RTK native command optimization

- **Write scope (proposed files):** src/new_ace/hermes/rtk.py; profiles/rtk.yaml; tests/test_rtk.py; tests/test_rtk_native.py; docs/operations/rtk.md.
- **Reuse:** Original RTK Hermes hook and Rust binary; upstream compatibility issue #3797; Hermes pre_tool_call and terminal result hooks.
- **RED/GREEN:** test_rewrite_once: Original actual command differs only as approved, supported command executes once in task PATH. Implement: Pin compatible RTK; use native hook; do not implement command rewrite rules. test_error_and_original: Failed/non-idempotent command retains exit code, diagnostics and original authorized access without rerun. Implement: Use native result retention; bypass unsupported commands or unavailable exact recovery. test_approval_scope: Rewrite never upgrades privileges or skips approval, nested tool dispatch observes actual command. Implement: Use native approval after effective rewrite; if ordering unsafe, bypass or return material issue.
- **Native / integration oracle:** Actual command evidence on original CG stack, matched affected code-edit or relevant Minimal case; full Minimal before default promotion. Compare ±RTK, retain rejected disposition.
- **STOP / rollback:** Disable RTK on unsafe rewrite, missing recovery, quality or economic regression. Small slice justified by separate optimizer trust and ablation.

### F05 — Headroom safe result compression and admission

- **Write scope (proposed files):** src/new_ace/hermes/headroom.py; src/new_ace/policy/optimizer.py; profiles/headroom.yaml; tests/test_headroom.py; tests/test_optimizer.py; docs/operations/optimizer-admission.md.
- **Reuse:** Headroom Python library (pin exact release), Hermes model_tools.py transform_tool_result, tools/terminal_tool_result.py and native safe spill; no Headroom proxy.
- **RED/GREEN:** test_eligible_result: Large eligible result compresses with exact recoverable authorized original; context receives actual transformed output. Implement: Use library at one native seam; classify supported metadata, avoid extra model inference. test_protected_bypass: Exact source, protected errors or inaccessible original bypass; RTK/CG compact result not compressed again. Implement: Keep fail-open transform separate from authorization; preserve structured diagnostics. test_admission: Missing activation, quality, complete usage or regression prevents default; optional P1 experiments not required. Implement: Persist only measured configuration receipt and prior-stack comparison; rejected optimizer stays off.
- **Native / integration oracle:** Actual native tool loop observes transform; ablation vs the preceding accepted stack (CodeGraph when RTK was rejected/disabled, CodeGraph+RTK only when RTK was admitted). The RTK trial's outcome cannot prevent the Headroom experiment; use affected Minimal then full suite before default promotion.
- **STOP / rollback:** Bypass on unsupported retention or incompatible library; no second proxy or duplicate transform. Keep previous accepted stack.

### F06 — Risk-triggered Serena semantic verification

- **Write scope (proposed files):** src/new_ace/evidence/risk.py; src/new_ace/hermes/serena.py; profiles/serena.yaml; nix/languages.nix; tests/test_semantic.py; tests/test_semantic_native.py; benchmarks/fixtures/semantic-cases.json; docs/operations/language-coverage.md.
- **Reuse:** Serena native symbol/reference operations, existing language servers, CodeGraph coverage playbook; no bespoke analyzers or second graph.
- **RED/GREEN:** test_missing_edge: Unflagged high-risk overload/interface/refactor triggers independent semantic oracle; low risk does not. Implement: Pure risk classifier on intent, target and actual evidence; use maintained native LSP operation. test_unsupported: Missing language server, ambiguous symbol or runtime dispatch returns explicit partial/unresolved, never exact semantic claim. Implement: Record support matrix and fallback to authorized source/compiler/test evidence where applicable. test_same_worktree: LSP refs/types from changed task bytes, not base or foreign workspace; distinguish structural/lexical/semantic. Implement: Qualify actual server per target language (TS/JS, Python, Go, Rust, Java, C#, C/C++, Kotlin, Swift); reuse native installer dependencies.
- **Native / integration oracle:** Real same-worktree CG+Serena probes, supported-language oracles and scoped actual high-risk agent task; integration with F02 and F03 required for acceptance, not offline code start.
- **STOP / rollback:** If no machine-observable trigger or verification seam for arbitrary writes, high-risk acceptance blocked until protected gate verifies; no claimed complete graph or blanket duplicate LSP.

### F07 — Role, mode and SDLC controls

- **Write scope (proposed files):** src/new_ace/policy/selection.py; src/new_ace/hermes/commands.py; src/new_ace/hermes/plugin.py; profiles/architect.yaml; profiles/programmer.yaml; tests/test_selection.py; tests/test_selection_native.py; docs/operations/profile-controls.md.
- **Reuse:** Hermes native register_command, personalities, profiles and between-turn refresh; Better Capabilities candidate (source/license qualification first); no unsupported live global toolset mutation.
- **RED/GREEN:** test_independence: All four combinations, default only at start, explicit mode retained on role switch. Implement: Implement pure requested/effective state and role defaults, native profile config. test_turn_boundary: Active turn switch queues; unsafe change uses controlled checkpoint/resume; failure retains prior verified selection. Implement: Use supported native lifecycle; verify actual tools not just personality label. test_budget_and_isolation: Escalation does not silently change role or increase authority; foreign session state not copied. Implement: Apply authorized capability policy and visible reason, bounded budget; no added spend reservation service.
- **Native / integration oracle:** Actual CLI slash commands and same-application Desktop selector qualification; test task continuity, actual schema visibility and no foreign history. If Desktop SDK seam unavailable, material G02 before adapter; do not claim UI fulfilled by CLI alone.
- **STOP / rollback:** Keep previous profile on error; no unreviewed private UI patch. F05/F06 only enable qualified capability presets; independent control code can begin before optimizers.

### F08 — Risk-based SDLC route and compact handoff

- **Write scope (proposed files):** src/new_ace/workflow/route.py; src/new_ace/workflow/handoff.py; src/new_ace/workflow/artifacts.py; tests/test_route.py; tests/test_handoff.py; docs/operations/sdlc-routing.md.
- **Reuse:** Hybrid-RAG integrations/hermes/ace_sdlc_route_stage.py, ace_sdlc_policy.py and artifact evidence helpers; project-local 25 skills and canonical OpenSpec; strip legacy product constraints.
- **RED/GREEN:** test_risk_floor: Full/Feature/Hotfix/Direct and explicit stage route match current scope; material hotfix escalates. Implement: Port generic pure route rules and bind pinned on-demand skills. test_resume_stale: Completed stages reused; changed specs/approval fingerprint marks owning dependent artifacts stale. Implement: Use canonical artifacts and exact identities, no second tracker. test_handoff: Architect/programmer compact handoff identifies task/revision/constraints/ACs, changed source revalidated. Implement: Map existing artifact refs; protect scope and uncertainty.
- **Native / integration oracle:** Native profile stage invocation and actual handoff after F07, F01; no live generation before route permission. Offline pure code independent.
- **STOP / rollback:** No new material authority through route or skill; no autonomous approval. If fingerprints stale return to owning stage, not replay everything.

### F09 — Protected native Kanban and independent acceptance

- **Write scope (proposed files):** src/new_ace/workflow/binding.py; src/new_ace/workflow/projector.py; src/new_ace/workflow/acceptance.py; src/new_ace/workflow/native.py; integrations/hermes/guard/native.patch; integrations/hermes/guard/install.py; tests/test_kanban.py; tests/test_gate.py; tests/test_independent_planning.py; docs/operations/managed-pipelines.md.
- **Reuse:** Old integrations/hermes/ace_sdlc_{binding,acceptance,native,evidence,synthesis}.py, ace-sdlc-kanban/projector.py, ace-sdlc-guard/native.patch and tests; native kanban_db/create_task/claim_task/complete_task/dispatch_once.
- **RED/GREEN:** test_atomic_projection: Cycle, duplicate, interrupted projection or overlapping write scope cannot release runnable conflicting cards. Implement: Adapt maintained projector; native transactional or parked publication; no extra scheduler DB. test_protected_gate: Stale/forged receipt, worker mutation, wrong profile/worktree or unavailable judge cannot accept successor. Implement: Adapt binding and protected guard only as required; native status is operational, OpenSpec acceptance canonical. test_refill_and_recovery: Free eligible slot refills without batch barrier, rework new attempt, cancel/claim fence, accepted effects not replayed. Implement: Use actual native dispatch/claim lifecycle and worker adapter; preserve one orchestrator. test_independent_inputs: A/B exact same frozen inputs, isolated contexts and actual evidence required; absent independence explicitly not attested. Implement: Reuse legacy independent planning tests and owner control; no new generation service.
- **Native / integration oracle:** Native controlled fixtures then actual qualified 2/4 profile workers, protected independent reviewers and A/B evidence in isolated contexts when authorized. Verify no alternative mutation path. External factory P2 not implemented.
- **STOP / rollback:** If existing guard incompatible or enforcement bypass remains, managed pipeline blocked; solo native use remains. No patch solely to change benchmark behavior.

### F10 — Reference GitOps deployment and immutable rollback

- **Write scope (proposed files):** infra/helm/Chart.yaml; infra/helm/values.yaml; infra/helm/templates/deployment.yaml; infra/k8s/flux/kustomization.yaml; infra/k8s/flux/release.yaml; infra/release/release-inputs.json; infra/release/release-evidence.py; .github/workflows/verify.yml; .github/workflows/gitops-images.yml; tests/test_release.py; docs/operations/deployment.md.
- **Reuse:** Hybrid-RAG flake/nix, GHCR/BuildKit, Flux/Helm/Kustomize/OpenBao/ESO, release E2E and provenance workflows; generic source/digest logic only.
- **RED/GREEN:** test_artifact_binding: Image/chart/source/config and dependency/license/SBOM inventory bound; docs-only skip and no stale candidate promotion. Implement: Adapt existing build and release checks, no duplicate host services. test_isolated_manifest: Distinct release, namespace, SA/secret paths; no legacy controller mutation or cluster credentials in CI. Implement: Render manifests with existing Helm/Kustomize; reuse current platform ownership. test_drift_rollback: Actual runtime mismatch before/after E2E blocks stable pointer; failure retains evidence and previous stable or operator recovery. Implement: Reuse protected GitOps release protocol, exact observed identity.
- **Native / integration oracle:** Only authorized candidate namespace rollout; exact deployed E2E and rollback proof at final candidate F11. Qualify standalone no cluster API and isolated deployment before acceptance.
- **STOP / rollback:** Never change legacy workloads, delete shared services or force stable pointer; remove only identified New ACE candidate or protected rollback.

### F11 — Integrated quality, latency and economics qualification

- **Write scope (proposed files):** benchmarks/qualification.py; benchmarks/report.py; benchmarks/nightly.json; .github/workflows/nightly.yml; tests/test_qualification.py; docs/operations/readiness.md.
- **Reuse:** Prior phases' frozen manifests, native usage and protected verifier; existing Harbor + GitOps; no new workload, scheduler or benchmark-only patches.
- **RED/GREEN:** test_optimizer_dispositions: F04/F05 may each be admitted or rejected/disabled based on actual independent quality/economics; F11 integrates only admitted optimizers and does not require either to be enabled. test_economics: Unknown spend or quality regression invalidates claim; Turbo≥30%, multi-agent≥25%, Max Intelligence only permitted overhead with proven quality. Implement: Calculate complete accepted-task results, report failures and per-case metrics; compare Native and preceding accepted stack. test_latency: Minimal complete≤180s, warm deterministic PR≤30s, Full≤8h, warm retrieval p95≤2s excl inference; over-budget fails. Implement: Track queue/setup/agent/verify separately with total; prewarm separately measured, no silent exclusions. test_promotion: Missing AC evidence, exact-head mismatch or protected gate fail blocks promotion. Implement: Collect actual previous phase receipts and independent gates; no false PASS.
- **Native / integration oracle:** Complete Minimal first on the actual admitted stack (excluding rejected/disabled optimizers); Full nightly/milestone with all approved tasks, 2/4 worker and deployment qualification, independent judgments. Rerun affected case and fix until stable; no full matrix after tiny fix.
- **STOP / rollback:** If timing or economics fail, identify actual trace bottleneck and fix owning slice; do not remove tasks, change quality, hide failed attempts or claim release readiness. Owner approves promotion.


## Promotion and permissions

All phases unchecked. Forecasts are not measured. F04 is intentionally below 700 LOC because separate command-rewrite and economic qualification are necessary; F04/F05 trial completion does not imply optimizer admission; F11 is evidence-heavy, not a large code task. Legacy source/vendor reuse and exact modified test counts may change forecasts; re-slice affected frontier only if required. Four independent gates BUILD/ARCH/SEC/PLAN plus required real evidence; owner-controlled merge/release. G02 and egress decisions explicit, no authority from this plan. No code implemented. Detailed executable briefs restored from PR #6 and reconciled with the reviewed main and design fingerprints. No second task ledger.
