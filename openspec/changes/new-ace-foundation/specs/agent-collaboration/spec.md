# agent-collaboration

## Purpose

Coordinate isolated role workers and compact handoffs without making ACE an additional task scheduler.

## ADDED Requirements

### Requirement: AC-014 — Verified compact handoff

A handoff SHALL identify task, source revision, decisions, references, constraints, acceptance checks and unresolved evidence without requiring full conversation replay. (Trace: FR-09; NFR-07,09)

#### Scenario: Architect to Programmer
- **WHEN** a ready approved phase is handed off
- **THEN** the worker can identify the intended task and its authoritative artifacts

#### Scenario: Changed revision
- **WHEN** a handoff references changed source
- **THEN** the worker revalidates the evidence and does not treat stale findings as current

### Requirement: AC-015 — Native role pipeline

Native Hermes profiles and optional Kanban SHALL support dependency-ready isolated execution, review and return for fix with one operational orchestrator. (Trace: FR-11; NFR-09,10)

#### Scenario: Full pipeline
- **WHEN** a planned task is assigned to role workers
- **THEN** dependent implementation waits for its required inputs, independent work may execute in isolated worktrees and completion references canonical OpenSpec evidence

#### Scenario: Review rejected
- **WHEN** a reviewer identifies a failure
- **THEN** the work returns for correction and is reverified before acceptance

#### Scenario: Solo operation
- **WHEN** a user works interactively without Kanban
- **THEN** the same ACE capabilities remain usable without a mandatory scheduler

### Requirement: AC-016 — External worker boundary

An external caller SHALL be able to identify a task, role, mode, workspace, lifecycle and usage without depending on graph-engine internals. (Trace: FR-14,17; NFR-09,10)

#### Scenario: Worker invocation
- **WHEN** an authorized external orchestrator invokes a worker
- **THEN** the task executes against its specified workspace and returns lifecycle and usage evidence

#### Scenario: Cancellation and replay
- **WHEN** a task is cancelled or recovered
- **THEN** the lifecycle is explicit and accepted work is not silently executed twice

#### Scenario: Deferred factory
- **WHEN** a P2 factory PoC is considered
- **THEN** it can use the boundary without a compulsory factory integration in MVP

### Requirement: AC-017 — Worker isolation

Parallel workers SHALL isolate writable workspace, session and profile state, credentials and revision-sensitive evidence. (Trace: FR-11,14; NFR-08,09,12)

#### Scenario: Two then four workers
- **WHEN** the reference environment qualifies concurrent independent tasks
- **THEN** actual overlap, resources, starvation and OOM outcomes are measured and isolation is verified

#### Scenario: Foreign context
- **WHEN** a worker attempts to access unauthorized state from another task
- **THEN** access is denied and no foreign credentials or dirty source enter its context

### Requirement: AC-036 — Protected native pipeline lifecycle

Managed role pipelines SHALL preserve exact task/run/profile/workspace identity, dependency and write-scope constraints, idempotent native dispatch, and evidence-gated successor release. (Trace: FR-09,10,11,14; NFR-08,09,10,12)

#### Scenario: Replay or interrupted publication
- **WHEN** a canonical OpenSpec phase graph is projected or reconciled in native Kanban
- **THEN** duplicate or partial runnable cards, missing dependencies, cycles and conflicting writable scopes are prevented; native status does not automatically grant canonical acceptance

#### Scenario: Parallel refill
- **WHEN** a qualified worker slot becomes free while other independent tasks run
- **THEN** the next eligible dependency-ready task can claim it without an artificial batch barrier or conflict with another writer

#### Scenario: Protected successor
- **WHEN** a worker claims completion, review or retry
- **THEN** current scoped run, claim, actual profile/worktree, source and verification evidence are checked before protected successors become ready

#### Scenario: Recovery or operator control
- **WHEN** a managed task is paused, cancelled, retried or crashes
- **THEN** bounded operator-authorized controls preserve logical identity and completed effects; untrusted learning cannot change mandatory policy
