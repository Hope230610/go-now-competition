## ADDED Requirements

### Requirement: Result page view tracking
The frontend SHALL emit a `result_page_viewed` event when the Result page mounts with valid recommendations. The event payload SHALL include `viewed_at` (ISO timestamp from the client).

#### Scenario: Page view event on mount
- **WHEN** the Result page renders with a valid `sessionId` and non-empty recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "result_page_viewed"` and `event_data`: `{"viewed_at": "<ISO timestamp>"}`

#### Scenario: No event on empty results
- **WHEN** the Result page renders with no recommendations
- **THEN** no `result_page_viewed` event is emitted

### Requirement: First interaction timing
The frontend SHALL track the timestamp of the first user interaction on the Result page (any click, scroll, or tap). This timestamp SHALL be sent with the `result_page_viewed` event as `first_interaction_at` if the interaction occurs within the same page session.

#### Scenario: First interaction recorded
- **WHEN** the user taps a recommendation card 3 seconds after the Result page mounts
- **THEN** the `result_page_viewed` event includes `"first_interaction_at": "<timestamp 3s after mount>"`

#### Scenario: No interaction — field absent
- **WHEN** the user views the Result page but takes no action before navigating away
- **THEN** the `result_page_viewed` event does not include `first_interaction_at`

### Requirement: Scroll-back detection
The frontend SHALL detect when the user scrolls up past the motivation card after having scrolled down to the recommendation details. This SHALL emit a `scroll_back_detected` event with `scroll_back_at` timestamp.

#### Scenario: Scroll-back event emitted
- **WHEN** the user scrolls down past the motivation card, then scrolls back up past it
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "scroll_back_detected"` and `event_data`: `{"scroll_back_at": "<ISO timestamp>"}`

#### Scenario: Single scroll-back per session
- **WHEN** the user scrolls back and forth multiple times
- **THEN** only the first scroll-back event is emitted (deduplicated per session)

### Requirement: Text selection tracking
The frontend SHALL detect when the user selects (highlights) text within the recommendation detail area. This SHALL emit a `text_selection_detected` event with the selected text length.

#### Scenario: Text selection event emitted
- **WHEN** the user highlights text in the recommendation reason or description
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "text_selection_detected"` and `event_data`: `{"selected_length": <char_count>, "selected_at": "<ISO timestamp>"}`

#### Scenario: No event on empty selection
- **WHEN** the user taps without selecting text
- **THEN** no `text_selection_detected` event is emitted

### Requirement: Behavioral tracking is non-blocking
All behavioral tracking events SHALL be fire-and-forget. Event emission failures SHALL be silently caught and SHALL NOT affect the user experience, display error messages, or block navigation.

#### Scenario: Event failure is silent
- **WHEN** the event emission HTTP call fails (network error, timeout, 5xx)
- **THEN** the user interface continues normally with no error shown and no retry attempted
