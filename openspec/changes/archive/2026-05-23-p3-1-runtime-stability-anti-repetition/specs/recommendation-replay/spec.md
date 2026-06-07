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
