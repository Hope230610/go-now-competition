## ADDED Requirements

### Requirement: Unified recommendation score formula
The system SHALL compute a single `RecommendationScore` for each candidate place using the formula:

```
raw_score = (
    affinity_score × 0.25 +
    need_match_score × 0.20 +
    atmosphere_fit × 0.15 +
    preference_weight × 0.15 +
    popularity × 0.10 +
    freshness × 0.10
)
recommendation_score = raw_score × distance_decay × confidence
```

Where `governance_reserve = 0.05` is held for governance weight adjustments (not included in raw_score sum to keep total ≤ 1.0).

#### Scenario: Score computed for well-attributed place
- **WHEN** a place has affinity_score=0.9, need_match_score=0.8, atmosphere_fit=0.85, preference_weight=0.7, popularity=0.6, freshness=0.5, distance_decay=0.95 (500m), confidence=0.9
- **THEN** raw_score = 0.9×0.25 + 0.8×0.20 + 0.85×0.15 + 0.7×0.15 + 0.6×0.10 + 0.5×0.10 = 0.7625, recommendation_score = 0.7625 × 0.95 × 0.9 ≈ 0.652

#### Scenario: Score with zero affinity
- **WHEN** a place has affinity_score=0.0 (no scene association) but need_match_score=0.7 and atmosphere_fit=0.8
- **THEN** the place still receives a non-zero score from other dimensions (it is not excluded, just ranked lower)

### Requirement: Score component definitions
Each score component SHALL be computed as follows:

1. **affinity_score**: From place_scenes.affinity for the matched scene. Default 0.3 for places with emotion labels but no scene association.
2. **need_match_score**: Dot product of user need vector (from EmotionAnalysis.potential_needs) and place need_scores. Range [0.0, 1.0].
3. **atmosphere_fit**: Match between place atmosphere_id and user's desired atmosphere (derived from valence/arousal). Range [0.0, 1.0].
4. **preference_weight**: From preference signal strength for the place's category/atmosphere. Range [0.0, 1.0], default 0.5 for cold-start.
5. **popularity**: Global popularity_score normalized to [0.0, 1.0]. Default 0.3 for new places.
6. **freshness**: Anti-repetition score from RuntimeFreshness. Range [0.0, 1.0], default 0.8 (slight penalty for unknown).

#### Scenario: Cold-start user scoring
- **WHEN** a user has no preference signals (new user)
- **THEN** preference_weight defaults to 0.5 and the score is dominated by affinity, need_match, and atmosphere_fit

#### Scenario: Place without atmosphere
- **WHEN** a place has atmosphere_id=null
- **THEN** atmosphere_fit defaults to 0.5 (neutral) rather than 0.0

### Requirement: Distance decay function
Distance decay SHALL be computed as: `distance_decay = e^(-λ × distance_km)` where λ = 0.3 (configurable). This replaces the separate distance decay implementations in ScenePlaceMatcher and POIRetrievalService.

#### Scenario: Distance decay at 1km
- **WHEN** a place is 1km from the user
- **THEN** distance_decay = e^(-0.3 × 1) ≈ 0.741

#### Scenario: Distance decay at 5km
- **WHEN** a place is 5km from the user
- **THEN** distance_decay = e^(-0.3 × 5) ≈ 0.223

#### Scenario: No user location
- **WHEN** user location is unavailable
- **THEN** distance_decay defaults to 1.0 (no decay applied)

### Requirement: Score explainability
Each `RecommendationScore` SHALL include a `score_breakdown` dictionary with all component values, their weights, and the contribution to the final score. The breakdown SHALL be structured for direct use by the explainability assembler.

#### Scenario: Full score breakdown
- **WHEN** a recommendation score is computed
- **THEN** the result includes score_breakdown: {"affinity": {"value": 0.9, "weight": 0.25, "contribution": 0.225}, "need_match": {"value": 0.8, "weight": 0.20, "contribution": 0.16}, ..., "distance_decay": 0.95, "confidence": 0.9, "final_score": 0.652}

#### Scenario: Explainability for top recommendation
- **WHEN** a place is the top recommendation
- **THEN** the score_breakdown identifies the top 2 contributing dimensions (e.g., "affinity" and "need_match") for use in user-facing explanation

### Requirement: Weight governance
Score weights SHALL be stored in a configuration table (`scoring_weight_config`) with fields: `dimension`, `weight`, `min_bound`, `max_bound`, `updated_at`, `updated_by`. Weight changes SHALL be audit-logged. Total weights SHALL sum to 0.95 (reserving 0.05 for governance adjustments).

#### Scenario: Weight update audited
- **WHEN** an admin changes the affinity weight from 0.25 to 0.20
- **THEN** the change is recorded in the audit log with before/after values and admin identity

#### Scenario: Weight sum validation
- **WHEN** weight updates would cause the total to exceed 0.95
- **THEN** the system rejects the update with a validation error

### Requirement: Unified scorer service
The system SHALL provide an `EmotionSpaceScorer` service that replaces ScoringService, ScenePlaceMatcher's scoring, and POIRetrievalService's ranking. The service SHALL accept: `EmotionAnalysis`, `user_location` (optional), `preference_profile` (optional), `behavioral_state` (optional), and a list of candidate places. It SHALL return a ranked list of `ScoredPlace` objects with full score_breakdown.

#### Scenario: Scorer replaces ScenePlaceMatcher
- **WHEN** the pipeline needs to rank places for a resolved scene
- **THEN** `EmotionSpaceScorer.score_candidates(candidates, emotion_analysis, user_location)` returns the same result set as the old ScenePlaceMatcher but with unified scoring

#### Scenario: Scorer handles missing optional inputs
- **WHEN** no preference_profile is available (cold-start)
- **THEN** the scorer uses default values for preference_weight (0.5) and proceeds with scoring

### Requirement: Adaptive weight extension
The system SHALL support an `AdaptiveScoringService` extension (inheriting from the current adaptive scoring pattern) that adjusts weights based on: (1) user preference signals (preference_weight can increase to 0.25 for established users), (2) behavioral state (affinity_weight increases for hesitant users, freshness_weight increases for repetitive users), (3) governance constraints (no weight may exceed 0.40).

#### Scenario: Hesitant user gets higher affinity weight
- **WHEN** a user's behavioral state is "hesitation" with resistance_level > 0.7
- **THEN** affinity_weight increases from 0.25 to 0.30 (familiar places reduce decision friction) and freshness_weight decreases from 0.10 to 0.05

#### Scenario: Repetitive user gets higher freshness weight
- **WHEN** a user's behavioral state shows archetype_repetition ≥ 3
- **THEN** freshness_weight increases from 0.10 to 0.20 to encourage novelty
