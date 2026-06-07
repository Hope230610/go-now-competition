## ADDED Requirements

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

### Requirement: Emotion-based outcome scoring
The system SHALL evaluate outcomes based on emotional state improvement, not engagement metrics. Outcome score SHALL be computed as: emotion_delta × stabilization_multiplier, where stabilization_multiplier is 1.2 if the user reached a stable positive state, 1.0 if neutral, 0.8 if still volatile. **Additionally**, the stabilization_multiplier SHALL incorporate behavioral level: sessions at Level 3+ receive a further ×1.1 multiplier, acknowledging that emotional improvement after real-world contact is more significant than improvement without action.

#### Scenario: Positive emotional outcome
- **WHEN** a user's valence was -0.3 at recommendation time and 0.2 at 24h evaluation
- **THEN** emotion_delta = 0.5 and outcome_score SHALL reflect positive emotional improvement

#### Scenario: No emotional change
- **WHEN** a user's valence was -0.2 at recommendation time and -0.15 at 24h evaluation
- **THEN** emotion_delta = 0.05 and outcome_score SHALL be near baseline (neutral outcome)

#### Scenario: Emotional decline
- **WHEN** a user's valence was -0.1 at recommendation time and -0.5 at 24h evaluation
- **THEN** emotion_delta = -0.4 and outcome_score SHALL be negative (recommendation did not help)

#### Scenario: Level 3+ boosts stabilization multiplier
- **WHEN** a user shows positive emotion_delta of 0.3 and behavioral_level is 4
- **THEN** the stabilization_multiplier SHALL be 1.2 × 1.1 = 1.32 (stable state + reality contact bonus)

### Requirement: Behavioral completion signal
The system SHALL detect behavioral completion as: the user visited or saved the recommended place within 48 hours. Completion SHALL be tracked independently from emotional outcome — a recommendation can emotionally help without physical visit, and vice versa. **Additionally**, completion SHALL be enriched with behavioral recovery level context from `ActionOutcomeRecord.behavioral_level`.

#### Scenario: Visit indicates completion
- **WHEN** a user visits the recommended place within 48 hours
- **THEN** behavioral_completion SHALL be true

#### Scenario: Save without visit
- **WHEN** a user saves the recommended place but does not visit within 48 hours
- **THEN** behavioral_completion SHALL be false (save alone is not completion)

#### Scenario: Dismissal indicates non-completion
- **WHEN** a user dismisses the recommendation
- **THEN** behavioral_completion SHALL be false

#### Scenario: Behavioral level enriches completion context
- **WHEN** behavioral_completion is true and `behavioral_level` ≥ 3
- **THEN** the outcome record SHALL indicate that completion occurred at Reality Exposure level or above — this is a stronger outcome signal than completion at Level 2

#### Scenario: Completion at Level 0-1 is weak signal
- **WHEN** behavioral_completion is true and `behavioral_level` ≤ 1
- **THEN** the outcome record SHALL weight the completion signal at 0.5 (app interaction without real-world action)

### Requirement: Delayed outcome evaluation with confidence decay
Outcome evaluation confidence SHALL decrease if no follow-up session occurs within the evaluation window. Confidence SHALL be: 1.0 if a session occurred within 24h of evaluation time, 0.7 if within 48h, 0.4 if within 7 days, 0.0 if no session (evaluation skipped).

#### Scenario: Quick follow-up yields high confidence
- **WHEN** a user has a session 6 hours after a recommendation
- **THEN** outcome evaluation confidence SHALL be 1.0

#### Scenario: No follow-up skips evaluation
- **WHEN** a user has no session within 7 days of a recommendation
- **THEN** no outcome evaluation SHALL be performed for that recommendation

### Requirement: Sparse feedback handling
The system SHALL handle sparse feedback gracefully. When fewer than 30% of recommendations have outcome evaluations, the system SHALL fall back to engagement-based signals (click, save, dismiss) with reduced confidence (×0.5 multiplier on all outcome scores).

#### Scenario: Abundant outcome data
- **WHEN** 60% of recommendations have outcome evaluations
- **THEN** outcome scores SHALL use full confidence

#### Scenario: Sparse outcome data
- **WHEN** only 15% of recommendations have outcome evaluations
- **THEN** outcome scores SHALL use engagement-based fallback with ×0.5 confidence

### Requirement: Outcome attribution without causality
The system SHALL NOT claim causal relationships between specific recommendations and emotional outcomes. Outcome scores SHALL be recorded as "associated with" rather than "caused by". The system SHALL NOT use outcome scores to rank individual recommendation types as "effective" — only to adjust aggregate preference weights.

#### Scenario: Association, not causation
- **WHEN** a user's emotional state improved after a park recommendation
- **THEN** the outcome SHALL be recorded as "associated with" the recommendation, not "caused by" it

#### Scenario: No individual-type effectiveness ranking
- **WHEN** park recommendations have higher average outcome scores than cafe recommendations
- **THEN** the system SHALL NOT label parks as "more effective" — it SHALL adjust environment preference weights proportionally

### Requirement: Outcome learning feeds preference system
Outcome evaluation scores SHALL influence the longitudinal preference system by providing evidence for which environment types and activity types are associated with positive emotional outcomes for this user.

#### Scenario: Positive outcome boosts environment signal
- **WHEN** a user has a positive outcome (emotion_delta > 0.3) associated with an outdoor recommendation
- **THEN** the `outdoor_affinity` signal SHALL receive evidence weight proportional to outcome_score × confidence

#### Scenario: Negative outcome dampens environment signal
- **WHEN** a user has a negative outcome (emotion_delta < -0.2) associated with a social recommendation
- **THEN** the `social_space_affinity` signal SHALL receive negative evidence weight proportional to |outcome_score| × confidence

### Requirement: Outcome evaluation is per-user isolated
The system SHALL NOT use one user's outcome evaluations to influence another user's scoring.

#### Scenario: Individual outcome isolation
- **WHEN** computing outcome-based preference adjustments for user A
- **THEN** the system SHALL only use OutcomeEvaluationRecords belonging to user A
