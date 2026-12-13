# New ACE — Non-functional PRD

**Stage S / Requirements · 2026-12-13 · Owner decisions Q1–Q9 and infrastructure/UI clarification**

Status: synthesized owner-agreed requirements for review; further non-functional choices below remain proposed. Actual compliance is not yet demonstrated. Companion: [Functional PRD](PRD-functional.md).

## NFR-01 — Token economics

Compare complete accepted tasks against strong, unmodified Native Hermes. Keep exact model, reasoning effort, task, source revision, permissions and native tools matched except the treatment being evaluated. Measure the complete workflow, not only tool output.

| Metric | MVP threshold | Target |
| --- | --- | --- |
| Turbo token savings vs Native | ≥30% | ≥60% |
| Max Intelligence token overhead vs Native | ≤20% overhead only with demonstrated quality improvement; otherwise no overhead | No overhead |
| Whole multi-agent workflow savings vs Native equivalent | ≥25% | ≥50% |
| Task quality | Not worse than Native | Better than Native |

Long-term hypothesis: 5× fewer tokens (80% savings), not MVP requirement. Proposed aggregation interpretation: evaluate matched fixed suite with total token usage across tasks/accepted outcomes, also report per-task savings and acceptance rates; don't conceal a bad task behind weighted aggregate. Architecture/verification specifies exact estimators, tolerance and uncertainty handling before claims. No guarantee that each individual task achieves the target. For whole workflow include planning, programming, review, handoffs, failed attempts, auxiliary inference and retries. For Max Intelligence improved quality must be independently measured, not declared by the producing model.

Report total actual provider input (including cached reads and cache creation as applicable) + output (reasoning where included, without double counting); separate cached/uncached, auxiliary, physical retries, timeouts, latency, cost and completeness. Unknown usage is UNKNOWN, not zero. For task-level economics include failed attempts in spent tokens; normalize by independently accepted outcomes; zero accepted outcomes means no valid savings claim. Report failures separately and preserve all attempts. No selection of best retry or omission of model traffic.

## NFR-02 — Two benchmark scopes

| Scope | Fixed workloads | Frequency and purpose |
| --- | --- | --- |
| Minimal | Gin, Excalidraw, OkHttp original CodeGraph prompts; one fixed short real code-change fixture | After coherent changes, complete suite before accepting stable configuration; subset for focused fix/diagnosis |
| Full | All seven CodeGraph tasks (Gin, Excalidraw, Tokio, OkHttp, Alamofire, Django, VS Code); D1–D5; fixed SWE-bench Verified sample; semantic and multi-agent cases; runtime/index/isolation/resource checks | Nightly/occasional, milestone and release qualification, material architecture changes |

Minimal selection is based on observed single-run results, not cherry-picking only favorable cases. Prior runs on GPT-6 Luna medium/Hermes (all ungraded):

| Task | Native tokens | CodeGraph tokens | Savings | Completed run duration Native / CG |
| --- | ---: | ---: | ---: | --- |
| Gin | 25629 | 18616 | 27.4% | 1:24 / 1:59 |
| Excalidraw | 91493 | 40375 | 55.9% | 3:01 / 2:44 |
| OkHttp | 14479 | 37928 | -162.0% | 2:30 / 2:44 |
| Total | 131601 | 96919 | 26.4% | Not additive wall time |

Gin is light-load overhead control; Excalidraw exercises larger TS dependency discovery and repeated reads; OkHttp is a negative control where CodeGraph had overspend. Tokio baseline had zero source-tool calls and CodeGraph first attempt timed out; keep it in Full and distinguish retries. Previous results are diagnostic, not independent correctness proof or guaranteed run times. Source evidence: existing Harbor matrix status and retry artifacts from 2026-12-13, retained in the benchmark environment; do not publish raw sensitive traces. The short code-change fixture, exact revisions, timeout and repeat policy are selected and pinned during architecture/plan from already available fixtures, based on actual runtime and quality; no fabricated case selection. Full repeat counts and resource cap should be measured and chosen to fit nightly scheduling, with four matched repeats a proposed milestone starting point, not a confirmed budget.

