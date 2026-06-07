## ADDED Requirements

### Requirement: Feedback submission endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/feedback` to accept user outcome feedback.

#### Scenario: Successful feedback submission
- **WHEN** frontend sends feedback with `went_out: true, satisfaction: 4, mood_after: "better"`
- **THEN** system creates an `InteractionLog` row with `event_type: "feedback_submitted"`, updates the recommendation's outcome fields, and returns `201 Created`

#### Scenario: Feedback without satisfaction
- **WHEN** frontend sends feedback with `went_out: false` and no satisfaction
- **THEN** system records the feedback with `went_out=false`, `satisfaction=null`, and returns `201 Created`

### Recommendation outcome recording
The system SHALL update `Recommendation` with outcome data when feedback is submitted.

#### Scenario: Positive outcome recorded
- **WHEN** feedback is submitted with `went_out: true, satisfaction: 4`
- **THEN** the recommendation's `went_outcome` becomes `true`, `satisfaction` becomes `4`, `feedback_at` is set to current timestamp, and `feedback_status` becomes `COMPLETED`

#### Scenario: Negative outcome recorded
- **WHEN** feedback is submitted with `went_out: false`
- **THEN** the recommendation's `went_outcome` becomes `false`, `satisfaction` remains `null`, and `feedback_status` becomes `COMPLETED`

### Next-session feedback prompt
The system SHALL include a `pending_feedback` field in the analyze response when the user has an unanswered feedback request from a previous session within 24 hours.

#### Scenario: Pending feedback present
- **WHEN** a user starts a new session and has a recommendation from the last 24 hours with `feedback_status = PENDING`
- **THEN** the analyze response includes `pending_feedback` with the previous session's recommendation item ID, title, location_name, and time elapsed

#### Scenario: No pending feedback
- **WHEN** a user starts a new session with no pending feedback
- **THEN** the analyze response includes `pending_feedback: null`

#### Scenario: Feedback expired
- **WHEN** a pending feedback is older than 24 hours
- **THEN** the system marks it as expired and does not include it in the response

### Frontend feedback prompt display
The frontend SHALL display a non-intrusive feedback prompt at the start of a new session when `pending_feedback` is present.

#### Scenario: Feedback prompt shown
- **WHEN** the analyze response contains `pending_feedback` and the user is on the Home page
- **THEN** the frontend renders a feedback prompt showing the previous recommendation's title and three response buttons

#### Scenario: User taps "很不错"
- **WHEN** the user taps the positive feedback button
- **THEN** the frontend sends `POST /sessions/{id}/feedback` with `went_out: true, satisfaction: 5` and dismisses the prompt

#### Scenario: User taps "一般"
- **WHEN** the user taps the neutral feedback button
- **THEN** the frontend sends `POST /sessions/{id}/feedback` with `went_out: true, satisfaction: 3` and dismisses the prompt

#### Scenario: User taps "没去"
- **WHEN** the user taps the negative feedback button
- **THEN** the frontend sends `POST /sessions/{id}/feedback` with `went_out: false` and dismisses the prompt

#### Scenario: Feedback dismissal does not block flow
- **WHEN** the feedback API call fails after user taps a button
- **THEN** the prompt is dismissed and the user proceeds normally

### Feedback schema validation
The feedback endpoint SHALL validate input fields strictly.

#### Scenario: Missing required fields
- **WHEN** feedback request is missing `went_out` or `recommendation_item_id`
- **THEN** the system returns `422 Unprocessable Entity`

#### Scenario: Invalid satisfaction range
- **WHEN** feedback has `went_out: true` and `satisfaction: 6`
- **THEN** the system returns `422 Unprocessable Entity` (satisfaction must be 1-5)
