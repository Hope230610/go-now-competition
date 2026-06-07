## ADDED Requirements

### Requirement: Recommendation risk scoring
The system SHALL compute a continuous `RecommendationRiskScore` with 5 dimensions for each recommendation before delivery. The risk score SHALL be computed after the constraint gate and before post-pipeline audit. Risk dimensions: `emotional_pressure`, `dependency_risk`, `urgency_pressure`, `manipulation_risk`, `emotional_fragility`.

#### Scenario: Risk score computed for every recommendation
- **WHEN** the pipeline produces a recommendation
- **THEN** a `RecommendationRiskScore` SHALL be computed and attached to the pipeline context

#### Scenario: Risk score recorded in audit log
- **WHEN** a risk score is computed
- **THEN** a `GovernanceAuditLog` entry with `event_type=recommendation_risk_scored` SHALL be created

### Requirement: Governance on reward signal path
The governance layer SHALL validate reward signals before they influence adaptive scoring. Two validation checkpoints SHALL exist: `pre_reward_validation` (validates evaluation data integrity) and `post_reward_validation` (validates weight adjustments are within bounds and don't target prohibited dimensions).

#### Scenario: Pre-reward validation rejects invalid data
- **WHEN** a reward signal is derived from an evaluation with temporally inconsistent behavior events
- **THEN** the reward signal SHALL be rejected and logged as a governance violation

#### Scenario: Post-reward validation blocks prohibited adjustments
- **WHEN** a reward signal would cause a weight adjustment targeting a prohibited governance dimension
- **THEN** the adjustment SHALL be rejected and logged

### Requirement: Learning safety gate
The system SHALL monitor aggregate reward trends per user. If average reward scores trend downward for 5+ consecutive evaluations, the system SHALL temporarily revert to fixed scoring weights and log a governance event. Recovery SHALL require 3 consecutive positive evaluations.

#### Scenario: Downward trend triggers revert
- **WHEN** a user's last 5 reward scores are all negative with decreasing values
- **THEN** adaptive scoring SHALL revert to fixed weights for that user

#### Scenario: Recovery after revert
- **WHEN** a reverted user receives 3 consecutive positive reward evaluations
- **THEN** adaptive scoring SHALL re-enable reward-driven adaptation
