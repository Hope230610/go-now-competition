## ADDED Requirements

### Requirement: Recommendation loop detection
The RuntimeObservatoryService SHALL detect recommendation loops by scanning the user's recent recommendation history for repeated archetype patterns.

#### Scenario: Loop detected (same archetype 3+ sessions)
- **WHEN** the same recommendation archetype appears in 3 or more of the user's last 5 sessions
- **THEN** the system SHALL flag a recommendation_loop with severity "warning"

#### Scenario: No loop detected
- **WHEN** all recent sessions recommend different archetypes
- **THEN** recommendation_loop SHALL be None

### Requirement: Emotional recurrence detection
The system SHALL detect emotional recurrence by analyzing whether the same primary emotion persists across consecutive sessions without resolution.

#### Scenario: Unresolved emotion pattern
- **WHEN** the user's primary emotion is the same in 4 or more consecutive sessions AND mood_after is "same" or "worse" in those sessions
- **THEN** the system SHALL flag emotional_recurrence with the persistent emotion label

#### Scenario: Emotion resolved between sessions
- **WHEN** the user's primary emotion repeats but mood_after is "better" or "much_better"
- **THEN** emotional_recurrence SHALL NOT be flagged (emotion is being processed)

### Requirement: Fatigue cascade detection
The system SHALL detect fatigue cascades by correlating rising fatigue_level with declining activation success.

#### Scenario: Fatigue cascade in progress
- **WHEN** fatigue_level has increased for 3+ consecutive sessions AND success_signal has decreased for 2+ consecutive sessions
- **THEN** the system SHALL flag fatigue_cascade with the rate of degradation

#### Scenario: Fatigue stable
- **WHEN** fatigue_level is stable or declining
- **THEN** fatigue_cascade SHALL be None

### Requirement: Motivation decay detection
The system SHALL detect motivation decay by tracking whether motivation message effectiveness (measured by action conversion) is declining over time.

#### Scenario: Motivation messages losing effectiveness
- **WHEN** the average satisfaction score for sessions with motivation messages has declined by ≥ 20% over the last 10 sessions compared to the prior 10 sessions
- **THEN** the system SHALL flag motivation_decay

#### Scenario: Insufficient data for decay detection
- **WHEN** the user has fewer than 20 completed sessions with feedback
- **THEN** motivation_decay SHALL be None (insufficient data)

### Requirement: Runtime health score
The RuntimeObservatoryService SHALL compute a composite runtime health score from individual degradation signals.

#### Scenario: Healthy runtime
- **WHEN** no degradation signals are flagged
- **THEN** the health score SHALL be ≥ 0.8

#### Scenario: Degraded runtime
- **WHEN** 2 or more degradation signals are flagged
- **THEN** the health score SHALL be ≤ 0.5

#### Scenario: Critical runtime
- **WHEN** fatigue_cascade OR recommendation_loop is flagged with severity "critical"
- **THEN** the health score SHALL be ≤ 0.3
