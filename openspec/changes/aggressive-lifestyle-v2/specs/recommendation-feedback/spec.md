## ADDED Requirements

### Requirement: Arrival feedback loop
The recommendation feedback system SHALL automatically generate a feedback signal when a user confirms arrival at a recommended place, closing the action→feedback loop without requiring explicit user feedback.

#### Scenario: Arrival auto-feedback
- **WHEN** an ActionSession transitions to ARRIVED state
- **THEN** the system creates an implicit RecommendationFeedback record with `feedback_type: "implicit"`, `feedback_action: "arrived"`, `feedback_value: 0.8` for the associated recommendation item

#### Scenario: Arrival triggers preference update
- **WHEN** arrival auto-feedback is created
- **THEN** the PreferenceSignal for the associated scene type is updated via EMA aggregation with the arrival success signal

### Requirement: Abandonment feedback signal
The recommendation feedback system SHALL generate a negative feedback signal when an action session is abandoned.

#### Scenario: Abandonment auto-feedback
- **WHEN** an ActionSession transitions to ABANDONED state
- **THEN** the system creates an implicit RecommendationFeedback record with `feedback_type: "implicit"`, `feedback_action: "abandoned"`, `feedback_value: 0.1`

#### Scenario: Abandonment affects preference
- **WHEN** abandonment auto-feedback is created
- **THEN** the PreferenceSignal for the associated scene type is updated with the negative signal, reducing the scene's preference weight
