## MODIFIED Requirements

### Requirement: Adaptive layer bypass via capabilities
The system SHALL bypass the adaptive layer through capability revocation, not through a boolean flag. When `capabilities.WRITE_POLICY=False`, adaptive scoring, policy selection, and intervention calibration SHALL fall back to their base implementations. The single `adaptive_enabled` boolean SHALL be replaced by the typed `CapabilityPermissions` model.

#### Scenario: Capability-based bypass replaces boolean
- **WHEN** governance determines adaptation should be paused
- **THEN** the system SHALL revoke capabilities (e.g., WRITE_POLICY=False) instead of setting adaptive_enabled=False

#### Scenario: Backward compatibility during migration
- **WHEN** the capability model is not yet active (feature flag off)
- **THEN** the system SHALL continue using the boolean adaptive_enabled path

### Requirement: Pause gate becomes capability resolver
The `AdaptiveLearningPauseGate` SHALL be refactored to use the `CapabilityResolver`. Instead of tracking consecutive negative rewards and setting a boolean, it SHALL compute a `CapabilityPermissions` delta that is merged with the resolver's output. Consecutive negative patterns SHALL revoke WRITE_POLICY and EXPERIMENT (SHADOW state), not all capabilities.

#### Scenario: Consecutive negatives enter SHADOW
- **WHEN** 5 consecutive negative rewards are detected
- **THEN** WRITE_POLICY and EXPERIMENT SHALL be revoked (SHADOW state), but LEARN and PERSONALIZE SHALL remain True

#### Scenario: FREEZE requires composite_risk >= 0.8
- **WHEN** all capabilities need revocation
- **THEN** it SHALL require governance_action=FREEZE (composite_risk >= 0.8), not just consecutive negatives
