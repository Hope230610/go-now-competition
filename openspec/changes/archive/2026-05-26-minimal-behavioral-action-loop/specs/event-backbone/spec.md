## MODIFIED Requirements

### Requirement: Event taxonomy restriction
The system SHALL accept the following event types: `recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`, `place_collected`, `place_uncollected`, `result_page_viewed`, `scroll_back_detected`, `text_selection_detected`, `navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection`. The first 8 are existing behavioral and experiment events; the last 6 are action lifecycle events.

#### Scenario: Allowed event types accepted
- **WHEN** event_type is one of the 14 allowed types
- **THEN** the event is processed normally

#### Scenario: Unknown event type rejected
- **WHEN** event_type is not in the allowed taxonomy
- **THEN** the request is rejected with a validation error

### Requirement: Recommendation lifecycle update on click
The system SHALL update `Recommendation.status` to `ACTED_ON` and set `acted_at` when a `recommendation_clicked` event is recorded. Subsequent action lifecycle events SHALL advance the status through action-phase states: `NAVIGATING` → `DEPARTED` → `ARRIVED` / `ACTION_ABANDONED` → `COMPLETED`.

#### Scenario: Click event updates recommendation
- **WHEN** a `recommendation_clicked` event is ingested for a session
- **THEN** the recommendation's `status` becomes `ACTED_ON` and `acted_at` is set to the event timestamp

#### Scenario: Click does not downgrade from COMPLETED
- **WHEN** a `recommendation_clicked` event is ingested for a session whose recommendation already has `status = COMPLETED`
- **THEN** the recommendation status remains `COMPLETED`

#### Scenario: Navigation event advances to NAVIGATING
- **WHEN** a `navigation_opened` event is ingested for a session with `status = ACTED_ON`
- **THEN** the recommendation `status` becomes `NAVIGATING`

#### Scenario: Action abandoned records status
- **WHEN** an `action_abandoned` event is ingested for a session
- **THEN** the recommendation `status` becomes `ACTION_ABANDONED`
