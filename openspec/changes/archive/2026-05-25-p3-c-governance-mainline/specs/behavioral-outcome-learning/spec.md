## MODIFIED Requirements

### Requirement: Outcome evaluation record
The system SHALL create an `OutcomeEvaluationRecord` for each recommendation after a configurable evaluation delay. Each record SHALL track: recommendation_id, user_id, evaluation_time, emotion_delta (valence change from recommendation time to evaluation time), behavioral_completion (did the user act on the recommendation), stabilization_signal (did the user reach a stable emotional state), confidence (based on data availability at evaluation time), and risk_profile_snapshot (the RiskProfile computed for this evaluation's governance context).

#### Scenario: Record created at 24h evaluation
- **WHEN** a recommendation is made and 24 hours pass
- **THEN** an `OutcomeEvaluationRecord` SHALL be created with emotion_delta computed from the user's emotion state at recommendation time vs. their next session (if available within 48h)

#### Scenario: Record created at 7-day evaluation
- **WHEN** 7 days pass since a recommendation
- **THEN** a second evaluation SHALL be attempted, incorporating any additional sessions in that window

#### Scenario: Risk profile snapshot persisted
- **WHEN** an outcome evaluation record is created
- **THEN** the `risk_profile_snapshot` field SHALL contain the RiskProfile (5 dimensions + composite + action) that was computed during the governance stage for this evaluation