## NFR-03 — Fair measurement and correctness

Reuse Harbor and existing benchmark tasks, avoid test-only agent patches. Compare Native vs bare original CodeGraph vs candidate, and where useful legacy ACE under identical conditions. For each optimization compare immediately preceding accepted stack with/without the new component, measuring actual activation (including nested tool calls). Freeze provider/model/effort, Hermes and tool revision, source Git/tree, prompt, permissions, environment, cache policy, timeouts, configuration and images. Native retains Read/Grep/search/file/terminal and normal delegation. Distinguish original unmodified prompts from separately identified source-grounded variants. Prior-knowledge answers without source inspection must not be called verified code investigation.

Independent source-backed rubric for explanation tasks; real behavior tests and patch correctness for code-change tasks; exact symbol/reference oracles for semantic verification; workflow acceptance for multi-agent runs. Do not equate complete job status with accepted answer. Report pass rate, quality, latency, per-task regression, total/accepted tokens, median and spread for repeated trials. If missing evidence, low-quality, missing activation or timeout, label the limitation and don't promote based on it. Do not run full expensive matrix after each small fix; use actual traces, narrow regression tests and affected Minimal case, then complete Minimal.

## NFR-04 — Efficiency and latency

Aim for low fixed schema/instruction overhead, bounded context, on-demand skills and optional tools, no compulsory duplicate searches, no unmeasured stack of compression. Preserve exact authorized expansion of original outputs. Measure model rounds, repeated reads, tool bytes, cold/warm indexing and inference, queue wait, actual elapsed time, memory, CPU and throughput. Short iteration suite should be representative and practically repeatable; establish quantitative time/resource budgets from measured host performance during A/P, not fabricated SLA. Report original timeouts and retry conditions. Bound retries, cancellation and errors, and do not bypass auth/gateway controls to parallelize.

## NFR-05 — Regression and release gate

Quality first, actual end-to-end capability, then economics. Acceptance requires independently passed applicable rubric/tests and actual recorded usage, matching treatment evidence, scoped BUILD/ARCH/SEC/PLAN gates and exact tested commit. Stop/revert default adoption when optimization causes unacceptable quality or economics regression; diagnose from real traces and rerun affected cases. Compare to Native and preceding accepted configuration; do not mask overspend. Promotion/release separately controlled by owner. CI, static docs and mocks are not production proof.

## NFR-06 — Language and platform compatibility

Target matrix: TypeScript/JavaScript, Python, Go, Rust, Java, C#, C/C++, Kotlin, Swift. Use existing CodeGraph/Serena/LSP support, no bespoke language parser/LS. This is a target compatibility matrix, not a claim that each combination already works. Qualify actual parsing, symbol/definition/reference behavior and setup per language; distinguish unsupported features and missing dependencies. Linux is primary MVP platform; WSL2 supported. Nix/Flakes and Kubernetes/k3s are the required reference development/deployment platform, per subsequent owner clarification. Standalone core execution remains a requirement for narrow local work and deterministic tests; it does not replace reference-cluster acceptance. Native Windows/macOS qualification later. Prewarm supported language dependencies where appropriate without downloading unknown tools during benchmark.

## NFR-07 — Source fidelity and semantic safety

Exact current workspace/source bytes outrank derived graph and documents. Bind evidence to repository/worktree/revision or content digest, path/range, mechanism, freshness and uncertainty. Unknown edges are not complete; verify high-risk operations against applicable real LSP/compiler/test oracles even when graph emits no warning. Dynamic reflection/DI behavior may need runtime evidence; do not promise exhaustive static coverage. Revalidate changed source; preserve explicit partial/stale/failed/unsupported/denied statuses, lossless authorized expansion and original exit/error evidence. No silent truncation misrepresented as completeness.

## NFR-08 — Security and provider independence

