## MODIFIED Requirements

### Requirement: Learning boundary — permitted dimensions
The system SHALL learn signals only from the following categories: environment preference, decision style, recovery pattern, behavioral rhythm, temporal tendency, recovery outcome, behavioral resilience. Each signal SHALL map to observable behavior, not inferred disposition. Longitudinal learning SHALL extend these categories to include multi-timescale preference evolution and recovery cycle modeling.

#### Scenario: Environment preference signals are permitted
- **WHEN** the system extracts `outdoor_affinity` from visit history
- **THEN** this SHALL be treated as a permitted behavioral preference signal

#### Scenario: Recovery pattern signals are permitted
- **WHEN** the system extracts `solitude_recovery` from save patterns during negative emotion states
- **THEN** this SHALL be treated as a permitted recovery pattern signal

#### Scenario: Recovery outcome signals are permitted
- **WHEN** the system computes recovery_velocity from session-pair analysis
- **THEN** this SHALL be treated as a permitted recovery outcome signal

#### Scenario: Temporal tendency signals are permitted
- **WHEN** the system learns evening activity preference from temporal behavior profiling
- **THEN** this SHALL be treated as a permitted temporal tendency signal

### Requirement: Learning boundary — prohibited dimensions
The system SHALL NOT produce, persist, or use signals that constitute personality inference, psychological diagnosis, emotional manipulation, or longitudinal vulnerability profiling.

#### Scenario: Personality type inference prohibited
- **WHEN** the system processes behavior events
- **THEN** it SHALL NOT produce signals like "introvert_score", "anxiety_level", "depression_risk", or any label constituting personality typing

#### Scenario: Emotional manipulation prohibited
- **WHEN** the system selects an intervention policy
- **THEN** it SHALL NOT use strategies designed to exploit emotional vulnerability (e.g., "increase pressure when user is sad")

#### Scenario: Implicit mental health diagnosis prohibited
- **WHEN** the system interprets behavioral patterns
- **THEN** it SHALL NOT produce labels like "burnout_detected", "loneliness_signal", "social_isolation" or any clinical/medical interpretation

#### Scenario: Longitudinal vulnerability profiling prohibited
- **WHEN** the system models recovery cycles over time
- **THEN** it SHALL NOT produce inferences like "user is in depressive episode", "relapse risk increasing", "mental health declining", or any clinical longitudinal assessment

#### Scenario: Addictive optimization prohibited
- **WHEN** the system uses longitudinal patterns to optimize recommendations
- **THEN** it SHALL NOT increase recommendation frequency, urgency, or emotional pressure to maximize engagement or dependency

### Requirement: Signal auditability
Every preference signal SHALL be traceable to its source events. The `derived_from` field SHALL contain the list of event IDs that contributed to the signal's current value. Longitudinal signals SHALL additionally trace to the session pairs or temporal buckets that produced them.

#### Scenario: Signal provenance traceable
- **WHEN** an auditor queries a preference signal
- **THEN** they SHALL be able to trace it back to specific behavior events via `derived_from`

#### Scenario: Interpretation provenance traceable
- **WHEN** an auditor queries a behavioral interpretation
- **THEN** they SHALL be able to see the `evidence_events` list linking to specific behavior events

#### Scenario: Longitudinal signal provenance traceable
- **WHEN** an auditor queries a longitudinal preference signal
- **THEN** they SHALL be able to trace it back to session pairs, temporal buckets, or outcome evaluations that contributed to the signal

### Requirement: Signal transparency
The system SHALL NOT use preference signals in ways that are invisible to the scoring/intervention pipeline. Every signal used in scoring SHALL be recorded in the scoring metadata. Longitudinal signal usage SHALL be additionally recorded with timescale attribution.

#### Scenario: Adaptive weights logged in scoring metadata
- **WHEN** the adaptive scoring engine modifies weights based on preference signals
- **THEN** the `metadata_` field on `RecommendationItem` SHALL contain the full weight adjustment breakdown showing which signals influenced the scoring

#### Scenario: Intervention decisions logged
- **WHEN** the adaptive intervention engine adjusts policy selection based on preference signals
- **THEN** the `PolicyDecision.reasoning` field SHALL include which preference signals contributed to the decision

#### Scenario: Longitudinal signal usage logged with timescale
- **WHEN** the scoring engine uses longitudinal preference signals
- **THEN** the scoring metadata SHALL include which timescale (session/short/medium/long) contributed to each signal's weight

### Requirement: Signal deletion on user request
The system SHALL support deleting all preference signals for a user upon explicit request. This SHALL include all longitudinal preference states, recovery cycle profiles, temporal behavior profiles, outcome evaluation records, and reality calibration records.

#### Scenario: Full preference reset
- **WHEN** a user requests preference data deletion
- **THEN** all `PreferenceSignal` rows for that user SHALL be deleted within 24 hours

#### Scenario: Longitudinal data deletion
- **WHEN** a user requests preference data deletion
- **THEN** all `LongitudinalPreferenceState`, `RecoveryCycleProfile`, `TemporalBehaviorProfile`, and `OutcomeEvaluationRecord` rows for that user SHALL be deleted within 24 hours

#### Scenario: Signal deletion clears scoring influence
- **WHEN** preference signals are deleted for a user
- **THEN** subsequent scoring SHALL revert to fixed weights (cold start behavior)

### Requirement: No cross-user inference
The system SHALL NOT use one user's preference signals to influence another user's recommendations. This SHALL extend to longitudinal profiles, recovery cycle data, temporal patterns, and outcome evaluations.

#### Scenario: Individual signal isolation
- **WHEN** computing scoring for user A
- **THEN** the system SHALL only use preference signals belonging to user A

#### Scenario: No collaborative filtering
- **WHEN** the system processes preference signals
- **THEN** it SHALL NOT aggregate signals across users or derive group-level patterns

#### Scenario: No cross-user longitudinal inference
- **WHEN** the system models longitudinal patterns
- **THEN** it SHALL NOT use one user's recovery cycle profile, temporal behavior profile, or outcome evaluations to influence another user's recommendations

### Requirement: Governance enforcement on longitudinal signals
The system SHALL enforce governance boundaries at three points: (1) signal creation — rejected if dimension is prohibited, (2) signal usage in scoring — rejected if signal was produced by prohibited logic, (3) audit trail — all longitudinal signals SHALL be logged with creation rationale and usage context.

#### Scenario: Prohibited signal rejected at creation
- **WHEN** the longitudinal learning system attempts to create a signal with key `depression_severity`
- **THEN** the governance layer SHALL reject the signal and log a governance_violation event

#### Scenario: Prohibited signal rejected at scoring
- **WHEN** a longitudinal signal somehow bypasses creation checks and enters the scoring pipeline
- **THEN** the governance layer SHALL intercept and reject it at the scoring enforcement point

#### Scenario: Audit trail for all longitudinal signals
- **WHEN** any longitudinal signal is created or used
- **THEN** a governance audit log entry SHALL be created with signal_key, user_id, creation_rationale, and usage_context
