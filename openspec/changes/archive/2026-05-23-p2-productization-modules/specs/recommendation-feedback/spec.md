## ADDED Requirements

### Requirement: Recommendation feedback model
The system SHALL persist per-item recommendation feedback in a `recommendation_feedback` table with fields: `user_id`, `session_id`, `recommendation_item_id`, `feedback_type` (explicit/implicit), `feedback_action`, `feedback_value` (numeric), `dwell_seconds` (nullable), `metadata_` (JSONB), `created_at`.

#### Scenario: Explicit like feedback
- **WHEN** a user taps "like" on a recommendation item and the frontend calls `POST /sessions/{id}/recommendations/{item_id}/feedback` with `feedback_action: "like"`
- **THEN** a `RecommendationFeedback` row is created with `feedback_type: "explicit"`, `feedback_action: "like"`, `feedback_value: 1.0`

#### Scenario: Explicit dislike feedback
- **WHEN** a user taps "dislike" on a recommendation item
- **THEN** a `RecommendationFeedback` row is created with `feedback_type: "explicit"`, `feedback_action: "dislike"`, `feedback_value: 0.0`

#### Scenario: Explicit skip feedback
- **WHEN** a user swipes past a recommendation without interacting
- **THEN** a `RecommendationFeedback` row is created with `feedback_type: "explicit"`, `feedback_action: "skip"`, `feedback_value: 0.2`

### Requirement: Implicit feedback signals
The system SHALL accept implicit feedback signals including click-through and dwell time via a dedicated endpoint.

#### Scenario: Click-through implicit feedback
- **WHEN** a user taps a recommendation item to view details and the frontend calls `POST /sessions/{id}/recommendations/{item_id}/implicit` with `feedback_action: "click_through"`
- **THEN** a `RecommendationFeedback` row is created with `feedback_type: "implicit"`, `feedback_action: "click_through"`, `feedback_value: 0.5`

#### Scenario: Dwell time implicit feedback
- **WHEN** a user views a recommendation detail for 30 seconds and the frontend calls the implicit endpoint with `feedback_action: "dwell", dwell_seconds: 30`
- **THEN** a `RecommendationFeedback` row is created with `dwell_seconds: 30` and `feedback_value` computed as `min(dwell_seconds / 60, 1.0)`

#### Scenario: Short dwell below threshold
- **WHEN** a dwell event reports `dwell_seconds: 2` (below the 3-second minimum threshold)
- **THEN** the system discards the event and does not persist it

### Requirement: Feedback value normalization
All feedback values SHALL be normalized to a 0.0–1.0 scale. Explicit feedback maps directly: `like=1.0`, `dislike=0.0`, `skip=0.2`. Implicit feedback uses dwell-based normalization.

#### Scenario: Explicit feedback value consistency
- **WHEN** multiple explicit feedbacks are submitted for the same item
- **THEN** each feedback retains its own `feedback_value`; no aggregation occurs at write time

#### Scenario: Implicit feedback value computation
- **WHEN** a dwell event has `dwell_seconds: 45`
- **THEN** `feedback_value = min(45/60, 1.0) = 0.75`

### Requirement: Feedback aggregation for scoring
The system SHALL provide an aggregation endpoint that computes success rates from accumulated feedback, consumable by `ScoringService`.

#### Scenario: Aggregate success rate by place type
- **WHEN** the system aggregates feedback for activity_type "outdoor" across all sessions for a user
- **THEN** the result is `success_rate = count(went_out=True OR feedback_value >= 0.5) / total_feedback_count` and `place_type_success["outdoor"] = success_rate`

#### Scenario: Insufficient data for aggregation
- **WHEN** a user has fewer than 10 feedbacks for a given activity_type
- **THEN** the aggregation returns no entry for that activity_type (ScoringService defaults to 0.0 history_boost)

#### Scenario: Aggregation time window
- **WHEN** the system aggregates feedback
- **THEN** only feedback from the last 90 days is included in the computation

### Requirement: Feedback deduplication
The system SHALL allow multiple feedbacks per recommendation item per user but SHALL flag duplicate explicit feedbacks of the same type within a 24-hour window.

#### Scenario: Unique feedback accepted
- **WHEN** a user submits "like" feedback for item X
- **THEN** the feedback is persisted normally

#### Scenario: Duplicate explicit feedback within 24h
- **WHEN** a user submits "like" feedback for item X again within 24 hours
- **THEN** the system accepts the feedback but sets `metadata_.is_duplicate: true`

#### Scenario: Feedback after 24h not flagged
- **WHEN** a user submits "like" feedback for item X more than 24 hours after the first "like"
- **THEN** the feedback is persisted without duplicate flagging

### Requirement: Recommendation feedback API endpoints
The system SHALL expose:
- `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback` for explicit feedback
- `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/implicit` for implicit feedback
- `GET /api/v1/users/{user_id}/feedback/stats` for aggregated feedback statistics

#### Scenario: Explicit feedback endpoint returns 201
- **WHEN** a valid explicit feedback request is submitted
- **THEN** the system returns `201 Created` with the feedback ID

#### Scenario: Implicit feedback endpoint returns 202
- **WHEN** a valid implicit feedback request is submitted
- **THEN** the system returns `202 Accepted`

#### Scenario: Feedback stats endpoint returns aggregated data
- **WHEN** `GET /api/v1/users/{user_id}/feedback/stats` is called
- **THEN** the system returns `total_feedbacks`, `success_rate`, and `place_type_success` breakdown

#### Scenario: Invalid recommendation_item_id
- **WHEN** feedback references a `recommendation_item_id` that does not exist
- **THEN** the system returns `404 Not Found`
