## MODIFIED Requirements

### Requirement: History boost computation
The `history_boost` component SHALL be 0.0 when the user has insufficient feedback data, and ramp to max 0.10 as data accumulates. Feedback data SHALL be sourced from both session-level feedback (`Recommendation.went_outcome`) and per-item feedback (`RecommendationFeedback`), with per-item feedback weighted at 0.3x for implicit signals and 1.0x for explicit signals.

#### Scenario: No history data
- **WHEN** the user has fewer than 10 feedbacks for the emotion→scenario pair
- **THEN** `history_boost` is 0.0

#### Scenario: Sufficient history data from explicit feedback
- **WHEN** the user has 50+ explicit feedbacks for the emotion→scenario pair with a 70% success rate
- **THEN** `history_boost` is `0.10 × 0.70 = 0.07`

#### Scenario: Mixed explicit and implicit feedback
- **WHEN** the user has 30 explicit feedbacks (80% success) and 40 implicit feedbacks (60% success) for the activity_type
- **THEN** the aggregated success rate is `(30 × 1.0 × 0.80 + 40 × 0.3 × 0.60) / (30 × 1.0 + 40 × 0.3) = 0.714`, and `history_boost = 0.10 × 0.714 = 0.071`

#### Scenario: Only implicit feedback available
- **WHEN** the user has 20 implicit feedbacks with 65% click-through success
- **THEN** the aggregated success rate is `0.65 × 0.3 = 0.195`, which is below the MIN_DATA_POINTS threshold for full contribution, so `history_boost` ramps proportionally

### Requirement: Scoring step insertion point
The system SHALL execute the scoring step after archetype selection (Step 2.7) and before LLM expression generation (Step 3). When scoring rerank fails or is skipped, the system SHALL record the failure in `context.fallback_used["scoring"]`.

#### Scenario: Scoring rerank selects top candidate
- **WHEN** the pipeline reaches the scoring step with N ranked archetypes from the constraint gate
- **THEN** each archetype receives a computed score, candidates are re-ranked by score, and the highest-scoring archetype becomes the selected candidate for expression generation

#### Scenario: Scoring step is optional (backward compatible)
- **WHEN** no scoring service is provided to the pipeline
- **THEN** the pipeline executes without the scoring step, preserving current behavior

#### Scenario: Scoring rerank failure is tracked
- **WHEN** the scoring service raises an exception or returns None
- **THEN** `context.fallback_used["scoring"]` is set to `True` and the pipeline continues with the pre-rerank selection
