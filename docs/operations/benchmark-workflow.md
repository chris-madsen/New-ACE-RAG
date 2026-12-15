# Benchmark and regression workflow

Status: planned execution policy, not a working runbook or measured compliance. Normative workload composition, timing and economics live in [NFR-01–05 and NFR-12](../product/PRD-nonfunctional.md) and [benchmark-evidence](../../openspec/changes/new-ace-foundation/specs/benchmark-evidence/spec.md). There are exactly two persistent suites, Minimal and Full. A focused rerun is a subset, not a third suite.

Use the existing Harbor Kubernetes path, prebuilt immutable task/runner images and pinned source/index inputs. Preserve the approved model route. Reuse an independently accepted matched reference only with explicit matching identity and invalidation on changed inputs. Count actual calls, including nested tools, auxiliary inference and failed attempts. Do not contaminate the Native arm with candidate tools or disable ordinary native capabilities.

```text
Implement smallest complete change
  -> affected deterministic checks and actual activation preflight
  -> affected Minimal case and independent quality check
  -> diagnose regressions from real traces
  -> fix and repeat affected checks
  -> complete Minimal before accepting a stable candidate
  -> Full nightly/milestone and exact-head review
  -> owner-controlled promotion / next phase
```

Profile model rounds, repeated reads, schema/result bytes, index setup, actual usage and resource pressure. Record preparation, inference, queue and verification separately alongside total elapsed time. Reject unmeasured optimization, false quality acceptance or missing activation. No hard-coded expected answer in treatment prompts. Freeze independent held-out cases inside Full before qualification; do not tune against hidden expected patches or acceptance tests. No provider/auth changes merely to accelerate a benchmark. Exact commands and fixtures follow A/P/X; do not invent commands or mark them executed here.

Use at least two fresh independent repetitions per compared model and configuration before attributing a token change to the integration. Record every attempt, including invalid or incomplete evidence, and report the individual totals, range and pooled matched savings. Compare task/source/runner identity, actual system and tool-schema hashes, input fingerprints and observed request controls; a request correlation ID is not a content fingerprint. Missing controls or unfinished requests are not proof of deterministic inference. Never select only the cheapest repetition. Two runs are a diagnostic minimum, not a statistical qualification.

## Source-grounded explanation diagnostics

Keep semantic review separate from artifact integrity. Review the final native answer against the pinned source and caller control flow, not merely the cited symbols or a successful job. For Gin, a middleware returning without an inner `Next()` does not stop the enclosing loop; the pinned `TestMiddlewareGeneralCase` confirms this. `Abort()` prevents pending handlers, not the current handler. Reject an answer contradicting either behavior. Bind the independent verdict to the final answer hash. An unreviewed or rejected pair cannot establish accepted-task savings.

The [control-flow evidence](../research/evidence/new-ace-gin-control-flow-2026-12-14.json) retains the diagnostic receipts separately from operational guidance. Retain CodeGraph’s original discovery and continuation guidance and its native adaptive sizing. Keep native file and search tools available without treatment-only instructions that steer the model away from CodeGraph. Do not rewrite CodeGraph results or impose additional context caps for token savings. Compare identical task and system instructions with only the declared native tool integration changed.

Use the pinned CodeGraph installer's native Hermes MCP settings (`timeout: 120`, `connect_timeout: 60`, `enabled: true`) with the task-bound stdio transport. Do not copy MCP initialize text into `agent.environment_hint`; the original Hermes installer does not do so. Require a complete index and successful native `codegraph status --strict --json .` before inference. This is a readiness and integration contract, not evidence of stable token savings.
