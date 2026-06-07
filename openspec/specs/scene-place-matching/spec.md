## ADDED Requirements

### Requirement: Place-scene association model
The system SHALL maintain a `place_scenes` junction table that associates places with scenes. Each record SHALL have: `place_id` (FK to places), `scene_id` (FK to scenes), `affinity` (float, 0.0-1.0, how well this place fits this scene), `source` (enum: seed/inferred/feedback), `created_at`.

#### Scenario: Place associated with multiple scenes
- **WHEN** a quiet cafe is associated with scene "quiet_recovery" (affinity 0.9) and "focus_session" (affinity 0.7)
- **THEN** both associations are persisted and the cafe appears in place matching for both scenes

#### Scenario: Place with no scene associations
- **WHEN** a newly ingested POI has no scene associations
- **THEN** the place is excluded from scene-based matching until associations are created

### Requirement: Behavior affordance model
The system SHALL maintain a `behavior_affordances` table that defines what behaviors a place supports. Each record SHALL have: `place_id` (FK to places), `affordance_type` (enum: solo_sit/quiet_eat/walk_through/browse_social/study_work/photograph/rest_nap), `confidence` (float, 0.0-1.0), `source` (enum: seed/inferred/feedback).

#### Scenario: Place with multiple affordances
- **WHEN** a library has affordances "study_work" (0.95), "solo_sit" (0.85), "rest_nap" (0.3)
- **THEN** the library is eligible for scenes requiring any of these affordances

#### Scenario: Affordance sourced from POI category
- **WHEN** a POI with category "图书馆" is ingested
- **THEN** the system creates affordance records "study_work" and "solo_sit" from the category-to-affordance mapping table

## MODIFIED Requirements

### Requirement: Scene-place matching engine
The system SHALL provide a `ScenePlaceMatcher` service that scores places against a resolved scene. The matching score SHALL be computed using the unified `EmotionSpaceScorer` formula instead of the previous multiplicative model. The scorer SHALL accept scene context (scene_id, atmosphere_requirements, need_dimensions) and return `ScoredPlace` objects with full score_breakdown.

The unified formula is:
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

Where:
- `affinity_score`: from place_scenes.affinity (0.0 if no association), default 0.3 for places with emotion labels
- `need_match_score`: dot product of scene.need_dimensions and place.need_scores
- `atmosphere_fit`: match between place.atmosphere_id and scene.atmosphere_requirements
- `distance_decay`: e^(-0.3 × distance_km), default 1.0 if no user location

#### Scenario: High-scoring place match
- **WHEN** scene is "quiet_recovery" (atmosphere_requirements=["safety"], need_dimensions={"recovery": 0.9}) and a nearby cafe has affinity 0.9, atmosphere "safety_quiet", need_scores {"recovery": 0.85}, distance 500m
- **THEN** the cafe receives a recommendation_score with affinity_score=0.9, need_match_score=0.765 (0.9x0.85), atmosphere_fit=1.0, distance_decay=0.985

#### Scenario: Place without scene association
- **WHEN** scene is "quiet_recovery" and a place has no place_scenes record
- **THEN** affinity_score defaults to 0.3 (if place has emotion labels) or 0.0 (if no emotion data), and the place is ranked lower but not excluded

#### Scenario: Distance decay applied
- **WHEN** two places have equal affinity, need_match, and atmosphere_fit but one is 500m away and the other is 3km away
- **THEN** the closer place receives a higher recommendation_score due to distance_decay

### Requirement: Place matching result structure
The `ScenePlaceMatcher` SHALL return results as a ranked list of `ScoredPlace` objects containing: `place_id`, `scene_id`, `recommendation_score`, `score_breakdown` (JSONB with all component values, weights, and contributions), `place_name`, `coordinates`, `atmosphere_id`, `need_scores`. The `score_breakdown` dict MUST include `price_level` and `weather_suitability` keys so that downstream filters in CandidateRetriever can consume them.

#### Scenario: score_breakdown includes price_level
- **WHEN** ScenePlaceMatcher scores a POI with price_tier="$$"
- **THEN** score_breakdown MUST contain key "price_level" with value 2 (numeric mapping of "$"→1, "$$"→2, "$$$"→3, default→2)

#### Scenario: score_breakdown includes weather_suitability
- **WHEN** ScenePlaceMatcher scores a POI that is indoor
- **THEN** score_breakdown MUST contain key "weather_suitability" with value based on indoor_outdoor tag (indoor→0.9, outdoor→0.5, mixed→0.7, unknown→0.6)

#### Scenario: Match results include full score breakdown
- **WHEN** scene-place matching produces a result for a cafe
- **THEN** the result includes score_breakdown: {"affinity": {"value": 0.9, "weight": 0.25, "contribution": 0.225}, "need_match": {"value": 0.765, "weight": 0.20, "contribution": 0.153}, "atmosphere_fit": {"value": 1.0, "weight": 0.15, "contribution": 0.15}, ..., "distance_decay": 0.985, "confidence": 0.9, "final_score": 0.652}

#### Scenario: Top-N results returned
- **WHEN** matching is called with limit=3
- **THEN** the matcher returns the top 3 places by recommendation_score, excluding scores below 0.15

### Requirement: Atmosphere fit computation
The system SHALL compute atmosphere_fit by comparing a place's `atmosphere_id` against the target scene's `atmosphere_requirements`. If the place's atmosphere group appears in the scene's requirements, atmosphere_fit = 1.0. If the place has secondary atmospheres matching the requirements, atmosphere_fit = primary_match x 0.8 + secondary_match x 0.2. If no atmosphere is classified, atmosphere_fit defaults to 0.5.

#### Scenario: Perfect atmosphere match
- **WHEN** scene requires atmosphere ["safety"] and a place has atmosphere_id "safety_quiet" (group=safety)
- **THEN** atmosphere_fit = 1.0

#### Scenario: Secondary atmosphere match
- **WHEN** scene requires atmosphere ["release"] and a place has atmosphere_id "safety_quiet" (group=safety) with secondary_atmospheres [{"atmosphere_id": "release_nature", "weight": 0.4}]
- **THEN** atmosphere_fit = 0.0 x 0.8 + 0.4 x 0.2 = 0.08 (low but non-zero)

#### Scenario: No atmosphere classification
- **WHEN** a place has atmosphere_id=null
- **THEN** atmosphere_fit defaults to 0.5 (neutral)
