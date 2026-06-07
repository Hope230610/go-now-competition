## ADDED Requirements

### Requirement: Comfort score computation
The system SHALL compute a weekly comfort_score per user based on engagement signals: session count, dwell time on result page, reflection positivity (from submitted reflections), and re-entry count. Comfort_score SHALL range from 0.0 to 1.0.

#### Scenario: High engagement user
- **WHEN** a user has 5 sessions in a week, average dwell time >60s, and positive reflection scores
- **THEN** comfort_score SHALL be above 0.7

#### Scenario: Low engagement user
- **WHEN** a user has 1 session in a week with minimal interaction
- **THEN** comfort_score SHALL be below 0.3

### Requirement: Activation score computation
The system SHALL compute a weekly activation_score per user based on behavioral outcomes: departure_rate (departed / total sessions), arrival_rate (arrived / departed), completion_rate (reflected / arrived), and repeat_action_rate (users with >1 completed action in the window). Activation_score SHALL range from 0.0 to 1.0.

#### Scenario: High activation user
- **WHEN** a user departed in 4/5 sessions, arrived in 3/4, and reflected in 2/3
- **THEN** activation_score SHALL be above 0.6

#### Scenario: Zero activation
- **WHEN** a user never departed in any session this week
- **THEN** activation_score SHALL be 0.0

### Requirement: Divergence detection
The system SHALL detect comfort-activation divergence when comfort_score increases AND activation_score decreases for 3 or more consecutive weekly windows. When divergence is detected, the system SHALL set a `comfort_loop_risk` flag on the user's behavior state.

#### Scenario: Divergence flagged
- **WHEN** comfort_score has increased for 3 consecutive weeks (0.4 → 0.5 → 0.6)
- **AND** activation_score has decreased for 3 consecutive weeks (0.5 → 0.4 → 0.3)
- **THEN** comfort_loop_risk SHALL be set to true

#### Scenario: Single week fluctuation ignored
- **WHEN** comfort_score increases in one week but activation_score decreases in the same week
- **AND** the previous 2 weeks show no divergence trend
- **THEN** comfort_loop_risk SHALL NOT be set

### Requirement: Divergence response
When comfort_loop_risk is flagged, the system SHALL increase activation-oriented intervention strength by 0.1 for subsequent sessions (e.g., shift from gentle_push toward neutral_suggestion). The system SHALL NOT eliminate comfort-oriented features.

#### Scenario: Activation boost on divergence
- **WHEN** comfort_loop_risk is true for a user
- **AND** the policy engine selects "gentle_push"
- **THEN** the intervention dial SHALL increase action_weight by 0.1 (bounded by policy ceiling)

### Requirement: Calibration minimum data threshold
Reality calibration SHALL NOT activate until a user has at least 30 completed ActionSessions with OutcomeEvaluationRecords. Below this threshold, the system SHALL use default policy weights without calibration adjustments.

#### Scenario: Insufficient data
- **WHEN** a user has 15 completed sessions with outcome records
- **THEN** no calibration adjustments SHALL be applied

#### Scenario: Sufficient data
- **WHEN** a user has 35 completed sessions with outcome records
- **THEN** comfort and activation scores SHALL be computed and divergence detection SHALL be active

### Requirement: Reality calibration is per-user isolated
The system SHALL NOT use one user's calibration data to influence another user's scoring, policy selection, or intervention adjustments.

#### Scenario: Individual calibration isolation
- **WHEN** computing reality calibration for user A
- **THEN** the system SHALL only use outcome records and session data belonging to user A
