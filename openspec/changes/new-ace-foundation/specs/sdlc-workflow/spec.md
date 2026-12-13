# sdlc-workflow

## Purpose

Select a risk-appropriate development route, use only relevant skills and preserve authoritative artifacts and approvals.

## ADDED Requirements

### Requirement: AC-011 — Intent and risk routing

The system SHALL expose Auto, Full, Feature, Hotfix, Direct and explicit stage/resume routes with on-demand relevant skills. (Trace: FR-10; NFR-10,12)

#### Scenario: Material T2
- **WHEN** a new material design change is requested
- **THEN** the route follows R, S/PRDs, S/OpenSpec proposal and behavior, A/design and ADRs, TypeSpec if selected, P, X, I and V with G02 before dependent implementation

#### Scenario: Contained hotfix
- **WHEN** a local defect under accepted contracts is requested
- **THEN** the route uses focused P/I/V without redoing completed research or architecture

#### Scenario: Other routes
- **WHEN** a contained feature or trivial documentation change is requested
- **THEN** Feature uses focused R/P/I/V with S/A as needed, or Direct uses inspect/edit/verify

#### Scenario: Unsafe shortcut
- **WHEN** a hotfix changes material architecture, security or contract
- **THEN** the required higher-risk gates are enforced instead of bypassed

### Requirement: AC-012 — Canonical artifact continuity

Stage entry and recovery SHALL reuse current verified artifacts, maintain one canonical OpenSpec task ledger and avoid rerunning accepted completed phases. (Trace: FR-10,11; NFR-10,12)

#### Scenario: Resume
- **WHEN** an agent resumes a task with completed approved stages
- **THEN** the current requested stage is selected after source and fingerprint checks

#### Scenario: Stale input
- **WHEN** a parent spec or source changes materially
- **THEN** dependent artifacts are marked stale and reconciled at their owning stages

#### Scenario: Approval missing
- **WHEN** a new material choice or live egress lacks approval
- **THEN** dependent action is blocked while independent authorized work remains possible

### Requirement: AC-013 — Independent verification

Required BUILD/ARCH/SEC/PLAN gates SHALL report actual independent evidence and exact tested head, not fabricated approval. (Trace: FR-10,11; NFR-03,05,10)

#### Scenario: Review
- **WHEN** a phase is submitted for acceptance
- **THEN** applicable checks and independent reviewer evidence are recorded, including NOT-RUN or independence limitations

#### Scenario: Incomplete verification
- **WHEN** tests are missing or G02 is not approved
- **THEN** no false PASS, merge/release approval or production claim is emitted
