# context-optimization

## Purpose

Reduce command and context costs while preserving evidence, correctness and recoverable original results.

## ADDED Requirements

### Requirement: AC-005 — Command optimization

RTK SHALL optimize supported commands while preserving meaningful original output, errors, exit status and authorized expansion. (Trace: FR-03; NFR-04,07)

#### Scenario: Supported command
- **WHEN** a supported command is executed with RTK enabled
- **THEN** the trace proves actual optimization and the result preserves its observable command outcome

#### Scenario: Failed command
- **WHEN** a command fails with important diagnostics
- **THEN** the failure status and diagnostic evidence remain recoverable without a false success

### Requirement: AC-006 — Context compression

Headroom SHALL optimize applicable context or result surfaces without redundant compression or loss of required exact-source and diagnostic evidence. (Trace: FR-04; NFR-04,07)

#### Scenario: Large result
- **WHEN** an eligible large result is processed
- **THEN** the observed optimization preserves necessary information and authorized original expansion

#### Scenario: Protected evidence
- **WHEN** a result contains exact source, test failure or security-relevant details
- **THEN** the required evidence is preserved or compression is bypassed with an observable reason

### Requirement: AC-007 — Measured optimizer admission

Default profiles SHALL admit only optimizations that have passed independent quality and incremental economics checks against the preceding accepted configuration. (Trace: FR-03,04,15; NFR-01,03,05,10)

#### Scenario: Incremental benefit
- **WHEN** a candidate optimizer is evaluated
- **THEN** actual activation, total usage and quality are compared with the same preceding stack without that optimizer

#### Scenario: Regression
- **WHEN** a candidate worsens required quality or economics
- **THEN** it is excluded from default profiles or reverted until verified

#### Scenario: Deferred experiments
- **WHEN** P1 Ponytail, Caveman, SWE-Pruner, TokenEconomizer or FastContext is later qualified
- **THEN** each is evaluated separately including all auxiliary inference; its inclusion is not a foundation acceptance prerequisite
