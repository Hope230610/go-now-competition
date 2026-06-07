## ADDED Requirements

### Requirement: Reward-driven weight adjustment
The `AdaptiveScoringService` SHALL incorporate `RewardSignal` data to adjust scoring weights. When a user has accumulated sufficient reward signals (minimum 5 evaluations with confidence > 0.5), the scoring weights SHALL be modulated by the average reward score associated with each scoring dimension's historically-correlated recommendation types.

#### Scenario: Reward-modulated scoring activates
- **WHEN** a user has 5+ reward signals with confidence > 0.5
- **THEN** the adaptive scoring SHALL begin incorporating reward-based weight adjustments

#### Scenario: Insufficient reward data uses fixed weights
- **WHEN** a user has fewer than 5 reward signals
- **THEN** the adaptive scoring SHALL use the existing preference-signal-only modulation (or fixed weights for cold start)

### Requirement: Bounded reward adaptation
Reward-driven weight adjustments SHALL be bounded: each adjustment SHALL NOT exceed `max_delta: 0.15` per evaluation cycle. Adjustments SHALL decay over time (exponential decay with half-life of 30 days). All adjustments SHALL be governance-validated before application.

#### Scenario: Delta clamped at bound
- **WHEN** a reward signal would cause a weight adjustment of +0.20
- **THEN** the adjustment SHALL be clamped to +0.15

#### Scenario: Decay reduces old adjustments
- **WHEN** a weight adjustment was applied 60 days ago
- **THEN** its effective magnitude SHALL be reduced to 25% of the original (2 half-lives)

#### Scenario: Governance validation before application
- **WHEN** a weight adjustment is computed from reward signals
- **THEN** it SHALL pass the post-reward validation gate before being applied

### Requirement: Reward polarity consistency
The direction of weight adjustment SHALL be consistent with reward polarity. Positive rewards (route click, revisit, emotional improvement) SHALL increase weights for the dimensions that contributed to the recommendation. Negative rewards (dismiss, rapid close, emotional worsening) SHALL decrease those weights.

#### Scenario: Positive reward increases matching weights
- **WHEN** a user has a positive reward (+0.6) for a quiet cafe recommendation during a stressed state
- **THEN** the `quiet_space_affinity` and `recovery_compatibility` weights SHALL increase (within bounds)

#### Scenario: Negative reward decreases matching weights
- **WHEN** a user has a negative reward (-0.4) for a social bar recommendation during a lonely state
- **THEN** the `social_space_affinity` weight SHALL decrease (within bounds)

### Requirement: Reward attribution without causality
Weight adjustments SHALL be recorded as "associated with" reward outcomes, not "caused by" them. The system SHALL NOT claim that a specific recommendation type is "effective" — only that certain dimension weights are associated with positive reward trends.

#### Scenario: Association logged, not causation
- **WHEN** reward signals for outdoor recommendations have a positive trend
- **THEN** the audit log SHALL record "outdoor_affinity weight associated with positive reward trend", not "outdoor recommendations are effective"

### Requirement: Backward compatibility preserved
The reward-driven adaptation SHALL be opt-in via constructor parameter. Existing callers of `AdaptiveScoringService` SHALL continue to work without modification. When no `RewardSignal` data is available, behavior SHALL be identical to current adaptive scoring.

#### Scenario: Default behavior unchanged
- **WHEN** `AdaptiveScoringService` is instantiated without reward signal data
- **THEN** it SHALL produce results identical to the current adaptive scoring behavior
