## MODIFIED Requirements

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
