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

### Requirement: Scene-place matching engine
The system SHALL provide a `ScenePlaceMatcher` service that scores places against a resolved scene. The matching score SHALL be computed as:

`match_score = scene_affinity × atmosphere_fit × distance_decay × preference_adjustment`

Where:
- `scene_affinity`: from place_scenes.affinity (0.0 if no association)
- `atmosphere_fit`: computed from contextual_attrs alignment with scene requirements (0.0-1.0)
- `distance_decay`: from PlaceEmotion.distance_decay_factor applied to user distance
- `preference_adjustment`: multiplier from preference learning (0.5-1.5, default 1.0)

#### Scenario: High-scoring place match
- **WHEN** scene is "quiet_recovery" and a nearby cafe has scene_affinity 0.9, atmosphere_fit 0.85, distance_decay factor 0.3 at 500m, preference_adjustment 1.1
- **THEN** match_score = 0.9 × 0.85 × 0.985 × 1.1 ≈ 0.828

#### Scenario: Place without scene association excluded
- **WHEN** scene is "quiet_recovery" and a place has no place_scenes record for this scene
- **THEN** scene_affinity = 0.0 and the place is excluded from results (score < threshold)

#### Scenario: Distance decay applied
- **WHEN** two places have equal scene_affinity and atmosphere_fit but one is 500m away and the other is 3km away
- **THEN** the closer place receives a higher match_score

### Requirement: Place matching result structure
The `ScenePlaceMatcher` SHALL return results as a ranked list of `PlaceMatchResult` objects containing: `place_id`, `scene_id`, `match_score`, `score_breakdown` (JSONB with individual score components), `place_name`, `coordinates`.

#### Scenario: Match results include score breakdown
- **WHEN** scene-place matching produces a result for a cafe
- **THEN** the result includes score_breakdown: {"scene_affinity": 0.9, "atmosphere_fit": 0.85, "distance_decay": 0.985, "preference_adjustment": 1.1}

#### Scenario: Top-N results returned
- **WHEN** matching is called with limit=3
- **THEN** the matcher returns the top 3 places by match_score, excluding scores below 0.2

### Requirement: Atmosphere fit computation
The system SHALL compute atmosphere_fit by comparing a place's `contextual_attrs` against the target scene's requirements. Each scene SHALL define required atmosphere attributes (e.g., quiet_recovery requires atmosphere="quiet" or "serene", crowd_level="empty" or "low"). Fit SHALL be computed as the proportion of matched attributes.

#### Scenario: Perfect atmosphere match
- **WHEN** scene requires atmosphere=["quiet", "serene"] and crowd_level=["empty", "low"]
- **AND** a place has contextual_attrs {"atmosphere": "quiet", "crowd_level": "low"}
- **THEN** atmosphere_fit = 1.0

#### Scenario: Partial atmosphere match
- **WHEN** scene requires atmosphere=["quiet", "serene"] and a place has contextual_attrs {"atmosphere": "cozy"}
- **THEN** atmosphere_fit = 0.5 (1 of 2 required attributes matched partially)
