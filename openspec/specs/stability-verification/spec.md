## ADDED Requirements

### Requirement: System handles consecutive requests
The system SHALL process multiple consecutive requests without crashes or unhandled errors.

#### Scenario: Five consecutive successful requests
- **WHEN** 5 requests are sent to `/api/v1/sessions/analyze` with different input texts
- **THEN** all 5 return HTTP 200
- **THEN** no container restarts occur during the test

#### Scenario: No unhandled exceptions in logs
- **WHEN** the stability test completes
- **THEN** the backend logs contain no `ERROR` or `CRITICAL` level entries related to unhandled exceptions

### Requirement: Safety kernel activates correctly
The safety kernel SHALL enforce rate limits and session budgets.

#### Scenario: Rate limiter activates
- **WHEN** requests exceed the configured rate limit threshold
- **THEN** subsequent requests receive HTTP 429 responses
- **THEN** the safety_states table records the rate limit event

#### Scenario: Session budget enforced
- **WHEN** a session reaches `SESSION_BUDGET` LLM call limit (default 10)
- **THEN** further LLM calls in that session are blocked
- **THEN** the response indicates budget exceeded

### Requirement: Database records are consistent
The system SHALL maintain referential integrity across all pipeline tables.

#### Scenario: Foreign key integrity after stability test
- **WHEN** the stability test completes
- **THEN** all records in recommendation_items reference valid recommendation IDs
- **THEN** all records in emotion_analyses reference valid session IDs
- **THEN** no orphan records exist in any pipeline table
