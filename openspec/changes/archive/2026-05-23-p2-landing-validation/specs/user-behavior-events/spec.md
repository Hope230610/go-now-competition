## MODIFIED Requirements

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