Default local indexing, least privilege and workspace/path isolation. Separate model egress/data-class/destination permission from local read permission. Protect credentials, private source, histories and raw receipts; do not embed secrets in repository or public reports. Preserve approved native provider route, auth ownership, final-send checks and data policy; no fallback to different model, billing identity or protocol without authorization. Bifröst is optional for New ACE core, but old ACE ADR and existing route remain unchanged. Direct route requires separate authorization and verification. Debugger and telemetry access are opt-in, scoped, safe and bounded.

## NFR-09 — Concurrency, lifecycle and portability

Support parallel isolated workers from the outset; verify isolation of writable worktrees, profile memory/session state and indices. Share immutable verified revision-scoped artifacts only when safe, with provider-native lifecycle first. Support bounded cancellation, retry, task/run identity, explicit handoff and recovery without double execution. Avoid custom global locks and duplicated schedulers; measure actual concurrency rather than assuming it. Profile role and mode switching must preserve active task and effective capability state, apply safely at a turn boundary, be observable and not leak another profile's credentials/history. If live capability update is not supported, a controlled checkpoint/resume within one application is acceptable; exact mechanism pending A.

## NFR-10 — Maintainability, modularity and process

Prefer pinned upstream implementations, native Hermes Skills/Profiles/Kanban and standard adapters, retaining licenses. Separate core from runtime adapters, model route, factory, optional diagnostics, future documents/memory. Standalone core does not depend on Kubernetes APIs, Bifröst, Grafana or external databases; the reference deployment and Harbor workload execution use Nix and Kubernetes/k3s. No shadow implementation, custom parser/proxy or new service absent measured reason and G02. Use single canonical PRD/ADR/OpenSpec and tasks ledger; separate operational orchestration state. All repository-maintained prose English. Preserve approved stage entry/resume, risk-based routing, actual review evidence, isolated PRs and owner merge control. No global installation of all skill prompts. Verify exact upstream version, security and compatibility before default use.

## NFR-11 — Reproducible infrastructure and inherited platform

Owner clarification: use Nix and Kubernetes as in Hybrid-RAG. Pin Nix flakes/toolchains, runtime and upstream source identities; use an isolated New ACE deployment and benchmarks. Existing cluster/platform ownership, credentials, legacy workload releases and policies must remain intact. Adopt applicable maintained infrastructure rather than install a second competing stack. No cluster operations or secret provisioning are authorized by this requirements document.

The following is a **proposed reuse inventory**, not a claim that files have already been ported or all components are qualified. Source reviewed at Hybrid-RAG commit `4e0c679771435643697cbdcf24d8e20f60dc4df1`.

