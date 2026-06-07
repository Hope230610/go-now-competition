## ADDED Requirements

### Requirement: Feedback record scene context
The `recommendation_feedback` table SHALL include `scene_id` (nullable string, FK to scenes) and `reasoning_chain` (nullable JSONB) fields. These fields SHALL be populated from the recommendation item's reasoning chain at feedback creation time.

#### Scenario: Feedback with scene context
- **WHEN** a user provides "like" feedback on a recommendation linked to scene "quiet_recovery"
- **THEN** the feedback record includes `scene_id: "quiet_recovery"` and `reasoning_chain` copied from the recommendation item

#### Scenario: Backward-compatible feedback without scene
- **WHEN** feedback is submitted for a recommendation generated before Reality Layer V1 (no reasoning_chain)
- **THEN** the feedback record has `scene_id: null` and `reasoning_chain: null`

### Requirement: Scene-level feedback aggregation
The system SHALL provide scene-level feedback aggregation that computes per-scene success rates. The aggregation SHALL group feedback by `scene_id` and compute: `scene_success_rate = count(positive_feedback) / count(total_feedback)` for each scene with at least 5 feedback records.

#### Scenario: Scene success rate computation
- **WHEN** scene "quiet_recovery" has 20 feedback records with 16 positive (value >= 0.5)
- **THEN** the scene success rate is 0.8

#### Scenario: Insufficient scene feedback
- **WHEN** scene "urban_escape" has only 3 feedback records
- **THEN** no scene success rate is computed for "urban_escape" (below minimum threshold)

### Requirement: Scene feedback API endpoint
The system SHALL expose `GET /api/v1/users/{user_id}/feedback/scene-stats` that returns per-scene aggregated feedback statistics including: `scene_id`, `scene_name`, `total_feedbacks`, `positive_rate`, `avg_dwell_seconds`.

#### Scenario: Scene stats returned
- **WHEN** `GET /api/v1/users/{user_id}/feedback/scene-stats` is called
- **THEN** the response contains an array of scene-level statistics for scenes with >= 5 feedbacks

#### Scenario: No scene feedback available
- **WHEN** the user has no feedback records with scene_id populated
- **THEN** the response returns an empty array
