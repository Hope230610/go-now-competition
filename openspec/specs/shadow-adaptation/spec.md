## ADDED Requirements

### Requirement: proposed vs active policy separation
The system SHALL maintain two policy representations: `proposed_policy` (what the system would set if permitted) and `active_policy` (what the system actually uses). When `capabilities.WRITE_POLICY=True`, proposed is promoted to active. When False, proposed is logged but active is unchanged.

#### Scenario: Write permitted — proposed becomes active
- **WHEN** WRITE_POLICY is True and new preference signals are computed
- **THEN** proposed values SHALL be promoted to active values

#### Scenario: Write blocked — proposed logged only
- **WHEN** WRITE_POLICY is False and new preference signals are computed
- **THEN** proposed values SHALL be stored in `proposed_value` field, active values SHALL remain unchanged

### Requirement: LongitudinalPreferenceState proposed fields
`LongitudinalPreferenceState` SHALL be extended with: `proposed_value` (Float, nullable), `proposed_confidence` (Float, nullable), `proposed_at` (DateTime, nullable). When WRITE_POLICY=True, proposed fields are copied to value/confidence fields and proposed fields are cleared. When False, proposed fields are populated but value/confidence are unchanged.

#### Scenario: Proposed fields populated on blocked write
- **WHEN** a preference update is blocked by WRITE_POLICY=False
- **THEN** proposed_value SHALL be set to the computed value, value SHALL remain unchanged

#### Scenario: Proposed fields cleared on promotion
- **WHEN** WRITE_POLICY=True and proposed values exist
- **THEN** proposed_value SHALL be promoted to value, proposed_value SHALL be set to NULL

### Requirement: Shadow policy log
The system SHALL maintain a `shadow_policy_log` append-only table recording: user_id, signal_key, proposed_value, proposed_confidence, blocked_by (capability name), risk_snapshot, timestamp. This log captures "what the system wanted to learn but was prevented from learning."

#### Scenario: Shadow entry created on blocked write
- **WHEN** WRITE_POLICY=False and a preference update is computed
- **THEN** a shadow_policy_log entry SHALL be created with the proposed values and the blocking capability

### Requirement: FREEZE stops shadow computation
When all capabilities are revoked (FREEZE state), the system SHALL NOT compute proposed weights. The system enters pure observation mode: collects signals, computes rewards, but does not generate proposed adaptations.

#### Scenario: FREEZE stops proposed computation
- **WHEN** all capabilities are False (FREEZE state)
- **THEN** no proposed values SHALL be computed or logged

### Requirement: DEGRADED continues shadow at reduced capacity
When capabilities are partially reduced (DEGRADED state), the system SHALL continue computing proposed weights. Shadow log entries SHALL be created for any blocked capabilities.

#### Scenario: DEGRADED computes proposed
- **WHEN** WRITE_POLICY=False but LEARN=True (DEGRADED)
- **THEN** proposed values SHALL be computed and logged to shadow_policy_log

### Requirement: Warm-start recovery
When capabilities are restored after FREEZE or SHADOW, the system SHALL promote the most recent proposed values to active values. This avoids cold-start — the system picks up where the shadow left off.

#### Scenario: Recovery promotes shadow
- **WHEN** WRITE_POLICY transitions from False to True
- **THEN** the most recent proposed_value for each signal SHALL be promoted to value