| Component | Source seam in Hybrid-RAG | New ACE reuse and qualification |
| --- | --- | --- |
| Nix / pinned host toolchain | flake.nix, flake.lock, nix/local-environment.nix, docs/operations/local-ubuntu-nix.md | Reuse lock inputs and generic tooling; remove CBM, Bifröst and memory-specific build/runtime coupling. Do not copy entire legacy flake unchanged. |
| k3s / containerd | Nix systemd service and local-k3s deployment | Reuse existing approved cluster, distinct namespaces, service accounts, PVCs and release ownership; no competing host k3s service. |
| OCI build | Native BuildKit, pinned base images, infra/k8s/harbor-sandbox/buildkit-* | Reuse trusted build path and digest/provenance checks; no Docker Engine or Podman host dependency. |
| Deployment | infra/k8s/flux, docs/operations/gitops-deployment.md | Reuse Flux pull-based GitOps, Helm and Kustomize patterns; one reconciliation owner per resource; New ACE-specific release identity, source and secrets. |
| Secrets | Host OpenBao/Nix systemd + ESO, existing scoped stores | Reuse service, not existing privileged tokens or secret files. Separate least-privilege paths/roles; never store secrets in Nix store, Git or task sandbox. |
| Registry / CI | GHCR, .github/workflows/ace-gitops-images.yml and scoped checks | Adapt image publication, immutable digest promotion, exact-head verification; repository-scoped GitHub App/permissions, no cluster credentials in CI. Owner merge control. |
| Harbor | infra/k8s/harbor-sandbox, scripts/build-harbor-runner-image.sh, scripts/harbor_native_usage.py | Reuse pinned Kubernetes runner, task images, isolation and measurement/evidence patterns; strip CBM-specific activation, qualify CodeGraph and New ACE actual runtime. |
| Worktrees | scripts/git-worktree-lifecycle.mjs, docs/operations/riftri-worktrees.md | Reuse ordinary Git worktree lifecycle; Riftri CoW is a candidate with recorded legacy compatibility limitations, not assumed ready. Preserve hardened Git settings. |
| Dependencies | nix/pnpm.nix, docs/operations/pnpm-worktrees.md | If Node/TS is needed, reuse pinned pnpm/shared content store with lockfile and trust boundaries. If Python components are needed use pinned uv/lock; no shared writable environment across untrusted tasks. |
| SDLC and CI checks | scripts/sdlc-preflight.mjs, scripts/ace-phase-plan-check.mjs, scripts/run-affected-tests.mjs, .github/workflows/ace-openspec.yml | Port generic logic and relevant tests after checking dependencies; remove hard-coded old phase IDs, domains and provider assumptions. Affected checks in edit/PR loop, full deterministic/provider verification on scheduled/explicit qualification. |
| Runtime provenance | scripts/generate-runtime-provenance.mjs, release preflight | Reuse source/digest/config/evidence binding principles; generate manifest for actual selected runtime, not old npm-specific proof. |

References: [Nix runbook](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/local-ubuntu-nix.md), [GitOps](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/gitops-deployment.md), [Harbor candidate](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/harbor-kubernetes-candidate.md), [Riftri](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/riftri-worktrees.md), [pnpm](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/pnpm-worktrees.md), [testing strategy](https://github.com/chris-madsen/Hybrid-RAG/blob/4e0c679771435643697cbdcf24d8e20f60dc4df1/docs/operations/testing-strategy.md).

## Additional non-functional decision frontier (pending owner)

- Q10 implementation stack: native Hermes Python plugin/hooks as first candidate, use upstream CodeGraph/Serena/RTK/Headroom directly, no default separate TypeScript+Effect service just for orchestration. Retain TypeScript+Effect and pnpm for a justified independent module, TypeSpec for selected public versioned contracts only. Select the smallest complete architecture with Functional DDD/DbC at real domain seams. Confirm whether an independent TS/Effect core is required.
- Q11 platform reuse: use the existing Nix/k3s/containerd/BuildKit/Flux/Helm/OpenBao/ESO infrastructure and adapt its generic CI, artifact, worktree and Harbor tooling, with isolated New ACE namespaces/releases/secrets. No new cluster, duplicate secret service or changes to legacy ACE by default. Keep local standalone core execution for tests and simple use. Confirm scope of infrastructure and rollout ownership.
- Q12 operational budgets: propose initial targets, not verified SLA: Minimal matched matrix ≤15 minutes wall clock on current 8-core/31 GiB host when resources and provider allow; ordinary PR deterministic checks ≤5 minutes; Full fits a nightly window (proposed ≤8 hours); warm context retrieval p95 ≤2 seconds for representative repos excluding inference; measure cold index separately, report p50/p95/peak resource use, and qualify concurrent workers initially at 2 then 4 without starvation/OOM. Pin exact workloads and distinguish queue/provider delays; final thresholds after baseline measurements. No artificial token/result truncation or weakened isolation to meet budgets.

## Open verification decisions

Architecture and executable planning will pin exact Minimal code-change case, Full SWE sample, quality rubrics, runtime budget/repeat policy, specific supported upstream versions, profile/preset switching seam, and artifact/usage interfaces. These are engineering choices within approved requirements; unresolved material tradeoffs go to G02. No automatic decision that an upstream plugin is fully compatible. Product quality and token thresholds above are agreed; aggregation details and operational time/resource budgets are proposed until specified and independently reviewed.
