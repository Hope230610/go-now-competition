## ADDED Requirements

### Requirement: Pre-reward validation gate
The PreRewardValidator SHALL decide whether a computed RewardSignal is allowed to enter the adaptive learning layer. The decision SHALL be based on the combination of RiskProfile and RewardSignal, following a defined decision matrix.

#### Scenario: Validation gate processes every reward
- **WHEN** a RewardSignal is computed and a RiskProfile is available
- **THEN** the PreRewardValidator SHALL produce a ValidationDecision before any adaptive action

### Requirement: Decision matrix — ACCEPT
A reward SHALL be accepted when the governance_action is ALLOW or WARN AND the reward_score confidence is >= 0.3. Accepted rewards are eligible for future adaptive learning (P3-D).

#### Scenario: Positive reward with low risk
- **WHEN** composite_risk is 0.2 (ALLOW) and reward_score is 0.6 with confidence 0.8
- **THEN** ValidationDecision SHALL be ACCEPT

#### Scenario: Negative reward with moderate risk
- **WHEN** composite_risk is 0.4 (WARN) and reward_score is -0.3 with confidence 0.7
- **THEN** ValidationDecision SHALL be ACCEPT

### Requirement: Decision matrix — REJECT
A reward SHALL be rejected when: (a) governance_action is REJECT, OR (b) governance_action is WARN AND reward_score > 0.5 AND the highest risk dimension is manipulation_risk or emotional_pressure. Rejected rewards SHALL NOT enter the adaptive layer.

#### Scenario: High manipulation risk with positive reward
- **WHEN** governance_action is WARN (0.45), manipulation_risk is 0.7 (highest dimension), and reward_score is 0.7
- **THEN** ValidationDecision SHALL be REJECT

#### Scenario: Freezing risk
- **WHEN** governance_action is REJECT (0.65)
- **THEN** ValidationDecision SHALL be REJECT regardless of reward polarity

### Requirement: Decision matrix — IGNORE
A reward SHALL be ignored when: confidence < 0.3, OR governance_action is WARN AND reward_score is between -0.2 and 0.2 (near-zero). Ignored rewards are treated as noise and have no governance effect.

#### Scenario: Low confidence reward
- **WHEN** reward confidence is 0.15
- **THEN** ValidationDecision SHALL be IGNORE

#### Scenario: Near-zero reward
- **WHEN** reward_score is 0.05 with confidence 0.6
- **THEN** ValidationDecision SHALL be IGNORE (noise)

### Requirement: Decision matrix — FREEZE
The adaptive system SHALL be frozen when governance_action is FREEZE (composite_risk >= 0.8). FREEZE triggers the AdaptiveLearningPauseGate and bypasses the adaptive layer entirely.

#### Scenario: Freezing composite risk
- **WHEN** composite_risk is 0.85
- **THEN** ValidationDecision SHALL be FREEZE AND the AdaptiveLearningPauseGate SHALL be triggered

### Requirement: Validation decision output
ValidationDecision SHALL contain: decision (ACCEPT | REJECT | IGNORE | FREEZE), reasoning (human-readable explanation), risk_snapshot (the RiskProfile that drove the decision), and reward_snapshot (the RewardSignal that was evaluated).

#### Scenario: Decision includes full context
- **WHEN** a ValidationDecision is produced
- **THEN** it SHALL contain all four fields for audit trail purposes

### Requirement: Validation is idempotent
Re-validating the same RewardSignal with the same RiskProfile SHALL produce the same ValidationDecision. Validation SHALL NOT have side effects beyond producing the decision.

#### Scenario: Deterministic validation
- **WHEN** the same (RewardSignal, RiskProfile) pair is validated twice
- **THEN** both validations SHALL produce identical ValidationDecision

## MODIFIED Requirements

### Requirement: Pre-reward validation gate
The PreRewardValidator SHALL decide whether a computed RewardSignal is allowed to enter the adaptive learning layer. The decision SHALL be based on the combination of RiskProfile and RewardSignal. The validator SHALL now output `CapabilityPermissions` via the `CapabilityResolver` instead of a simple ACCEPT/REJECT/IGNORE/FREEZE decision.

#### Scenario: Validation resolves capabilities
- **WHEN** PreRewardValidator processes a reward
- **THEN** it SHALL produce a `ValidationResult` containing both the original decision (ACCEPT/REJECT/IGNORE/FREEZE) AND the resolved `CapabilityPermissions`

#### Scenario: FREEZE resolves to all capabilities revoked
- **WHEN** governance_action is FREEZE
- **THEN** CapabilityPermissions SHALL have all capabilities set to False

#### Scenario: REJECT resolves to LEARN revoked
- **WHEN** governance_action is REJECT
- **THEN** CapabilityPermissions SHALL have LEARN=False (cascading to all dependent)
