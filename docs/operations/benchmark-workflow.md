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
