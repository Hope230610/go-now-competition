## ADDED Requirements

### Requirement: Unified recommendation score formula
The system SHALL compute a single `RecommendationScore` from affinity, need match, atmosphere fit, preference, popularity, freshness, distance decay, confidence, AND emotion_tag_fit. The `emotion_tag_fit` component measures alignment between the user's emotional context and the place's `contextual_attrs` from the place emotion tags system.

#### Scenario: Score with emotion tag fit
- **WHEN** a place has `contextual_attrs: {atmosphere: "quiet", crowd_level: "sparse", setting: "nature"}` and the user's consensus emotion is "anxious" with need_vector showing high recovery
- **THEN** the `emotion_tag_fit` component SHALL score above 0.7 (quiet + sparse + nature strongly supports anxiety recovery), contributing to the final `RecommendationScore`

#### Scenario: Score without place emotion tags
- **WHEN** a place has no `contextual_attrs` or empty `contextual_attrs`
- **THEN** the `emotion_tag_fit` component SHALL default to 0.5 (neutral) and the score SHALL degrade gracefully using other components

### Requirement: Score component definitions
The system SHALL define how each of the seven score dimensions is computed, with defaults for cold-start and missing data. The `emotion_tag_fit` dimension SHALL be computed as the weighted average of sub-scores for atmosphere match, crowd level match, setting match, and noise level match, each derived from the user's emotional needs and the place's `contextual_attrs`.

#### Scenario: Emotion tag fit computation
- **WHEN** computing `emotion_tag_fit` for a user with emotion "anxious" (high recovery need) and a place with `contextual_attrs`
- **THEN** the system SHALL: (1) map "anxious" to need preferences (prefers quiet, sparse, nature, low_noise), (2) score each contextual_attr dimension against preferences (0.0-1.0), (3) compute weighted average with configurable per-dimension weights

#### Scenario: Cold-start emotion tag fit
- **WHEN** no user preference history exists
- **THEN** the system SHALL use emotion-to-need defaults from the emotion taxonomy for `emotion_tag_fit` computation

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
The system SHALL adjust weights based on user preference signals, behavioral state, and governance constraints (no weight above 0.40). The `emotion_tag_fit` weight SHALL be adjustable within the same governance constraints, with a default weight of 0.12.

#### Scenario: Emotion tag fit weight governance
- **WHEN** weight governance processes the `emotion_tag_fit` weight
- **THEN** it SHALL enforce the same constraints as other components: weight between 0.0 and 0.40, total weight sum at 0.95, and audit-log any weight changes

#### Scenario: Feedback-driven weight adjustment
- **WHEN** a user consistently selects recommendations where `emotion_tag_fit` was the dominant differentiator (top-scoring component in score_breakdown)
- **THEN** the adaptive weight system MAY increase the `emotion_tag_fit` weight by up to 0.03 per feedback cycle, subject to governance constraints
