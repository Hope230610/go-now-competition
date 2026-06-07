## ADDED Requirements

### Requirement: Passive reward computation
The RewardSignalComputer SHALL compute reward signals from behavioral outcomes in passive compute-only mode. In the current phase, computed rewards SHALL NOT flow to weight modification or adaptive learning.

#### Scenario: Reward computed from outcome evaluation
- **WHEN** a PendingEvaluation has a completed OutcomeEvaluationRecord
- **THEN** the RewardSignalComputer SHALL compute a RewardSignal with reward_score in [-1.0, +1.0]

#### Scenario: Reward not applied to weights
- **WHEN** a RewardSignal is computed
- **THEN** the system SHALL NOT use it to modify AdaptiveScoring weights — this is P3-D scope

### Requirement: Reward signal inputs
RewardSignalComputer SHALL accept: PendingEvaluation (evaluation window, recommendation context), BehaviorOutcome (emotion_delta, behavioral_completion, stabilization_signal), and SessionTrace (behavior events during the evaluation window).

#### Scenario: Full input available
- **WHEN** all three inputs are present with confidence >= 0.4
- **THEN** the reward computation SHALL use all available signals

#### Scenario: Sparse input handling
- **WHEN** SessionTrace is missing or has < 3 behavior events
- **THEN** the reward computation SHALL use only PendingEvaluation and BehaviorOutcome with reduced confidence (×0.6)

### Requirement: Reward signal components
The reward_score SHALL be computed from weighted components: route_click (0.15), revisit (0.20), favorite (0.25), emotional_delta (0.30), dismiss (-0.20), rapid_close (-0.15). Each component SHALL be normalized to [-1.0, +1.0] before weighting.

#### Scenario: Positive engagement reward
- **WHEN** the user clicked through, saved the place, and showed positive emotion_delta
- **THEN** reward_score SHALL be positive, with emotional_delta contributing the most weight

#### Scenario: Negative engagement reward
- **WHEN** the user dismissed the recommendation and closed quickly
- **THEN** reward_score SHALL be negative

### Requirement: Reward confidence
RewardSignal confidence SHALL be computed from the quality and recency of input data. Confidence SHALL be: 1.0 when all inputs present and evaluation window <= 24h, 0.7 when 24h–48h, 0.4 when 48h–7d, reduced by 0.6x when inputs are sparse.

#### Scenario: High confidence reward
- **WHEN** evaluation window is 6h with all inputs present
- **THEN** confidence SHALL be 1.0

#### Scenario: Low confidence reward
- **WHEN** evaluation window is 5 days with sparse session trace
- **THEN** confidence SHALL be 0.4 × 0.6 = 0.24

### Requirement: Reward signal is per-recommendation
Each RewardSignal SHALL be associated with exactly one recommendation_item_id and one user_id. The same recommendation SHALL NOT produce multiple reward signals.

#### Scenario: Single reward per recommendation
- **WHEN** the system computes a reward for recommendation R123
- **THEN** only one RewardSignal row SHALL exist for recommendation_item_id = R123

#### Scenario: Per-user isolation
- **WHEN** computing reward for user A
- **THEN** only user A's behavior events and evaluations SHALL be used
