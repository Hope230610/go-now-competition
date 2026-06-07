## ADDED Requirements

### Requirement: Six-level behavioral recovery hierarchy
The system SHALL classify each action session into one of six behavioral recovery levels. Levels SHALL replace the binary went_out/did_not_go model used by `ActionOutcomeRecord.completion_level`.

#### Scenario: Level 0 — Frozen State
- **WHEN** the user has no `ActionSession` records in the last 14 days, OR all sessions in the last 14 days have action_state = ABANDONED with no state advancement beyond NAVIGATING
- **THEN** behavioral_level SHALL be 0 (Frozen State: no action intent, high avoidance)

#### Scenario: Level 1 — Cognitive Release
- **WHEN** the user views recommendations and interacts with the app (has `UserBehaviorEvent` records of type visit, click_through, or dwell) but has not created an `ActionSession` in the last 7 days
- **THEN** behavioral_level SHALL be 1 (Cognitive Release: willing to consider, not yet acting)

#### Scenario: Level 2 — Action Triggered
- **WHEN** the user has an `ActionSession` that reached NAVIGATING state (navigation opened) but did not advance to DEPARTED within 30 minutes
- **THEN** behavioral_level SHALL be 2 (Action Triggered: initiated but not sustained)

#### Scenario: Level 3 — Reality Exposure
- **WHEN** the user has an `ActionSession` that transitioned to DEPARTED or ARRIVED, OR RRS ≥ 0.4 with reality_contact_score > 0.0
- **THEN** behavioral_level SHALL be 3 (Reality Exposure: entered real-world environment)

#### Scenario: Level 4 — Stable Contact
- **WHEN** the user has 2+ consecutive sessions at Level 3 or above, AND RRS ≥ 0.5 for the most recent session, AND dwell_stability ≥ 0.5
- **THEN** behavioral_level SHALL be 4 (Stable Contact: sustained reality engagement without retreat)

#### Scenario: Level 5 — Recovered State
- **WHEN** the user has 3+ consecutive sessions at Level 4 or above spanning at least 7 days, AND emotional_delta ≥ 0.1 (positive trend) across the session chain
- **THEN** behavioral_level SHALL be 5 (Recovered State: emotional improvement + sustained action)

### Requirement: Level transition hysteresis
Level transitions SHALL be asymmetric: upgrades require 2 consecutive sessions at the target level, downgrades require only 1 session at the lower level. This ensures the system is conservative about declaring recovery while being responsive to setbacks.

#### Scenario: Upgrade requires consecutive sessions
- **WHEN** a user's most recent session computes Level 3, and the session before was Level 2
- **THEN** behavioral_level SHALL remain 2 (not yet upgraded — needs 2 consecutive at Level 3)

#### Scenario: Downgrade is immediate
- **WHEN** a user was at Level 4 but the current session computes Level 2
- **THEN** behavioral_level SHALL immediately be 2

#### Scenario: Recovery upgrade after stabilization
- **WHEN** a user has been at Level 4 for 3 consecutive sessions spanning 10 days
- **THEN** behavioral_level SHALL upgrade to 5

### Requirement: Behavioral level stored per session
The system SHALL persist the behavioral level in `ActionOutcomeRecord.behavioral_level` (nullable integer 0-5). The field SHALL be NULL for sessions recorded before this capability was deployed (backward compatibility).

#### Scenario: Level populated on outcome creation
- **WHEN** `OutcomeEvaluator.create_outcome_record()` is called for a session
- **THEN** `behavioral_level` SHALL be set to the computed level for that session

#### Scenario: Legacy sessions remain NULL
- **WHEN** an `ActionOutcomeRecord` predates this capability
- **THEN** `behavioral_level` SHALL remain NULL and SHALL NOT trigger recomputation

### Requirement: Behavioral level feeds policy decisions
The PolicyEngine SHALL use behavioral level as an input to policy selection. Level SHALL override certain policy selections when the user is in a fragile state.

#### Scenario: Level 0 forces empathy
- **WHEN** behavioral_level is 0 and the PolicyEngine would select direct_suggestion or adventure_prompt
- **THEN** the policy SHALL be overridden to first_contact or empathy_only

#### Scenario: Level 5 enables milestone acknowledgment
- **WHEN** behavioral_level transitions from 4 to 5 for the first time
- **THEN** the policy SHALL be milestone_acknowledge for that session

#### Scenario: Levels 1-4 use standard policy rules
- **WHEN** behavioral_level is 1, 2, 3, or 4
- **THEN** the PolicyEngine SHALL use standard STATE_POLICY_RULES without level override

### Requirement: Behavioral level is per-user isolated
The system SHALL NOT use one user's behavioral level transitions to influence another user's level computation or policy decisions.

#### Scenario: Individual level computation
- **WHEN** computing behavioral level for user A
- **THEN** the system SHALL only use user A's `ActionSession`, `PseudoRealitySignal`, and `RealityReconnectionScore` records
