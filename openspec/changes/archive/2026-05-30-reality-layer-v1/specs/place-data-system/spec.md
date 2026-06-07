## ADDED Requirements

### Requirement: Place behavior affordances
The `places` table SHALL support a `behavior_affordances` JSONB field containing an array of affordance types the place supports. Allowed affordance types: `solo_sit`, `quiet_eat`, `walk_through`, `browse_social`, `study_work`, `photograph`, `rest_nap`. The field SHALL default to an empty array.

#### Scenario: Place created with affordances
- **WHEN** a POI with category "咖啡厅" is ingested and the category-to-affordance mapping assigns ["solo_sit", "quiet_eat"]
- **THEN** the place record has `behavior_affordances: ["solo_sit", "quiet_eat"]`

#### Scenario: Place without affordances
- **WHEN** a POI is ingested with no matching category-to-affordance rule
- **THEN** the place record has `behavior_affordances: []` and is excluded from scene-based matching

### Requirement: Place-scene junction table
The system SHALL maintain a `place_scenes` junction table with: `place_id` (FK to places, UUID), `scene_id` (FK to scenes, string), `affinity` (float, 0.0-1.0), `source` (enum: seed/inferred/feedback), `created_at`, `updated_at`. The table SHALL have a unique constraint on (`place_id`, `scene_id`).

#### Scenario: Place-scene association created
- **WHEN** a cafe is associated with scene "quiet_recovery" via seed data
- **THEN** a place_scenes record is created with affinity 0.9 and source "seed"

#### Scenario: Duplicate association rejected
- **WHEN** an attempt is made to create a second association for the same (place_id, scene_id) pair
- **THEN** the system upserts the existing record (updates affinity and source) rather than creating a duplicate

### Requirement: Place Repository scene-aware queries
The `PlaceRepository` SHALL extend with methods: `find_by_scene(scene_id, lat, lng, radius_km, limit)` and `find_by_affordance(affordance_type, lat, lng, radius_km, limit)`. Both methods SHALL return places ordered by distance ascending.

#### Scenario: Find places by scene
- **WHEN** `find_by_scene("quiet_recovery", lat=31.23, lng=121.47, radius_km=3, limit=5)` is called
- **THEN** the repository returns up to 5 places associated with "quiet_recovery" within 3km

#### Scenario: Find places by affordance
- **WHEN** `find_by_affordance("study_work", lat=31.23, lng=121.47, radius_km=2, limit=3)` is called
- **THEN** the repository returns up to 3 places with "study_work" affordance within 2km
