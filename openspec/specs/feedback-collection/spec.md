## ADDED Requirements

### Requirement: Feedback submission endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/feedback` to accept user outcome feedback. The system SHALL ALSO accept same-session lightweight reactions via the existing recommendation feedback endpoint `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback` with `source: "same_session_reaction"` in metadata.

#### Scenario: Successful feedback submission
- **WHEN** frontend sends feedback with `went_out: true, satisfaction: 4, mood_after: "better"`
- **THEN** system creates an `InteractionLog` row with `event_type: "feedback_submitted"`, updates the recommendation's outcome fields, and returns `201 Created`

#### Scenario: Feedback without satisfaction
- **WHEN** frontend sends feedback with `went_out: false` and no satisfaction
- **THEN** system records the feedback with `went_out=false`, `satisfaction=null`, and returns `201 Created`

#### Scenario: Same-session reaction triggers feedback tap event
- **WHEN** a same-session reaction is submitted via the recommendation feedback endpoint
- **THEN** the system records a `feedback_tapped` event in `UserBehaviorEvent` with the reaction type, in addition to the `RecommendationFeedback` row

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

## ADDED Requirements (from behavioral-experiment-runtime-v1)

### Requirement: Outcome evaluation attribution linkage
When an outcome evaluation record is created, the system SHALL check for a matching exposure record via the recommendation's session. If an exposure record exists, the system SHALL populate the outcome evaluation record's `attribution_record_id` FK and create a corresponding `attribution_records` row linking the exposure to the outcome evaluation. This linkage SHALL occur automatically within the circulation job's outcome evaluation stage.

#### Scenario: Outcome evaluation with attribution
- **WHEN** a 24h outcome evaluation is computed for a recommendation from session 123 that has an exposure record
- **THEN** an `attribution_records` row is created linking the exposure record to the outcome evaluation, and the outcome evaluation's `attribution_record_id` is populated

#### Scenario: Outcome evaluation without attribution
- **WHEN** a 24h outcome evaluation is computed for a recommendation from a session with no exposure record (pre-experiment or non-experiment session)
- **THEN** the outcome evaluation proceeds normally with `attribution_record_id: null`

### Requirement: Feedback submission with experiment metadata
The feedback submission endpoint SHALL persist experiment attribution metadata alongside the feedback. When feedback is submitted for a recommendation that has an active experiment context, the system SHALL store the experiment variant and dimension in the feedback record for downstream analysis.

#### Scenario: Feedback with experiment context
- **WHEN** feedback is submitted for a recommendation from a session with `experiment_context.variant="high_empathy"`
- **THEN** the feedback record includes `experiment_variant: "high_empathy"` and `experiment_dimension: "EMPATHY_INTENSITY"`

#### Scenario: Feedback without experiment context
- **WHEN** feedback is submitted for a recommendation from a session with no experiment context
- **THEN** the feedback record has `experiment_variant: null` and `experiment_dimension: null`
