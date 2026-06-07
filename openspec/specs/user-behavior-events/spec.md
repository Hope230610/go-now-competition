## ADDED Requirements

### Requirement: Behavior event model
The system SHALL persist user behavior events in a `user_behavior_events` table with fields: `user_id`, `session_id`, `event_type`, `place_id`, `device_id`, `event_data` (JSONB), `created_at`.

#### Scenario: Visit event recorded
- **WHEN** a user visits a recommended place and the frontend calls `POST /sessions/{id}/behaviors` with `event_type: "visit", place_id: 42`
- **THEN** a `UserBehaviorEvent` row is created with `user_id`, `session_id`, `event_type: "visit"`, `place_id: 42`, and server-side `created_at` timestamp

#### Scenario: Save event recorded
- **WHEN** a user saves a place and the frontend calls `POST /sessions/{id}/behaviors` with `event_type: "save", place_id: 42`
- **THEN** a `UserBehaviorEvent` row is created with `event_type: "save"`

#### Scenario: Unsave event recorded
- **WHEN** a user removes a saved place and the frontend calls `POST /sessions/{id}/behaviors` with `event_type: "unsave", place_id: 42`
- **THEN** a `UserBehaviorEvent` row is created with `event_type: "unsave"`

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

### Requirement: Behavior event non-blocking response
The behavior event endpoint SHALL return `202 Accepted` to indicate best-effort persistence.

#### Scenario: Successful event accepted
- **WHEN** a valid behavior event is submitted
- **THEN** the system returns `202 Accepted` with the event ID

#### Scenario: Concurrent events handled
- **WHEN** multiple behavior events arrive for the same user within 1 second
- **THEN** each event is persisted independently; no ordering guarantees beyond timestamp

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

### Requirement: Device identity in behavior events
The system SHALL accept an optional `device_id` field in behavior events for cross-device behavior attribution.

#### Scenario: Event with device_id
- **WHEN** a behavior event includes `device_id: "ios-abc123"`
- **THEN** the event is stored with the device_id; if device_id matches an existing `DeviceIdentity`, the event is linkable

#### Scenario: Event without device_id
- **WHEN** a behavior event omits `device_id`
- **THEN** the event is stored with `device_id: null`
