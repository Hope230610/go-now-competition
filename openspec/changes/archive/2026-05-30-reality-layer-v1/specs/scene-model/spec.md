## ADDED Requirements

### Requirement: Scene entity definition
The system SHALL maintain a `scenes` table as the core intermediate layer between emotion analysis and place selection. Each Scene SHALL have: `scene_id` (string, unique), `name_zh` (Chinese display name), `name_en` (English display name), `emotional_needs` (JSONB array of emotion tags this scene satisfies), `energy_requirement` (enum: low/moderate/high), `social_pressure` (enum: none/low/moderate/high), `expected_duration_minutes` (JSONB range: min/max), `weather_suitability` (JSONB array of weather conditions), `spatial_type` (enum: indoor/outdoor/both), `description` (text).

#### Scenario: Scene created with full attributes
- **WHEN** a Scene is registered with scene_id "quiet_recovery", name_zh "安静恢复", energy_requirement "low", social_pressure "none", expected_duration_minutes {"min": 30, "max": 120}, weather_suitability ["any"], spatial_type "indoor"
- **THEN** the record is persisted and retrievable with all attributes intact

#### Scenario: Scene with partial emotional needs
- **WHEN** a Scene is registered with emotional_needs ["疲劳", "压力"]
- **THEN** the record is persisted and the scene is eligible for matching when either emotion tag is present in the user's analysis

### Requirement: Scene catalog initialization
The system SHALL pre-populate the scenes table with a minimum of 7 scene archetypes at migration time: quiet_recovery (安静恢复), gentle_walk (轻松漫步), photo_exploration (拍照探索), people_watching (观察人群), comfort_food (美食慰藉), focus_session (专注时刻), urban_escape (城市逃离).

#### Scenario: Default scene catalog available
- **WHEN** the system starts after migration
- **THEN** the scenes table contains at least 7 records with complete attributes for each

#### Scenario: Scene catalog is queryable
- **WHEN** `GET /api/v1/scenes` is called
- **THEN** the response returns all registered scenes with their full attribute set

### Requirement: Scene registry service
The system SHALL provide a `SceneRegistry` service with methods: `get_all()`, `get_by_id(scene_id)`, `get_by_emotion_tag(emotion_tag)`, `get_scene_candidates(emotion_tags, intensity)`. The registry SHALL load scenes into memory at startup and refresh on explicit invalidation.

#### Scenario: Get scenes by emotion tag
- **WHEN** `get_by_emotion_tag("疲劳")` is called
- **THEN** the registry returns all scenes where "疲劳" appears in `emotional_needs`

#### Scenario: Get scene candidates with intensity filtering
- **WHEN** `get_scene_candidates(["疲劳"], intensity=8)` is called
- **THEN** the registry returns scenes whose emotional_needs include "疲劳", sorted by relevance to high intensity

### Requirement: Scene extensibility
The system SHALL support adding new scenes via the `POST /api/v1/scenes` admin endpoint without code changes or system restart. New scenes SHALL take effect on next registry refresh.

#### Scenario: New scene added at runtime
- **WHEN** an admin creates a new scene via the API with valid attributes
- **THEN** the scene is persisted and becomes available for matching after registry refresh

#### Scenario: Invalid scene attributes rejected
- **WHEN** a scene is submitted with energy_requirement value "extreme" (not in enum)
- **THEN** the system returns 422 with validation error indicating invalid energy_requirement value
