## MODIFIED Requirements

### Requirement: Event taxonomy restriction
The system SHALL accept 5 event types: `recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`, `place_collected`, `place_uncollected`.

#### Scenario: Allowed event types accepted
- **WHEN** event_type is one of the 5 allowed types
- **THEN** the event is processed normally

#### Scenario: Unknown event type rejected
- **WHEN** event_type is not in the allowed taxonomy
- **THEN** the request is rejected with a validation error

#### Scenario: place_collected event ingestion
- **WHEN** frontend sends `POST /sessions/{id}/events` with `event_type: "place_collected"` and `event_data: {"place_id": "poi_123"}`
- **THEN** system creates an `InteractionLog` row with event type, session_id, and event_data, and returns `202 Accepted`

#### Scenario: place_uncollected event ingestion
- **WHEN** frontend sends `POST /sessions/{id}/events` with `event_type: "place_uncollected"` and `event_data: {"place_id": "poi_123"}`
- **THEN** system creates an `InteractionLog` row with event type, session_id, and event_data, and returns `202 Accepted`
