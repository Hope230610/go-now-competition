## ADDED Requirements

### Requirement: Batch replay API
The recommendation replay system SHALL support batch replay of multiple sessions via a single API call for regression testing.

#### Scenario: Batch replay request
- **WHEN** POST /api/v1/runtime/replay/batch is called with a list of session_ids
- **THEN** all sessions SHALL be replayed and a batch result SHALL be returned with per-session outcomes

#### Scenario: Batch replay with partial failures
- **WHEN** a batch replay includes a non-existent session_id
- **THEN** that session SHALL be reported as "not_found" in the batch result
- **THEN** other sessions SHALL still be replayed successfully

### Requirement: Replay delta endpoint
The replay system SHALL expose an endpoint to compare two replays of the same session.

#### Scenario: Delta comparison
- **WHEN** GET /api/v1/runtime/replay/{session_id}/delta?baseline={timestamp1}&target={timestamp2} is called
- **THEN** the response SHALL contain: scoring_deltas (per-component score changes), archetype_changed (boolean), recommendation_diff (items added/removed/changed)

#### Scenario: Delta with no changes
- **WHEN** two identical replays are compared
- **THEN** the delta SHALL contain all-zero scoring deltas and archetype_changed=false

### Requirement: Replay schema validation
The replay system SHALL validate that replay fixtures conform to the expected schema before execution.

#### Scenario: Valid fixture accepted
- **WHEN** a replay fixture contains all required fields (emotion_analysis, behavior_state_snapshot, scoring_context)
- **THEN** the replay SHALL proceed

#### Scenario: Invalid fixture rejected
- **WHEN** a replay fixture is missing the emotion_analysis field
- **THEN** the replay SHALL return a 400 error with "invalid fixture schema" message

### Requirement: Replay fixture registry
The testing system SHALL maintain a registry of replay fixtures in `backend/tests/behavioral_e2e/fixtures/replay_captures.py` with version tracking.

#### Scenario: Fixture version mismatch warning
- **WHEN** a replay fixture's schema_version does not match the current replay API version
- **THEN** a warning SHALL be logged but the replay SHALL still proceed (backward compatibility)

#### Scenario: Fixture freshness check
- **WHEN** a replay fixture is older than 30 days
- **THEN** the test suite SHALL log a "stale fixture" warning
