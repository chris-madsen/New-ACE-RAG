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

### Requirement: AC-035 — Protected acceptance and independent planning

Managed SDLC SHALL preserve independently protected verification, artifact authority and risk floors, including isolated A/B planning and canonical C synthesis for material T2. (Trace: FR-10,11; NFR-03,05,09,10)

#### Scenario: Independent planning
- **WHEN** material T2 requires plan refinement
- **THEN** A and B use fresh isolated contexts on identical frozen inputs; only C owns the resulting canonical design/tasks/briefs, and missing isolation is disclosed

#### Scenario: Protected review
- **WHEN** a worker attempts to change tests, scope, status or a required approval through an alternate surface
- **THEN** mandatory acceptance is not advanced by worker assertions, stale or forged evidence, unavailable judge or changed protected tests

#### Scenario: Pinned skills
- **WHEN** a task invokes an approved SDLC stage
- **THEN** relevant pinned project skills are discoverable with verifiable provenance, loaded only as needed and subordinate to accepted policy; answered owner questions are not repeated

#### Scenario: Observable contracts
- **WHEN** an actual capability is accepted
- **THEN** applicable Meyer preconditions, postconditions, invariants, frame and exceptional conditions have real boundary evidence; structural or mock-only results cannot grant production approval
