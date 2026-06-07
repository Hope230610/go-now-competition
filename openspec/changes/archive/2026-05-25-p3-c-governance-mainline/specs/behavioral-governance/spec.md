## ADDED Requirements

### Requirement: Reward-level governance boundary
The system SHALL enforce a governance boundary between reward computation and adaptive learning. All reward signals SHALL be validated by PreRewardValidator before they can influence any adaptive component (AdaptiveScoringService, AdaptivePolicyEngine, AdaptiveInterventionDial).

#### Scenario: Reward validated before adaptive use
- **WHEN** a RewardSignal is computed
- **THEN** it SHALL pass through PreRewardValidator before reaching any adaptive component

#### Scenario: Rejected reward does not influence adaptive layer
- **WHEN** PreRewardValidator produces REJECT decision
- **THEN** the reward SHALL NOT be used by AdaptiveScoringService, AdaptivePolicyEngine, or AdaptiveInterventionDial

### Requirement: Adaptive layer is optional and bypassable
The adaptive learning layer SHALL be designed as optional. The system SHALL always be able to fall back to static scoring (base ScoringService) without loss of functionality.

#### Scenario: Static scoring always available
- **WHEN** adaptive learning is paused or not yet implemented
- **THEN** the system SHALL produce recommendations using base ScoringService with fixed weights

#### Scenario: Adaptive layer is a refinement, not a requirement
- **WHEN** the adaptive layer is bypassed
- **THEN** the recommendation pipeline SHALL continue to function normally

### Requirement: Governance decisions must be replayable
All governance decisions (reward validation, adaptive pause, risk scoring) SHALL be logged in the append-only governance audit log. Every decision SHALL be traceable to its input context.

#### Scenario: Complete governance trace for a session
- **WHEN** the governance pipeline runs for session S
- **THEN** the audit log SHALL contain entries for: risk_scored, reward_computed, reward_decision (accepted/rejected/ignored), and adaptive state change (if any)

### Requirement: Current phase prohibition — no weight modification
During P3-C, the system SHALL NOT allow RewardSignal to directly modify AdaptiveScoring weights. RewardSignalComputer operates in passive compute-only mode. Weight modification is P3-D scope.

#### Scenario: Reward computed but not applied
- **WHEN** a RewardSignal with score 0.8 is computed
- **THEN** the system SHALL log it in the audit trail but SHALL NOT use it to adjust any scoring weights

---

## MODIFIED Requirements

### Requirement: Learning boundary — permitted dimensions
The system SHALL learn signals only from the following categories: environment preference, decision style, recovery pattern, behavioral rhythm, temporal tendency, recovery outcome, behavioral resilience. Each signal SHALL map to observable behavior, not inferred disposition. Longitudinal learning SHALL extend these categories to include multi-timescale preference evolution and recovery cycle modeling. Reward-level governance SHALL additionally enforce that permitted signals are only used when validated by the governance boundary.

#### Scenario: Environment preference signals are permitted
- **WHEN** the system extracts `outdoor_affinity` from visit history
- **THEN** this SHALL be treated as a permitted behavioral preference signal

#### Scenario: Recovery pattern signals are permitted
- **WHEN** the system extracts `solitude_recovery` from save patterns during negative emotion states
- **THEN** this SHALL be treated as a permitted recovery pattern signal

#### Scenario: Recovery outcome signals are permitted
- **WHEN** the system computes recovery_velocity from session-pair analysis
- **THEN** this SHALL be treated as a permitted recovery outcome signal

#### Scenario: Temporal tendency signals are permitted
- **WHEN** the system learns evening activity preference from temporal behavior profiling
- **THEN** this SHALL be treated as a permitted temporal tendency signal

#### Scenario: Governance-validated signals only
- **WHEN** a permitted signal is used in adaptive scoring
- **THEN** the reward that produced it SHALL have passed PreRewardValidator with ACCEPT decision

### Requirement: Governance enforcement on longitudinal signals
The system SHALL enforce governance boundaries at three points: (1) signal creation — rejected if dimension is prohibited, (2) signal usage in scoring — rejected if signal was produced by prohibited logic, (3) audit trail — all longitudinal signals SHALL be logged with creation rationale and usage context. Reward-level governance SHALL add a fourth enforcement point: (4) reward validation — rewards SHALL be rejected if risk profile exceeds thresholds.

#### Scenario: Prohibited signal rejected at creation
- **WHEN** the longitudinal learning system attempts to create a signal with key `depression_severity`
- **THEN** the governance layer SHALL reject the signal and log a governance_violation event

#### Scenario: Prohibited signal rejected at scoring
- **WHEN** a longitudinal signal somehow bypasses creation checks and enters the scoring pipeline
- **THEN** the governance layer SHALL intercept and reject it at the scoring enforcement point

#### Scenario: Audit trail for all longitudinal signals
- **WHEN** any longitudinal signal is created or used
- **THEN** a governance audit log entry SHALL be created with signal_key, user_id, creation_rationale, and usage_context

#### Scenario: Reward rejected at governance boundary
- **WHEN** a RewardSignal has composite_risk >= 0.6
- **THEN** the governance layer SHALL reject the reward and log a reward_rejected event with full RiskProfile
