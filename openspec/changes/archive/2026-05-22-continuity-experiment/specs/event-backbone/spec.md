## MODIFIED Requirements

### Requirement: Event taxonomy restriction
The system SHALL accept the following event types: `recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`, `place_collected`, `place_uncollected`, `result_page_viewed`, `scroll_back_detected`, `text_selection_detected`. The first 5 are existing behavioral events; the last 3 are experiment tracking events.

#### Scenario: Allowed event types accepted
- **WHEN** event_type is one of the 8 allowed types
- **THEN** the event is processed normally

#### Scenario: Unknown event type rejected
- **WHEN** event_type is not in the allowed taxonomy
- **THEN** the request is rejected with a validation error

### Requirement: Frontend event emission
The frontend SHALL emit `recommendation_delivered` when the Result page mounts and `recommendation_clicked` when the user taps the primary action button. Additionally, the frontend SHALL emit `result_page_viewed`, `scroll_back_detected`, and `text_selection_detected` for experiment behavioral tracking.

#### Scenario: Delivered event on mount
- **WHEN** the Result page renders with a valid session_id and recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_delivered"`

#### Scenario: Clicked event on button tap
- **WHEN** the user taps the primary action button on the Result page
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_clicked"`

#### Scenario: Page view event on mount
- **WHEN** the Result page renders with valid recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "result_page_viewed"` and `event_data: {"viewed_at": "<ISO timestamp>"}`

#### Scenario: Event failure does not block UI
- **WHEN** an event emission HTTP call fails
- **THEN** the user interface continues normally with no error shown
