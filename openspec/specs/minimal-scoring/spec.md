## ADDED Requirements

### Requirement: Deterministic scoring function
The system SHALL compute a deterministic score for each candidate archetype using a weighted sum that includes freshness, fatigue, and preference components. The scoring formula SHALL be: `weight_emotion_match × emotion_match + weight_scenario_fit × scenario_fit + weight_behavioral_freshness × behavioral_freshness + weight_diversity_recovery × diversity_recovery + weight_novelty_elasticity × novelty_elasticity + weight_context_relevance × context_relevance + weight_preference_affinity × preference_affinity + weight_behavioral_alignment × behavioral_alignment + weight_recovery_compatibility × recovery_compatibility + weight_decision_friction × decision_friction - repetition_penalty - fatigue_risk`. When `AdaptiveScoringService` is active, weights SHALL be preference-modulated; when inactive, weights SHALL be the fixed values defined in the base `ScoringService`.

#### Scenario: Cold start scoring (no feedback history)
- **WHEN** a user has no feedback history
- **THEN** the score is computed with behavioral_freshness defaulting to 0.5, repetition_penalty as 0.0, fatigue_risk as 0.0, and all new dimensions defaulting to 0.5

#### Scenario: Warm scoring with freshness adjustment
- **WHEN** a user has feedback history AND FreshnessService detects repetition
- **THEN** the score SHALL include a repetition_penalty of up to 0.15 subtracted from the total

#### Scenario: Adaptive scoring with preference signals
- **WHEN** `AdaptiveScoringService` is active AND the user has preference signals above confidence threshold 0.3
- **THEN** scoring component weights SHALL be adjusted based on preference profile, with total weights normalized to 1.0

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

### Score persistence on RecommendationItem
The system SHALL persist computed scores on `RecommendationItem` instead of hardcoded zeros. When adaptive scoring is active, the `metadata_` JSONB field SHALL include the adaptive weight adjustments.

#### Scenario: Scores written to database
- **WHEN** the pipeline completes with scoring enabled
- **THEN** each `RecommendationItem` has `emotion_match_score`, `scenario_fit_score`, and `confidence` values computed by the scoring function (not 0.0)

#### Scenario: Scoring metadata in JSONB
- **WHEN** scores are persisted
- **THEN** the `RecommendationItem.metadata_` JSONB field contains the full scoring breakdown including all dimensions (emotion_match, scenario_fit, behavioral_freshness, diversity_recovery, novelty_elasticity, context_relevance, preference_affinity, behavioral_alignment, recovery_compatibility, decision_friction, repetition_penalty, fatigue_risk, total)

#### Scenario: Adaptive weight metadata persisted
- **WHEN** adaptive scoring modified weights from defaults
- **THEN** the `RecommendationItem.metadata_` JSONB field SHALL also contain `adaptive_weights` showing the original and adjusted values for each weight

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

### Requirement: Behavioral freshness computation
The `behavioral_freshness` component SHALL replace the former `history_boost`. It combines feedback success rate with diversity entropy and novelty elasticity. Behavioral_freshness SHALL ramp from 0.0 to 0.15 based on data availability, incorporating both historical success and diversity signals.

#### Scenario: No history data
- **WHEN** the user has fewer than 10 feedbacks for the emotion→scenario pair
- **THEN** `behavioral_freshness` is 0.5 (neutral default)

#### Scenario: Sufficient history with diverse pattern
- **WHEN** the user has 50+ feedbacks with diverse place_type distribution AND 70% success rate
- **THEN** `behavioral_freshness` is `0.15 × 0.70 × diversity_entropy = 0.079`

#### Scenario: Sufficient history with collapsed pattern
- **WHEN** the user has 50+ feedbacks concentrated in one place_type AND 80% success rate
- **THEN** `behavioral_freshness` is `0.15 × 0.80 × 0.2 = 0.024` (low diversity suppresses freshness)

### Diversity enforcement in top-3
The scoring rerank SHALL ensure no two items in the top-3 share the same `activity_type`, AND shall apply the FreshnessService's diversity_boost to underrepresented types. Adaptive scoring SHALL NOT override diversity enforcement.

#### Scenario: Diversity rerank with freshness boost
- **WHEN** the top 3 scored candidates include two with the same activity_type AND diversity entropy is low
- **THEN** the lower-scored duplicate is replaced AND the replacement receives the diversity_boost bonus

#### Scenario: Adaptive scoring preserves diversity
- **WHEN** preference signals strongly favor one activity_type
- **THEN** diversity enforcement SHALL still prevent more than 1 of the top-3 sharing the same activity_type

### Requirement: Scoring rerank integrity tracking
The scoring rerank step SHALL participate in the pipeline integrity system by recording its execution state.

#### Scenario: Scoring rerank executed successfully
- **WHEN** the scoring service resolves and produces scored candidates
- **THEN** `context.fallback_used["scoring"]` is `False` and `context.rerank_applied` is `True`

#### Scenario: Scoring rerank not attempted
- **WHEN** the scoring factory is `None` or resolves to `None`
- **THEN** `context.fallback_used["scoring"]` is `True` and `context.rerank_applied` remains `False`
