## ADDED Requirements

### Requirement: Runtime state persisted to DB
Every runtime state transition SHALL be persisted to `runtime_capability_state.runtime_state` immediately. The transition SHALL include: from_state, to_state, trigger (what caused it), timestamp, and the CapabilityPermissions snapshot at transition time.

#### Scenario: Transition persisted on state change
- **WHEN** RuntimeStateMachine transitions from ACTIVE to FREEZE
- **THEN** the new state, previous state, trigger, and capability snapshot SHALL be persisted to `runtime_capability_state`

### Requirement: Runtime state loaded at session start
Before the pipeline executes, PipelineAdapter SHALL load the user's current runtime state from `runtime_capability_state`. The loaded state SHALL determine the initial capability set for the session.

#### Scenario: State loaded from DB
- **WHEN** a user starts a new session
- **THEN** the runtime state SHALL be loaded from `runtime_capability_state` and used to derive capabilities

### Requirement: Recovery timing persisted and checked
When transitioning to RECOVERING, the system SHALL persist the recovery start timestamp. On each subsequent session, the system SHALL check elapsed time since recovery start against the ramp-up schedule: LEARN immediate, WRITE_POLICY after 1h, EXPERIMENT after 4h.

#### Scenario: WRITE_POLICY restored after 1h
- **WHEN** runtime is RECOVERING and 2 hours have passed since recovery start
- **THEN** WRITE_POLICY SHALL be restored to True (if not otherwise revoked)

#### Scenario: EXPERIMENT still blocked during early recovery
- **WHEN** runtime is RECOVERING and 2 hours have passed since recovery start
- **THEN** EXPERIMENT SHALL remain False (4h threshold not yet met)
