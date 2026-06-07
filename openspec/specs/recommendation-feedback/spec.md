## ADDED Requirements

### Requirement: Recommendation feedback model
The system SHALL persist per-item explicit/implicit feedback in a `recommendation_feedback` table. The model SHALL include a nullable `selection_context` JSONB field that records the Top-K selection context when feedback is submitted as part of a multi-recommendation selection.

#### Scenario: Feedback with selection context
- **WHEN** a user selects recommendation #2 from a Top-3 list
- **THEN** the feedback record for recommendation #2 SHALL include `selection_context: {selected_rank: 2, total_options: 3, selected_item_id: "...", unselected_item_ids: ["...", "..."], selection_type: "chosen"}`

#### Scenario: Feedback for unselected items
- **WHEN** a user selects recommendation #2 and the system records selection feedback
- **THEN** the system SHALL also create implicit "not_chosen" feedback records for recommendations #1 and #3 with `selection_type: "not_chosen"` and feedback value of 0.2 (skip-equivalent)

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
The system SHALL compute per-user success rates by place type from the last 90 days, consumable by ScoringService. The aggregation SHALL include a new metric: selection rate per rank position, indicating whether users tend to prefer the AI's top-ranked recommendation or diverge.

#### Scenario: Rank selection rate computation
- **WHEN** the feedback aggregator processes selection events from the last 90 days
- **THEN** it SHALL compute: `rank_selection_rate[rank] = count(selected_rank == rank) / count(total_selection_events)` for ranks 1, 2, and 3

#### Scenario: Rank divergence signal
- **WHEN** the rank selection rate for rank 1 drops below 0.5 over a 30-day window
- **THEN** the system SHALL flag this as a `rank_divergence_signal` in the aggregation output, available for adaptive weight tuning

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
The system SHALL expose POST for explicit, POST for implicit, and GET stats endpoints. The explicit feedback endpoint SHALL accept an optional `selection_context` field for Top-K selection events.

#### Scenario: Selection feedback submission
- **WHEN** the frontend submits a selection event via the explicit feedback endpoint
- **THEN** the endpoint SHALL accept `item_id`, `feedback_type: "like"` (selection implies positive), `selection_context: {selected_rank, total_options, unselected_item_ids}`, and persist all records atomically

#### Scenario: Backward-compatible feedback
- **WHEN** the frontend submits feedback without `selection_context`
- **THEN** the endpoint SHALL process the feedback identically to current behavior, with `selection_context` defaulting to null

### Requirement: RecommendationItem response SHALL include visual configuration

The `RecommendationItemResponse` schema SHALL include an optional `visual` field containing a `VisualConfig` object. This field provides the frontend with all data needed to render the EmotionSpacePortal visual area for each recommendation.

**Schema extension:**
```
visual: VisualConfig | None = None
```

When `visual` is `None`, the frontend SHALL fall back to the existing placeholder behavior (gradient background based on activity_type).

#### Scenario: Successful recommendation includes visual config
- **WHEN** the analyze endpoint returns recommendations in `normal` runtime mode
- **THEN** each `RecommendationItemResponse` in the `recommendations` list SHALL include a populated `visual` field with a valid `VisualConfig`
- **AND** the VisualConfig SHALL be consistent with the recommendation's emotion and place context

#### Scenario: Degraded mode omits visual config
- **WHEN** the analyze endpoint returns recommendations in `fallback` or `degraded` runtime mode
- **THEN** the `visual` field SHALL be `None`
- **AND** the frontend SHALL use the fallback placeholder rendering

#### Scenario: Visual config does not break existing API consumers
- **WHEN** an existing frontend version (pre-EmotionSpacePortal) receives a response with `visual` populated
- **THEN** the response SHALL remain valid JSON
- **AND** the extra `visual` field SHALL be safely ignored by consumers that do not parse it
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

## MODIFIED Requirements (from retention-behavioral-loop)

### Requirement: In-card reaction UI (added from tiny-behavioral-loop)
The frontend SHALL render three reaction buttons (positive / neutral / negative) on each recommendation card in the Result page. These buttons SHALL call the existing explicit feedback endpoint and additionally fire `feedback_tapped` events via the behavior event service.

#### Scenario: Reaction button renders on card
- **WHEN** a recommendation card is displayed in the Result page
- **THEN** three reaction buttons are visible: a heart icon (positive), a neutral face icon (neutral), and a dismiss icon (negative)

#### Scenario: Single-tap reaction with visual feedback
- **WHEN** the user taps a reaction button
- **THEN** the tapped button provides immediate visual state change (filled/highlighted) and the API calls fire without blocking the UI

#### Scenario: Reaction records both feedback and behavior event
- **WHEN** the user taps a reaction button on a recommendation card
- **THEN** the frontend calls both `POST /sessions/{id}/recommendations/{item_id}/feedback` (existing endpoint) and `POST /sessions/{id}/behaviors` with `event_type: "feedback_tapped"` (existing endpoint), and both calls are fire-and-forget
