## ADDED Requirements

### Requirement: Proposed vs active runtime separation
The system SHALL maintain two distinct runtime representations per user: `proposed_runtime` (what the system would apply if permitted) and `active_runtime` (what the system actually uses). These SHALL be stored in the `runtime_capability_state` table as separate JSONB fields.

#### Scenario: Proposed and active are independent
- **WHEN** the governance pipeline evaluates a user
- **THEN** proposed_runtime and active_runtime SHALL be separate JSONB payloads in the same row

### Requirement: Governance approval gate for promotion
Proposed adaptations SHALL NOT be promoted to active without a governance approval cycle. Promotion requires: (1) `CapabilityPermissions.WRITE_POLICY=True` in the current governance evaluation, (2) no FREEZE or REJECT state in the last 24 hours. The promotion SHALL be a single atomic DB transaction.

#### Scenario: Promotion on approved capabilities
- **WHEN** WRITE_POLICY transitions from False to True and no recent FREEZE/REJECT exists
- **THEN** proposed_runtime values SHALL be promoted to active_runtime atomically

#### Scenario: Promotion blocked during active FREEZE
- **WHEN** WRITE_POLICY is True but a FREEZE state was set within the last 24 hours
- **THEN** proposed values SHALL NOT be promoted and SHALL remain in proposed_runtime

### Requirement: Rollback to last active snapshot
When a governance FREEZE occurs, the system SHALL preserve the current `active_runtime` as `last_active_snapshot` before clearing active values. When RECOVERING begins, the system SHALL restore from `last_active_snapshot` instead of cold-starting from defaults.

#### Scenario: FREEZE preserves snapshot
- **WHEN** runtime transitions to FREEZE
- **THEN** the current active_runtime SHALL be copied to last_active_snapshot before active is cleared

#### Scenario: RECOVERING restores from snapshot
- **WHEN** runtime transitions from FREEZE to RECOVERING
- **THEN** capabilities SHALL be restored from last_active_snapshot with gradual ramp-up per state semantics

### Requirement: Shadow adaptation computation scope
Proposed values SHALL be computed for all 4 enforcement paths: scoring weight adjustments, policy parameter updates, reward signal admission decisions, and learning persistence weights. Each path SHALL have its own proposed/active pair within the runtime representation.

#### Scenario: Scoring weights have proposed/active
- **WHEN** the adaptive scoring service computes new weights
- **THEN** the result SHALL be written to proposed_runtime.scoring_weights, not directly to active_runtime

#### Scenario: Policy parameters have proposed/active
- **WHEN** the adaptive policy engine computes new parameters
- **THEN** the result SHALL be written to proposed_runtime.policy_params, not directly to active_runtime

### Requirement: Rollback semantics for bad promotion
If a promoted adaptation causes governance risk to increase by >= 0.1 composite within 1 session after promotion, the system SHALL automatically rollback: restore active_runtime from last_active_snapshot and log a `shadow_blocked` audit entry with the triggering risk increase.

#### Scenario: Auto-rollback on risk spike
- **WHEN** a promotion causes composite_risk to increase by 0.15 within 1 session
- **THEN** active_runtime SHALL be restored from last_active_snapshot and a shadow_blocked audit entry SHALL be written

#### Scenario: No rollback on minor risk change
- **WHEN** a promotion causes composite_risk to increase by 0.05 within 1 session
- **THEN** no rollback SHALL occur (change is within acceptable tolerance)
