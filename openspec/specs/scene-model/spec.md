## MODIFIED Requirements

### Requirement: Scene entity definition
The system SHALL maintain a `scenes` table as the core intermediate layer between emotion analysis and place selection. Each Scene SHALL have: `scene_id` (string, unique), `name_zh` (Chinese display name), `name_en` (English display name), `emotional_needs` (JSONB array of emotion tags this scene satisfies), `energy_requirement` (enum: low/moderate/high), `social_pressure` (enum: none/low/moderate/high), `expected_duration_minutes` (JSONB range: min/max), `weather_suitability` (JSONB array of weather conditions), `spatial_type` (enum: indoor/outdoor/both), `description` (text), `atmosphere_requirements` (JSONB array of atmosphere group names this scene requires, e.g. ["safety", "observation"]), `need_dimensions` (JSONB object mapping need types to weights, e.g. {"recovery": 0.9, "exploration": 0.1}), `archetype_id` (nullable string, canonical bridge to space_archetypes.yaml ID).

#### Scenario: Scene created with full attributes
- **WHEN** a Scene is registered with scene_id "quiet_recovery", name_zh "安静恢复", energy_requirement "low", social_pressure "none", expected_duration_minutes {"min": 30, "max": 120}, weather_suitability ["any"], spatial_type "indoor", atmosphere_requirements ["safety", "observation"], need_dimensions {"recovery": 0.9, "exploration": 0.1}, archetype_id "quiet_cafe"
- **THEN** the record is persisted and retrievable with all attributes intact

#### Scenario: Scene with partial emotional needs
- **WHEN** a Scene is registered with emotional_needs ["疲劳", "压力"]
- **THEN** the record is persisted and the scene is eligible for matching when either emotion tag is present in the user's analysis

#### Scenario: Scene linked to archetype
- **WHEN** a Scene has archetype_id "quiet_cafe"
- **THEN** the scene-archetype bridge is automatically created via the scene_archetype_bridge table trigger or migration seed data

### Requirement: Scene catalog initialization
The system SHALL pre-populate the scenes table with a minimum of 7 scene archetypes at migration time: quiet_recovery (安静恢复), gentle_walk (轻松漫步), photo_exploration (拍照探索), people_watching (观察人群), comfort_food (美食慰藉), focus_session (专注时刻), urban_escape (城市逃离). Each scene SHALL have `atmosphere_requirements` and `need_dimensions` populated. Each scene SHALL have an `archetype_id` linking to the corresponding entry in space_archetypes.yaml via the scene_archetype_bridge table.

#### Scenario: Default scene catalog available
- **WHEN** the system starts after migration
- **THEN** the scenes table contains at least 7 records with complete attributes including atmosphere_requirements and need_dimensions

#### Scenario: Scene catalog is queryable
- **WHEN** `GET /api/v1/scenes` is called
- **THEN** the response returns all registered scenes with their full attribute set including atmosphere_requirements and need_dimensions

### Requirement: Scene registry service
The system SHALL provide a `SceneRegistry` service with methods: `get_all()`, `get_by_id(scene_id)`, `get_by_emotion_tag(emotion_tag)`, `get_scene_candidates(emotion_tags, intensity)`, `get_by_need_dimension(need_type)`, `get_by_atmosphere_group(atmosphere_group)`. The registry SHALL load scenes into memory at startup and refresh on explicit invalidation. The registry SHALL also load the scene_archetype_bridge mappings.

#### Scenario: Get scenes by emotion tag
- **WHEN** `get_by_emotion_tag("疲劳")` is called
- **THEN** the registry returns all scenes where "疲劳" appears in `emotional_needs`

#### Scenario: Get scene candidates with intensity filtering
- **WHEN** `get_scene_candidates(["疲劳"], intensity=8)` is called
- **THEN** the registry returns scenes whose emotional_needs include "疲劳", sorted by relevance to high intensity

#### Scenario: Get scenes by need dimension
- **WHEN** `get_by_need_dimension("recovery")` is called
- **THEN** the registry returns all scenes where need_dimensions contains "recovery" with weight > 0.3

#### Scenario: Get scenes by atmosphere group
- **WHEN** `get_by_atmosphere_group("safety")` is called
- **THEN** the registry returns all scenes whose atmosphere_requirements includes "safety"

### Requirement: Scene extensibility
The system SHALL support adding new scenes via the `POST /api/v1/scenes` admin endpoint without code changes or system restart. New scenes SHALL take effect on next registry refresh. New scenes SHOULD include atmosphere_requirements and need_dimensions for full graph integration but MAY omit them for backward compatibility.

#### Scenario: New scene added at runtime
- **WHEN** an admin creates a new scene via the API with valid attributes including atmosphere_requirements and need_dimensions
- **THEN** the scene is persisted and becomes available for matching after registry refresh

#### Scenario: Invalid scene attributes rejected
- **WHEN** a scene is submitted with energy_requirement value "extreme" (not in enum)
- **THEN** the system returns 422 with validation error indicating invalid energy_requirement value

#### Scenario: Scene added without graph attributes
- **WHEN** an admin creates a scene with only the original required fields (no atmosphere_requirements or need_dimensions)
- **THEN** the scene is persisted and functions via emotion-tag matching only, with atmosphere and need-based matching disabled for this scene
