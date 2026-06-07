## ADDED Requirements

### Requirement: Retention funnel event types
The system SHALL accept three new event types in the `UserBehaviorEvent` whitelist: `session_started`, `feedback_tapped`, and `return_session`. These events SHALL be recorded via the existing `BehaviorEventService.record_event()` pathway.

#### Scenario: session_started event recorded
- **WHEN** the pipeline successfully completes for a user (an `AnalyzeResponse` is returned)
- **THEN** the system records a `UserBehaviorEvent` with `event_type: "session_started"` and `event_data: {"session_id": "<id>", "policy_applied": "<policy>"}`
- **AND** the event is recorded non-blocking (does not delay the API response)

#### Scenario: feedback_tapped event recorded
- **WHEN** the user taps any reaction button on a recommendation card (positive, neutral, or negative)
- **THEN** the frontend calls `BehaviorEventService.record_event()` with `event_type: "feedback_tapped"` and `event_data: {"recommendation_item_id": "<id>", "reaction": "<like|neutral|dislike>"}`
- **AND** the event is recorded alongside the existing `RecommendationFeedback` write

#### Scenario: return_session event recorded
- **WHEN** a user starts a new session and has a `session_started` event from a previous session within the last 7 days
- **THEN** the system records a `UserBehaviorEvent` with `event_type: "return_session"` and `event_data: {"days_since_last_session": <n>, "previous_session_id": "<id>"}`

### Requirement: Retention funnel query endpoint
The system SHALL expose `GET /api/v1/admin/funnel` (admin-only) that returns aggregated funnel metrics: total sessions started, total reactions submitted, total return sessions, and conversion rates between each stage.

#### Scenario: Funnel query returns aggregated data
- **WHEN** an admin calls `GET /api/v1/admin/funnel?days=7`
- **THEN** the system returns `{"sessions_started": 42, "reactions_submitted": 28, "return_sessions": 12, "reaction_rate": 0.67, "return_rate": 0.29}` (or null/0 values if no data)

#### Scenario: Funnel query with no data
- **WHEN** the funnel query returns no matching events for the specified period
- **THEN** the system returns `200 OK` with all values as 0

#### Scenario: Non-admin access denied
- **WHEN** a non-admin user calls the funnel endpoint
- **THEN** the system returns `403 Forbidden`

### Requirement: Funnel event data integrity
Funnel events SHALL be fire-and-forget. Failure to persist a funnel event SHALL NOT affect the user's active session, pipeline response, or any other event in the system.

#### Scenario: Funnel event failure is silent
- **WHEN** the database insert for a `session_started` event fails
- **THEN** the failure is logged but the `AnalyzeResponse` is returned normally to the user

#### Scenario: Concurrent funnel events
- **WHEN** multiple `feedback_tapped` events arrive for the same user within 1 second
- **THEN** each event is persisted independently with server-side timestamps
