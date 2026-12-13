# code-context

## Purpose

Reliable, concise code discovery with exact source evidence and explicit semantic uncertainty.

## ADDED Requirements

### Requirement: AC-001 — Native graph discovery

The agent SHALL use the pinned original CodeGraph capability within native Hermes and retain ordinary native tools. (Trace: FR-01; NFR-03,07)

#### Scenario: Actual activation
- **WHEN** an agent investigates a graph-relevant task
- **THEN** the trace records an actual successful original explore invocation, source references and retained native file/search/terminal/edit/test access

#### Scenario: Unavailable graph
- **WHEN** the graph is unsupported or unavailable
- **THEN** the agent reports that condition and can use authorized native tools without fabricating a graph result

### Requirement: AC-002 — Revision-bound evidence

Retrieved context SHALL identify its repository, worktree, revision or content digest, path/range, mechanism and freshness, with authorized exact-source expansion. (Trace: FR-02; NFR-07)

#### Scenario: Source expansion
- **WHEN** a user requests the original evidence for a summary
- **THEN** the authorized original current source is returned with matching identity and range

#### Scenario: Changed source
- **WHEN** a worktree changes after an index result
- **THEN** the old evidence is identified as stale and revalidated before it is treated as current

#### Scenario: Distinct outcomes
- **WHEN** retrieval is denied, failed, partial, unsupported, stale or successfully empty
- **THEN** the outcome is distinguishable and is not represented as a complete successful answer

### Requirement: AC-003 — Risk-based semantic verification

The system SHALL use applicable Serena/LSP verification for high-risk semantic operations, without requiring graph warnings or model confidence as the sole trigger. (Trace: FR-05,08; NFR-06,07)

#### Scenario: Unreported missing edge
- **WHEN** a high-risk reference, interface, overload, generic, public API or rename case has a missing graph edge without warning
- **THEN** the relevant symbol relationship is independently checked against real language-aware or compiler evidence before acceptance

#### Scenario: Low-risk query
- **WHEN** a low-risk task has sufficient current evidence
- **THEN** Turbo does not unconditionally duplicate every graph retrieval with an LSP query

#### Scenario: Runtime uncertainty
- **WHEN** reflection, dynamic dispatch or dependency injection cannot be resolved statically
- **THEN** the result records the unresolved uncertainty and requests appropriate authorized evidence rather than claiming completeness

#### Scenario: Unsupported language feature
- **WHEN** the required server or capability is unavailable
- **THEN** the result reports unsupported or partial coverage and does not invent verification

### Requirement: AC-004 — Index lifecycle

Index access SHALL remain revision-correct, isolated and incrementally refreshed where supported. (Trace: FR-01,02; NFR-04,07,09,12)

#### Scenario: Concurrent changes
- **WHEN** two tasks share a base commit but modify separate worktrees
- **THEN** each sees its own current source and no foreign uncommitted changes

#### Scenario: Incremental refresh
- **WHEN** an indexed supported file changes
- **THEN** the updated result matches current source and incremental refresh is used where supported; cold/warm timing is recorded
