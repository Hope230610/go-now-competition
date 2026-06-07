## MODIFIED Requirements

### Requirement: Event Instrumentation Requirements
The system SHALL implement behavioral event tracking as defined below. Events SHALL be recorded to the existing `interaction_logs` table via `POST /api/v1/sessions/{session_id}/events`.

#### Scenario: Delivered event recorded
- **WHEN** the backend completes a recommendation for a session
- **THEN** an `InteractionLog` row with `event_type: "recommendation_delivered"` is created and the recommendation `status` becomes `DELIVERED`

#### Scenario: Clicked event recorded
- **WHEN** the user taps the primary action button on the Result page
- **THEN** an `InteractionLog` row with `event_type: "recommendation_clicked"` is created and the recommendation `status` becomes `ACTED_ON`

#### Scenario: Feedback event recorded
- **WHEN** the user submits feedback at the next session
- **THEN** an `InteractionLog` row with `event_type: "feedback_submitted"` is created, the recommendation `feedback_status` becomes `COMPLETED`, and outcome fields are populated

#### Scenario: Event failure is non-blocking
- **WHEN** an event emission or ingestion fails
- **THEN** the user experience is unaffected and no error is shown to the user
