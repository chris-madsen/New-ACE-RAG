# agent-profiles

## Purpose

Expose independent role, execution depth and process choices without loss of task identity or unauthorized capability changes.

## ADDED Requirements

### Requirement: AC-008 — Independent role and mode

The user SHALL select Architect or Programmer independently of Turbo or Max Intelligence, with effective settings visible. (Trace: FR-06; NFR-09)

#### Scenario: Defaults
- **WHEN** a new task starts without explicit mode
- **THEN** Architect defaults to Max Intelligence and Programmer to Turbo

#### Scenario: Cross combinations
- **WHEN** the user selects Architect/Turbo or Programmer/Max Intelligence
- **THEN** the explicit combination is applied and displayed without overriding it with the role default

### Requirement: AC-009 — In-application switching

The user SHALL control Role, Mode and SDLC through one Hermes application surface, with /architect, /programmer, /turbo, /max-intelligence and SDLC route/stage commands. (Trace: FR-07; NFR-09)

#### Scenario: Switch while idle
- **WHEN** a user selects a different role, mode or route
- **THEN** the active task and workspace are preserved and the actual effective capabilities and selection are visible

#### Scenario: Unsafe live switch
- **WHEN** a requested capability change cannot safely occur mid-turn
- **THEN** it is applied at a safe boundary or through a controlled checkpoint/resume in the same application, without silent reset or cross-profile credential/history disclosure

#### Scenario: Failure
- **WHEN** a preset cannot be applied
- **THEN** the system reports the failure and effective state rather than only changing the displayed role label

### Requirement: AC-010 — Bounded escalation

Analysis depth SHALL escalate only under task policy and available budget, with visible reason and effective capability state. (Trace: FR-08; NFR-01,08,09)

#### Scenario: Risk or repeated failure
- **WHEN** a task requires deeper semantic or diagnostic checks
- **THEN** authorized checks are added without changing role or silently increasing permissions

#### Scenario: Budget exhausted
- **WHEN** an escalation would exceed approved budget
- **THEN** the system reports the limit and does not silently spend beyond it
