## ADDED Requirements

### Requirement: Learning boundary — permitted dimensions
The system SHALL learn signals only from the following categories: environment preference, decision style, recovery pattern, behavioral rhythm. Each signal SHALL map to observable behavior, not inferred disposition.

#### Scenario: Environment preference signals are permitted
- **WHEN** the system extracts `outdoor_affinity` from visit history
- **THEN** this SHALL be treated as a permitted behavioral preference signal

#### Scenario: Recovery pattern signals are permitted
- **WHEN** the system extracts `solitude_recovery` from save patterns during negative emotion states
- **THEN** this SHALL be treated as a permitted recovery pattern signal

### Requirement: Learning boundary — prohibited dimensions
The system SHALL NOT produce, persist, or use signals that constitute personality inference, psychological diagnosis, or emotional manipulation.

#### Scenario: Personality type inference prohibited
- **WHEN** the system processes behavior events
- **THEN** it SHALL NOT produce signals like "introvert_score", "anxiety_level", "depression_risk", or any label constituting personality typing

#### Scenario: Emotional manipulation prohibited
- **WHEN** the system selects an intervention policy
- **THEN** it SHALL NOT use strategies designed to exploit emotional vulnerability (e.g., "increase pressure when user is sad")

#### Scenario: Implicit mental health diagnosis prohibited
- **WHEN** the system interprets behavioral patterns
- **THEN** it SHALL NOT produce labels like "burnout_detected", "loneliness_signal", "social_isolation" or any clinical/medical interpretation

### Requirement: Signal auditability
Every preference signal SHALL be traceable to its source events. The `derived_from` field SHALL contain the list of event IDs that contributed to the signal's current value.

#### Scenario: Signal provenance traceable
- **WHEN** an auditor queries a preference signal
- **THEN** they SHALL be able to trace it back to specific behavior events via `derived_from`

#### Scenario: Interpretation provenance traceable
- **WHEN** an auditor queries a behavioral interpretation
- **THEN** they SHALL be able to see the `evidence_events` list linking to specific behavior events

### Requirement: Signal transparency
The system SHALL NOT use preference signals in ways that are invisible to the scoring/intervention pipeline. Every signal used in scoring SHALL be recorded in the scoring metadata.

#### Scenario: Adaptive weights logged in scoring metadata
- **WHEN** the adaptive scoring engine modifies weights based on preference signals
- **THEN** the `metadata_` field on `RecommendationItem` SHALL contain the full weight adjustment breakdown showing which signals influenced the scoring

#### Scenario: Intervention decisions logged
- **WHEN** the adaptive intervention engine adjusts policy selection based on preference signals
- **THEN** the `PolicyDecision.reasoning` field SHALL include which preference signals contributed to the decision

### Requirement: Signal deletion on user request
The system SHALL support deleting all preference signals for a user upon explicit request.

#### Scenario: Full preference reset
- **WHEN** a user requests preference data deletion
- **THEN** all `PreferenceSignal` rows for that user SHALL be deleted within 24 hours

#### Scenario: Signal deletion clears scoring influence
- **WHEN** preference signals are deleted for a user
- **THEN** subsequent scoring SHALL revert to fixed weights (cold start behavior)

### Requirement: No cross-user inference
The system SHALL NOT use one user's preference signals to influence another user's recommendations.

#### Scenario: Individual signal isolation
- **WHEN** computing scoring for user A
- **THEN** the system SHALL only use preference signals belonging to user A

#### Scenario: No collaborative filtering
- **WHEN** the system processes preference signals
- **THEN** it SHALL NOT aggregate signals across users or derive group-level patterns
