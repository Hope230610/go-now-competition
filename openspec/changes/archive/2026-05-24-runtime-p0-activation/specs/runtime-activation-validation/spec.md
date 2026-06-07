## ADDED Requirements

### Requirement: Runtime activation replay test
The system SHALL include an integration test that validates the complete behavioral runtime closed loop by simulating multi-day user behavior and asserting adaptation in output.

#### Scenario: Cold start produces neutral defaults
- **WHEN** a new user (no behavior state, no preference signals) triggers the behavior control pipeline
- **THEN** behavior probability SHALL be 0.5 (cold_start), policy SHALL be neutral_suggestion, and recommendation SHALL use emotion-only scoring

#### Scenario: Post-feedback state enables real estimation
- **WHEN** a user with a `UserBehaviorState` record (from prior feedback) triggers the behavior control pipeline
- **THEN** behavior probability SHALL use actual momentum, fatigue, and success_signal values (not cold-start defaults)

#### Scenario: Intervention dial produces valid profile after fixes
- **WHEN** the intervention dial is called with a valid PolicyDecision and emotion output
- **THEN** it SHALL return a valid InterventionProfile with non-None strength, empathy_weight, and action_weight

#### Scenario: Anti-loop detection activates during repetition
- **WHEN** a simulated user receives the same archetype recommendation 3+ times consecutively
- **THEN** the observatory SHALL detect a recommendation loop signal with severity > 0
