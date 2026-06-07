## ADDED Requirements

### Requirement: Recommendation risk score
The system SHALL compute a `RecommendationRiskScore` for each recommendation before it reaches the user. The risk score SHALL be a continuous value with 5 dimensions: `emotional_pressure` (0.0-1.0), `dependency_risk` (0.0-1.0), `urgency_pressure` (0.0-1.0), `manipulation_risk` (0.0-1.0), `emotional_fragility` (0.0-1.0). The composite risk SHALL be the weighted average of all dimensions.

#### Scenario: Low-risk recommendation
- **WHEN** a recommendation is a low-stimulation, nearby, previously-visited place for a user in a calm emotional state
- **THEN** the composite risk score SHALL be below 0.3

#### Scenario: High emotional pressure risk
- **WHEN** the intervention dial has set action_weight > 0.7 for a user in "frozen" behavioral state
- **THEN** `emotional_pressure` dimension SHALL be above 0.6

#### Scenario: High dependency risk
- **WHEN** a user has received 5+ consecutive empathetic suggestions without outcome improvement
- **THEN** `dependency_risk` dimension SHALL be above 0.5

### Requirement: Pre-reward validation
The system SHALL validate pending evaluation data before reward computation. Validation SHALL check: (1) evaluation window has actually elapsed, (2) valence_at_recommendation is within valid range [-1.0, 1.0], (3) behavior events are temporally consistent (no events before recommendation creation), (4) no duplicate evaluations for the same recommendation.

#### Scenario: Temporal consistency check
- **WHEN** a behavior event timestamp is before the recommendation creation timestamp
- **THEN** the evaluation SHALL be marked as invalid and skipped

#### Scenario: Duplicate prevention
- **WHEN** a pending evaluation already has status=completed
- **THEN** the worker SHALL skip it without re-evaluation

#### Scenario: Valid evaluation passes
- **WHEN** all validation checks pass
- **THEN** the evaluation SHALL proceed to reward computation

### Requirement: Post-reward validation
The system SHALL validate weight adjustments derived from reward signals before applying them to adaptive scoring. Validation SHALL check: (1) weight delta is within `max_delta: 0.15`, (2) no adjustment targets a prohibited signal dimension, (3) adjustment direction is consistent with reward polarity (positive reward → increase, negative → decrease), (4) total weight normalization is maintained.

#### Scenario: Delta exceeds bound is clamped
- **WHEN** a reward signal would cause a weight adjustment of +0.20
- **THEN** the adjustment SHALL be clamped to +0.15

#### Scenario: Prohibited dimension blocked
- **WHEN** a reward signal would adjust a weight mapped to a prohibited governance dimension (e.g., personality inference)
- **THEN** the adjustment SHALL be rejected and logged as a governance violation

#### Scenario: Polarity consistency enforced
- **WHEN** a negative reward signal (-0.5) would increase a weight
- **THEN** the adjustment SHALL be reversed to decrease the weight

### Requirement: Learning safety gate
The system SHALL enforce a learning safety gate that monitors aggregate reward trends per user. If the user's average reward score trends downward for 5+ consecutive evaluations (indicating recommendations are getting worse, not better), the system SHALL temporarily revert to fixed scoring weights and log a governance event.

#### Scenario: Declining reward trend triggers revert
- **WHEN** the last 5 reward scores for a user are all negative and trending downward
- **THEN** the adaptive scoring SHALL revert to fixed weights for that user

#### Scenario: Recovery after revert
- **WHEN** a user in reverted state receives 3 new evaluations with positive reward scores
- **THEN** the adaptive scoring SHALL re-enable reward-driven adaptation

### Requirement: Governance audit for all learning-path changes
Every reward signal computation, weight adjustment, and governance validation SHALL produce a `GovernanceAuditLog` entry. Audit entries SHALL include: event_type (reward_computed/weight_adjusted/governance_validated/learning_reverted), user_id, timestamp, payload (the specific data), and rationale.

#### Scenario: Reward computation audited
- **WHEN** a reward signal is computed
- **THEN** an audit entry with event_type=reward_computed SHALL be created

#### Scenario: Weight adjustment audited
- **WHEN** adaptive scoring adjusts weights based on reward
- **THEN** an audit entry with event_type=weight_adjusted SHALL include the before/after weights and the reward that triggered the change

### Requirement: Risk score does not block recommendations
The `RecommendationRiskScore` SHALL be advisory only — it SHALL NOT prevent recommendations from being shown to the user. High risk scores SHALL trigger governance monitoring and audit logging, but SHALL NOT add hard blocks. The existing `ConstraintGate` and `PostPipelineAudit` remain the only hard blocking mechanisms.

#### Scenario: High risk is logged, not blocked
- **WHEN** a recommendation has a composite risk score above 0.7
- **THEN** the recommendation SHALL still be delivered to the user, but a high-risk audit entry SHALL be logged

#### Scenario: Risk score feeds governance dashboard
- **WHEN** risk scores are computed over time
- **THEN** they SHALL be queryable via the longitudinal admin API for monitoring

### Requirement: Optimization target is safe behavioral activation
The learning system's optimization target SHALL be "safe behavioral activation" — defined as the user taking positive action (route click, revisit, favorite) while maintaining or improving emotional state. The system SHALL NOT optimize for: recommendation frequency, session length, screen time, notification open rate, or any engagement metric.

#### Scenario: Engagement optimization is prohibited
- **WHEN** the reward signal computation is designed
- **THEN** it SHALL NOT include any signal measuring session duration, app opens per day, or notification response rate

#### Scenario: Safety is the constraint, activation is the objective
- **WHEN** the adaptive scoring adjusts weights
- **THEN** the adjustment SHALL increase the likelihood of safe behavioral activation while respecting all governance boundaries
