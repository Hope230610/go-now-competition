## ADDED Requirements

### Requirement: ARRIVED signal integration test
The system SHALL have an integration test that verifies ARRIVED signals correctly update the behavior model.

#### Scenario: ARRIVED updates success_signal
- **WHEN** a user generates 10 consecutive ARRIVED action sessions
- **THEN** `BehaviorAggregator.compute()` returns a `success_signal` > 0.5 and `momentum` > 0

#### Scenario: ARRIVED updates preference signals
- **WHEN** a user arrives at "quiet_cafe" type places 5 times
- **THEN** `PreferenceSignal` for `quiet_space_preference` has increased `value` and `confidence`

### Requirement: ABANDONED signal integration test
The system SHALL have an integration test that verifies ABANDONED signals correctly update the behavior model.

#### Scenario: ABANDONED decreases success_signal
- **WHEN** a user generates 10 consecutive ABANDONED action sessions
- **THEN** `BehaviorAggregator.compute()` returns a `success_signal` < 0.5

#### Scenario: ABANDONED increases resistance
- **WHEN** a user has a pattern of abandonments after specific recommendation types
- **THEN** `UserBehaviorState.resistance_level` increases

### Requirement: MotivationalContext reflects behavior changes
The system SHALL verify that `MotivationalContext` changes based on behavior patterns.

#### Scenario: Improving trend from arrivals
- **WHEN** a user transitions from mixed abandonments to consistent arrivals
- **THEN** `motivational_context.recent_emotion_trend` shifts to "improving"

#### Scenario: Declining trend from abandonments
- **WHEN** a user transitions from consistent arrivals to consistent abandonments
- **THEN** `motivational_context.recent_emotion_trend` shifts to "declining"

### Requirement: Verification report output
The verification test suite SHALL produce a structured report with pass/fail status for each scenario.

#### Scenario: Report generation
- **WHEN** the verification test suite completes
- **THEN** it outputs a markdown report with test name, status (PASS/FAIL), and observed values for each scenario
