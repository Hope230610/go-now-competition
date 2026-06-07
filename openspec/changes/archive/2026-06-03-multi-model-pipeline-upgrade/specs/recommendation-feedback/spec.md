## MODIFIED Requirements

### Requirement: Recommendation feedback model
The system SHALL persist per-item explicit/implicit feedback in a `recommendation_feedback` table. The model SHALL include a nullable `selection_context` JSONB field that records the Top-K selection context when feedback is submitted as part of a multi-recommendation selection.

#### Scenario: Feedback with selection context
- **WHEN** a user selects recommendation #2 from a Top-3 list
- **THEN** the feedback record for recommendation #2 SHALL include `selection_context: {selected_rank: 2, total_options: 3, selected_item_id: "...", unselected_item_ids: ["...", "..."], selection_type: "chosen"}`

#### Scenario: Feedback for unselected items
- **WHEN** a user selects recommendation #2 and the system records selection feedback
- **THEN** the system SHALL also create implicit "not_chosen" feedback records for recommendations #1 and #3 with `selection_type: "not_chosen"` and feedback value of 0.2 (skip-equivalent)

### Requirement: Recommendation feedback API endpoints
The system SHALL expose POST for explicit, POST for implicit, and GET stats endpoints. The explicit feedback endpoint SHALL accept an optional `selection_context` field for Top-K selection events.

#### Scenario: Selection feedback submission
- **WHEN** the frontend submits a selection event via the explicit feedback endpoint
- **THEN** the endpoint SHALL accept `item_id`, `feedback_type: "like"` (selection implies positive), `selection_context: {selected_rank, total_options, unselected_item_ids}`, and persist all records atomically

#### Scenario: Backward-compatible feedback
- **WHEN** the frontend submits feedback without `selection_context`
- **THEN** the endpoint SHALL process the feedback identically to current behavior, with `selection_context` defaulting to null

### Requirement: Feedback aggregation for scoring
The system SHALL compute per-user success rates by place type from the last 90 days, consumable by ScoringService. The aggregation SHALL include a new metric: selection rate per rank position, indicating whether users tend to prefer the AI's top-ranked recommendation or diverge.

#### Scenario: Rank selection rate computation
- **WHEN** the feedback aggregator processes selection events from the last 90 days
- **THEN** it SHALL compute: `rank_selection_rate[rank] = count(selected_rank == rank) / count(total_selection_events)` for ranks 1, 2, and 3

#### Scenario: Rank divergence signal
- **WHEN** the rank selection rate for rank 1 drops below 0.5 over a 30-day window
- **THEN** the system SHALL flag this as a `rank_divergence_signal` in the aggregation output, available for adaptive weight tuning
