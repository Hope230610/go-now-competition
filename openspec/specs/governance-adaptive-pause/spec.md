## ADDED Requirements

### Requirement: Adaptive layer bypass on consecutive dangerous patterns
The AdaptiveLearningPauseGate SHALL detect consecutive dangerous reward patterns and bypass the adaptive layer. The correct semantic is "adaptive layer bypass" (not "rollback"), because the current system has no persistent learned weights to roll back.

#### Scenario: Pause triggered by 5 consecutive negative rewards
- **WHEN** the last 5 RewardSignals for the same (user_id, intervention_family) all have reward_score <= -0.4
- **THEN** the AdaptiveLearningPauseGate SHALL set adaptive_enabled = False for that user+intervention_family

#### Scenario: No pause with fewer than 5 consecutive negatives
- **WHEN** the last 4 RewardSignals for the same (user_id, intervention_family) have reward_score <= -0.4
- **THEN** the system SHALL NOT pause adaptive learning (threshold not met)

### Requirement: Intervention family grouping
Reward patterns SHALL be grouped by intervention_family, not globally per user. This prevents one bad policy from pausing all learning for a user.

#### Scenario: Policy family mapping
- **WHEN** the system groups rewards by intervention family
- **THEN** the mapping SHALL be: empathy_only → "empathy", gentle_push/neutral_suggestion/direct_suggestion → "activation", adventure_prompt → "exploration", memory_reinforce/milestone_acknowledge → "reinforcement", reduce_density → "density"

#### Scenario: Different families tracked independently
- **WHEN** a user has 5 consecutive negative rewards in "empathy" family but positive rewards in "activation" family
- **THEN** only the "empathy" family SHALL be paused; "activation" family SHALL remain active

### Requirement: Fallback to static scoring
When adaptive learning is paused for an intervention family, the scoring system SHALL fall back to the base `ScoringService` with fixed domain-knowledge weights. The `AdaptiveScoringService` SHALL be bypassed for that user+intervention_family.

#### Scenario: Static scoring after pause
- **WHEN** adaptive_enabled is False for user A, intervention_family "empathy"
- **THEN** scoring for user A's empathy-related recommendations SHALL use base ScoringService weights

### Requirement: Pause state persistence
Adaptive pause state SHALL be persisted in the `governance_learning_state` table. State SHALL survive across sessions and server restarts.

#### Scenario: Pause persists across sessions
- **WHEN** user A triggers a pause in session 1
- **THEN** session 2 for user A SHALL still have adaptive_enabled = False for the paused family

#### Scenario: Pause survives server restart
- **WHEN** the server restarts while a pause is active
- **THEN** the pause state SHALL be restored from the database

### Requirement: Pause recovery conditions
Adaptive learning SHALL NOT resume automatically. Recovery requires BOTH: (a) 24-hour cooldown since pause was triggered, AND (b) explicit manual governance clear (admin action).

#### Scenario: Cooldown not elapsed
- **WHEN** 12 hours have passed since pause was triggered
- **THEN** adaptive_enabled SHALL remain False even if a manual clear is attempted

#### Scenario: Both conditions met
- **WHEN** 25 hours have passed since pause AND a manual governance clear is recorded
- **THEN** adaptive_enabled SHALL be set to True and consecutive_negative_count SHALL reset to 0

### Requirement: Pause state tracking
The `governance_learning_state` table SHALL track: user_id, intervention_family, adaptive_enabled (bool), pause_reason (text), paused_at (datetime), consecutive_negative_count (int), last_reward_score (float), last_evaluated_at (datetime).

#### Scenario: State updated on each reward evaluation
- **WHEN** a reward is evaluated for user A, intervention_family "empathy"
- **THEN** consecutive_negative_count and last_reward_score SHALL be updated for that (user_id, intervention_family) row

#### Scenario: Counter reset on positive reward
- **WHEN** consecutive_negative_count is 3 and a reward with score 0.5 is evaluated
- **THEN** consecutive_negative_count SHALL reset to 0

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
