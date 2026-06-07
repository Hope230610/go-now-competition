## MODIFIED Requirements

### Requirement: Behavior event types
The system SHALL accept the following event types: `"visit"`, `"save"`, `"unsave"`, `"click_through"`, `"dwell"`, `"dismiss"`. Behavior events SHALL serve as input to the preference signal extraction pipeline.

#### Scenario: Valid event type accepted
- **WHEN** a request includes `event_type: "dwell"`
- **THEN** the system accepts the event and returns `202 Accepted`

#### Scenario: Invalid event type rejected
- **WHEN** a request includes `event_type: "unknown_action"`
- **THEN** the system returns `422 Unprocessable Entity`

#### Scenario: Event triggers signal extraction
- **WHEN** a behavior event is persisted successfully
- **THEN** the system SHALL enqueue a signal extraction job (non-blocking) for the event's user_id

### Requirement: Behavior event atomicity
Each behavior event write SHALL be an atomic database insert. The system SHALL NOT require multi-table transactions for a single behavior event.

#### Scenario: Single insert per event
- **WHEN** a behavior event is submitted
- **THEN** exactly one row is inserted into `user_behavior_events` in a single atomic operation

#### Scenario: Event write failure does not block user
- **WHEN** the database insert fails
- **THEN** the system returns `500 Internal Server Error` but the failure is logged and does not affect the user's active session or pipeline execution

### Requirement: Behavior events are user-scoped queryable
The system SHALL support querying behavior events by `user_id` with optional filters for `event_type`, `place_id`, and date range. The query endpoint SHALL be accessible at `GET /sessions/{session_id}/behaviors/user/{user_id}` and return paginated results.

#### Scenario: Query user's visit history
- **WHEN** a request queries `GET /sessions/{session_id}/behaviors/user/{user_id}?event_type=visit`
- **THEN** the system returns all visit events for that user, ordered by `created_at` descending, paginated at 50 per page

#### Scenario: Query with date range filter
- **WHEN** a request queries with `date_from=2026-05-01&date_to=2026-05-23`
- **THEN** only events within that date range are returned

#### Scenario: Query endpoint returns 200 with empty list
- **WHEN** a query returns no matching events
- **THEN** the system returns `200 OK` with an empty list and pagination metadata
