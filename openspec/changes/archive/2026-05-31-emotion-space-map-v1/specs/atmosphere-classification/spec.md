## ADDED Requirements

### Requirement: Atmosphere entity definition
The system SHALL maintain an `atmospheres` table as a first-class entity. Each Atmosphere SHALL have: `atmosphere_id` (string, unique, e.g. "safety_quiet"), `group` (enum: safety/release/exploration/connection/observation), `name_zh` (Chinese display name), `name_en` (English display name), `valence_affinity` (float, -1.0 to 1.0, emotional valence this atmosphere tends to produce), `arousal_range` (JSONB: {"min": float, "max": float}), `description` (text).

#### Scenario: Atmosphere created with full attributes
- **WHEN** an Atmosphere is registered with atmosphere_id "safety_quiet", group "safety", name_zh "安静安全感", valence_affinity 0.6, arousal_range {"min": 0.1, "max": 0.3}
- **THEN** the record is persisted and retrievable with all attributes intact

#### Scenario: Atmosphere group validation
- **WHEN** an Atmosphere is submitted with group value "adventure" (not in enum)
- **THEN** the system returns 422 with validation error indicating invalid group value

### Requirement: Atmosphere group catalog
The system SHALL pre-populate 5 atmosphere groups with the following definitions:

1. **Safety** (安全): User state = anxious/overwhelmed/seeking comfort. Meaning = physical and emotional security. Recommended scenes = quiet_recovery, comfort_food, cozy_rest. POI examples = quiet cafe, library, cozy restaurant.
2. **Release** (释放): User state = stressed/frustrated/tense. Meaning = emotional pressure outlet. Recommended scenes = gentle_walk, active_outdoor, urban_escape. POI examples = park, riverside walk, gym.
3. **Exploration** (探索): User state = bored/restless/curious. Meaning = novelty and stimulation. Recommended scenes = photo_exploration, cultural_exploration, urban_escape. POI examples = museum, art district, market.
4. **Connection** (连接): User state = lonely/isolated/seeking belonging. Meaning = social warmth and presence. Recommended scenes = people_watching, comfort_food, social_hub. POI examples = community center, busy restaurant, co-working space.
5. **Observation** (观察): User state = reflective/contemplative/processing. Meaning = quiet witnessing without participation. Recommended scenes = people_watching, gentle_walk, focus_session. POI examples = park bench, riverside, window seat cafe.

#### Scenario: All 5 groups present after migration
- **WHEN** the Alembic migration completes
- **THEN** the atmospheres table contains at least 5 records, one for each group, with complete attributes

#### Scenario: Each group has recommended scenes
- **WHEN** the "safety" group atmosphere is queried
- **THEN** the response includes recommended scenes ["quiet_recovery", "comfort_food", "cozy_rest"]

### Requirement: Place-atmosphere association
Each Place SHALL have at most one primary `atmosphere_id` (FK to atmospheres, nullable). Additionally, each Place SHALL have a `secondary_atmospheres` JSONB array of atmosphere_ids with weights (0.0-1.0) for places that blend multiple atmospheres.

#### Scenario: Place with single atmosphere
- **WHEN** a quiet library is classified with atmosphere_id "safety_quiet"
- **THEN** the place record has atmosphere_id = "safety_quiet" and secondary_atmospheres = []

#### Scenario: Place with blended atmospheres
- **WHEN** a riverside cafe blends "safety_quiet" (weight 0.6) and "release_nature" (weight 0.4)
- **THEN** the place has atmosphere_id = "safety_quiet" and secondary_atmospheres = [{"atmosphere_id": "release_nature", "weight": 0.4}]

#### Scenario: Place without atmosphere classification
- **WHEN** a newly ingested POI has no atmosphere classification
- **THEN** atmosphere_id is null and the place is excluded from atmosphere-based scoring but still eligible for scene-based and emotion-based matching

### Requirement: Atmosphere classification from POI attributes
The system SHALL classify atmosphere for new POIs using a rule-based pipeline: (1) direct category→atmosphere mapping (e.g., "图书馆" → safety), (2) contextual_attrs inference (e.g., noise_level="quiet" + crowd_level="low" → safety), (3) fallback to null with logging for manual review.

#### Scenario: Category-based classification
- **WHEN** a POI with category "公园" is ingested
- **THEN** the system assigns atmosphere group "release" based on the category→atmosphere mapping rules

#### Scenario: Contextual attrs inference
- **WHEN** a POI has contextual_attrs {"noise_level": "quiet", "crowd_level": "low", "setting": "indoor"}
- **THEN** the system infers atmosphere group "safety" with confidence 0.7

#### Scenario: No classification possible
- **WHEN** a POI has no matching category rule and no contextual_attrs
- **THEN** atmosphere_id is set to null, and the POI is flagged for manual classification in the review queue

### Requirement: Atmosphere validation rules
The system SHALL enforce: (1) atmosphere groups MUST NOT include personality traits, mental health labels, or clinical terms (governance PROHIBITED_DIMENSIONS), (2) valence_affinity MUST be in [-1.0, 1.0], (3) arousal_range min MUST be < max, (4) each atmosphere MUST map to at least one recommended scene.

#### Scenario: Prohibited dimension rejected
- **WHEN** an atmosphere is submitted with description containing "introvert-friendly" (personality trait)
- **THEN** the system rejects the entry with a governance violation error

#### Scenario: Missing scene mapping rejected
- **WHEN** an atmosphere is submitted without any recommended_scene mapping
- **THEN** the system returns 422 indicating at least one scene mapping is required

### Requirement: Atmosphere registry service
The system SHALL provide an `AtmosphereRegistry` service with methods: `get_all()`, `get_by_id(atmosphere_id)`, `get_by_group(group)`, `get_for_place(place_id)`. The registry SHALL load atmospheres into memory at startup and refresh on explicit invalidation.

#### Scenario: Get atmospheres by group
- **WHEN** `get_by_group("safety")` is called
- **THEN** the registry returns all atmospheres in the "safety" group

#### Scenario: Get atmosphere for place
- **WHEN** `get_for_place(place_id)` is called for a place with atmosphere_id "safety_quiet"
- **THEN** the registry returns the primary atmosphere and all secondary atmospheres with weights
