# benchmark-evidence

## Purpose

Measure total accepted-task quality, token economics and latency using reproducible native reference comparisons.

## ADDED Requirements

### Requirement: AC-018 — Fixed Minimal and Full scopes

Exactly two persistent suites SHALL exist: Minimal and Full, with pinned fixtures, matching conditions and retained evidence. (Trace: FR-12; NFR-02,03,12)

#### Scenario: Minimal
- **WHEN** the complete iteration suite runs
- **THEN** it contains unchanged Gin, Excalidraw, OkHttp prompts and one fixed short real code-change fixture, with scoped reruns available for diagnosis

#### Scenario: Full
- **WHEN** nightly or milestone verification runs
- **THEN** it covers all seven original tasks, D1–D5, fixed SWE-bench Verified sample, semantic, multi-agent and infrastructure cases

#### Scenario: Comparison
- **WHEN** a treatment is tested
- **THEN** Native retains normal tools and matching prompt, revision, model/effort, policy and environment; bare CodeGraph and preceding stack comparisons are recorded where relevant

#### Scenario: Stored baseline
- **WHEN** a prior accepted reference is reused
- **THEN** its identity, matching inputs and age are explicit; material changes invalidate it and Full refreshes it periodically

### Requirement: AC-019 — Complete usage accounting

Economics SHALL count actual complete model traffic, including auxiliary models, cached input, output, failures and physical retries without double counting. (Trace: FR-12,15; NFR-01,03)

#### Scenario: Successful and failed attempts
- **WHEN** a workflow includes cached reads, reasoning where reported, subagents and retries
- **THEN** all actual usage is attributed, failed work is retained and total tokens per accepted task plus per-task metrics and pass rate are reported

#### Scenario: Missing receipts
- **WHEN** usage is unavailable or no task is accepted
- **THEN** the result is UNKNOWN or invalid for savings, not zero or a success

#### Scenario: Repeated runs
- **WHEN** a qualification repeats matched arms
- **THEN** median, spread, failures, latency and all attempts are reported without best-run selection

### Requirement: AC-020 — Quality and economics acceptance

MVP Turbo SHALL save at least 30% versus Native; Max Intelligence SHALL have no overhead unless independently better quality justifies at most 20%; full multi-agent workflow SHALL save at least 25%, all at no worse quality. (Trace: FR-12; NFR-01,03,05)

#### Scenario: Accepted quality
- **WHEN** independent source/behavior oracles evaluate matched tasks
- **THEN** quality is not worse than Native and savings are computed for accepted outcomes including failed-attempt spend

#### Scenario: Targets
- **WHEN** a later target milestone is evaluated
- **THEN** report progress toward Turbo 60%, multi-agent 50%, Max Intelligence no overhead, and long-term 80% savings without treating the latter as MVP

#### Scenario: Ungraded or regression
- **WHEN** activation or independent quality evidence is missing, or a regression is detected
- **THEN** the run is not promoted; prior accepted stack and Native comparison remain visible

### Requirement: AC-021 — Iteration latency budget

Complete Minimal SHALL fit 180 seconds wall clock, normal warm affected deterministic PR verification SHALL fit 30 seconds, Full SHALL fit an eight-hour nightly window, and warm retrieval p95 SHALL be at most two seconds excluding inference. (Trace: FR-12; NFR-04,12)

#### Scenario: Measured Minimal
- **WHEN** the complete agreed Minimal candidate invocation and acceptance checks execute
- **THEN** elapsed time is at most 180 seconds, with preparation, queue, provider and verification timing separately reported

#### Scenario: PR verification
- **WHEN** normal warm affected deterministic checks run
- **THEN** all relevant checks finish within 30 seconds; dependency installation and hosted queue are reported separately

#### Scenario: Full and retrieval
- **WHEN** Full and representative warm retrieval are measured
- **THEN** Full fits the nightly window and retrieval p95 meets two seconds; cold indexing is measured separately

#### Scenario: Budget missed
- **WHEN** an agreed test cannot finish within the target
- **THEN** the budget failure and blocker are recorded; tests, quality and permissions are not silently weakened or timeouts treated as success

### Requirement: AC-022 — Reproducible benchmark evidence

Benchmark evidence SHALL bind exact source, runtime, configuration, dependency and OCI identities to actual agent calls and independent verdicts. (Trace: FR-12,13; NFR-03,04,05,11)

#### Scenario: Run completion
- **WHEN** Harbor produces an execution receipt
- **THEN** the receipt includes matched input identities, actual activation including nested calls, usage, quality, wall time, memory/CPU and failure status

#### Scenario: No source inspection
- **WHEN** an original question is answered from prior knowledge without repository tools
- **THEN** the run remains distinguished from independently verified source investigation

#### Scenario: Evidence publication
- **WHEN** a report is published
- **THEN** only approved redacted aggregates are exposed; raw sensitive traces stay protected

### Requirement: AC-034 — Protected holdout and causal evidence

Evaluation SHALL distinguish tuning from frozen held-out acceptance and actual model-visible treatment effects from configuration-only differences, with protected tests and complete reconciled resource and usage evidence. (Trace: FR-12,15; NFR-01,02,03,05)

#### Scenario: Holdout qualification
- **WHEN** a savings claim is evaluated on Full
- **THEN** fixed held-out task and oracle identities are frozen before qualification and expected patches and hidden tests are inaccessible to implementation workers

#### Scenario: No activation
- **WHEN** candidate tokens are lower but the relevant treatment was not observed
- **THEN** the observed difference is reported without causal attribution to that component

#### Scenario: Invalid receipt
- **WHEN** usage records are duplicate, cumulative, wrong-arm/model/attempt or incomplete
- **THEN** reconciliation rejects double counting and marks unresolved usage unknown rather than certifying an invalid result

#### Scenario: Cost and resources
- **WHEN** a matched workload is evaluated
- **THEN** report tokens and billed usage where available, auxiliary and infrastructure costs where applicable, disk/CPU/RAM and elapsed time, independently accepted outcomes and false acceptance

#### Scenario: Unsupported model selection
- **WHEN** a requested exact supported model or reasoning configuration cannot be supplied
- **THEN** the run is blocked or labelled unsupported rather than silently normalized
