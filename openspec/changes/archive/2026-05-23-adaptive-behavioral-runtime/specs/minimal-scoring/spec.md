## MODIFIED Requirements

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

### Requirement: Score persistence on RecommendationItem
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

### Requirement: Diversity enforcement in top-3
The scoring rerank SHALL ensure no two items in the top-3 share the same `activity_type`, AND shall apply the FreshnessService's diversity_boost to underrepresented types. Adaptive scoring SHALL NOT override diversity enforcement.

#### Scenario: Diversity rerank with freshness boost
- **WHEN** the top 3 scored candidates include two with the same activity_type AND diversity entropy is low
- **THEN** the lower-scored duplicate is replaced AND the replacement receives the diversity_boost bonus

#### Scenario: Adaptive scoring preserves diversity
- **WHEN** preference signals strongly favor one activity_type
- **THEN** diversity enforcement SHALL still prevent more than 1 of the top-3 sharing the same activity_type
