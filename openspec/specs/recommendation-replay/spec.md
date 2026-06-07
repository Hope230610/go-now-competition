## ADDED Requirements

### Requirement: Full recommendation lifecycle replay
The system SHALL support replaying the complete recommendation lifecycle for any session by assembling data from existing tables via session_id.

#### Scenario: Successful replay assembly
- **WHEN** a valid session_id is provided
- **THEN** the replay SHALL include: emotion_analysis, behavior_state_snapshot, intervention_policy, scoring_breakdown, recommendation_items, and feedback_outcome

#### Scenario: Replay with missing data
- **WHEN** a session_id is provided but some components are missing (e.g., no feedback submitted)
- **THEN** the replay SHALL include available components and mark missing ones as null with a "not_available" status

### Requirement: Replay includes scoring breakdown
The replay SHALL include the full scoring breakdown for each recommendation item, showing all score components.

#### Scenario: Scoring breakdown in replay
- **WHEN** a recommendation was scored by ScoringService
- **THEN** the replay item SHALL contain emotion_match, scenario_fit, history_boost (or behavioral_freshness), novelty, context_relevance, diversity_penalty, repetition_penalty, and total score

### Requirement: Replay includes freshness adjustments
The replay SHALL capture the FreshnessAdjustment that was applied during the recommendation cycle.

#### Scenario: Freshness data in replay
- **WHEN** a RecommendationFreshnessService adjustment was computed for the session
- **THEN** the replay SHALL contain repetition_penalty, diversity_boost, novelty_weight, and freshness_score

### Requirement: Replay API endpoint
The system SHALL expose a GET endpoint to retrieve a full replay for a given session.

#### Scenario: Replay retrieval
- **WHEN** GET /api/v1/runtime/replay/{session_id} is called with a valid session_id
- **THEN** the response SHALL contain the complete replay data as JSON

#### Scenario: Replay not found
- **WHEN** GET /api/v1/runtime/replay/{session_id} is called with a non-existent session_id
- **THEN** the response SHALL return 404 with error message "Session not found"

---

## ADDED (behavioral-reality-e2e-testing)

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
