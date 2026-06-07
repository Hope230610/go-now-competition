## ADDED Requirements

### Requirement: Deterministic scoring function
The system SHALL compute a deterministic score for each candidate archetype using a fixed weighted sum of pipeline outputs.

#### Scenario: Cold start scoring (no feedback history)
- **WHEN** a user has no feedback history
- **THEN** the score is computed as `0.30 × emotion_match + 0.25 × scenario_fit + 0.10 × 0.5 + 0.15 × context_relevance + 0.20 × diversity` (history_boost defaults to 0.0 contribution)

#### Scenario: Warm scoring (with feedback history)
- **WHEN** a user has 50+ feedbacks and the emotion→scenario pair has 10+ attempts
- **THEN** the score includes a `history_boost` component of up to 0.10 based on success rate

### Scoring step insertion point
The system SHALL execute the scoring step after archetype selection (Step 2.7) and before LLM expression generation (Step 3).

#### Scenario: Scoring rerank selects top candidate
- **WHEN** the pipeline reaches the scoring step with N ranked archetypes from the constraint gate
- **THEN** each archetype receives a computed score, candidates are re-ranked by score, and the highest-scoring archetype becomes the selected candidate for expression generation

#### Scenario: Scoring step is optional (backward compatible)
- **WHEN** no scoring service is provided to the pipeline
- **THEN** the pipeline executes without the scoring step, preserving current behavior

### Score persistence on RecommendationItem
The system SHALL persist computed scores on `RecommendationItem` instead of hardcoded zeros.

#### Scenario: Scores written to database
- **WHEN** the pipeline completes with scoring enabled
- **THEN** each `RecommendationItem` has `emotion_match_score`, `scenario_fit_score`, and `confidence` values computed by the scoring function (not 0.0)

#### Scenario: Scoring metadata in JSONB
- **WHEN** scores are persisted
- **THEN** the `RecommendationItem.metadata_` JSONB field contains the full scoring breakdown (emotion_match, scenario_fit, history_boost, novelty, context_relevance, total)

### Emotion match score computation
The score component `emotion_match` SHALL be derived from the existing `EmotionSpaceMatcher` archetype total_score, normalized to 0.0-1.0.

#### Scenario: High emotion match
- **WHEN** an archetype's space matching score is in the top tier
- **THEN** `emotion_match` is ≥ 0.7

#### Scenario: Low emotion match
- **WHEN** an archetype's space matching score is in the bottom tier
- **THEN** `emotion_match` is ≤ 0.3

### Scenario fit score computation
The score component `scenario_fit` SHALL be derived from the existing `ScenarioOutput.context_confidence`, adjusted by archetype-scenario alignment.

#### Scenario: Scenario aligned with archetype
- **WHEN** the archetype tags include the current scenario type
- **THEN** `scenario_fit` receives a +0.1 boost

#### Scenario: Scenario misaligned with archetype
- **WHEN** the archetype tags do not include the current scenario type
- **THEN** `scenario_fit` is the base context_confidence without boost

### History boost computation
The `history_boost` component SHALL be 0.0 when the user has insufficient feedback data, and ramp to max 0.10 as data accumulates.

#### Scenario: No history data
- **WHEN** the user has fewer than 10 feedbacks for the emotion→scenario pair
- **THEN** `history_boost` is 0.0

#### Scenario: Sufficient history data
- **WHEN** the user has 50+ feedbacks for the emotion→scenario pair with a 70% success rate
- **THEN** `history_boost` is `0.10 × 0.70 = 0.07`

### Diversity enforcement in top-3
The scoring rerank SHALL ensure no two items in the top-3 share the same `activity_type`.

#### Scenario: Diversity rerank
- **WHEN** the top 3 scored candidates include two with the same activity_type
- **THEN** the lower-scored duplicate is replaced by the next-highest-scoring candidate with a different activity_type
