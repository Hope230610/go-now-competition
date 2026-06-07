## MODIFIED Requirements

### Requirement: Place data model with multi-city support
The `places` table SHALL include `city_id` (UUID, FK to cities), `poi_source` (enum: seed/amap/google), `poi_source_id` (nullable string), `geofence_radius` (float, meters), `atmosphere_id` (nullable, FK to atmospheres), `need_scores` (nullable JSONB: {"recovery": float, "exploration": float, "connection": float, "release": float}). Existing seed records SHALL be migrated with `city_id` pointing to Shanghai and `atmosphere_id`/`need_scores` populated from existing PlaceEmotion and BehaviorAffordance data.

#### Scenario: New place created with POI source
- **WHEN** a POI is ingested from 高德 API with source_id "B0FFH3QGK3"
- **THEN** the place record has `poi_source: 'amap'`, `poi_source_id: 'B0FFH3QGK3'`, `city_id` referencing the Shanghai city record, `atmosphere_id` assigned from classification rules, and `need_scores` computed from atmosphere + emotion labels

#### Scenario: Seed data migration
- **WHEN** the Alembic migration runs
- **THEN** all existing places have `city_id` set, and places with sufficient PlaceEmotion + BehaviorAffordance data have `atmosphere_id` and `need_scores` computed

#### Scenario: Place without atmosphere after migration
- **WHEN** a place has no PlaceEmotion records and no category-to-atmosphere mapping match
- **THEN** `atmosphere_id` is null and `need_scores` is null; the place continues to function via emotion-tag and scene-based matching only

### Requirement: PlaceEmotion distance decay
The `place_emotions` table SHALL include `distance_decay_factor` (float, 0.0-1.0, default 1.0). When computing recommendation score, the unified `EmotionSpaceScorer` SHALL apply: `distance_decay = e^(-0.3 x distance_km)`. The `distance_decay_factor` on PlaceEmotion is retained for backward compatibility but the primary decay function is the unified exponential model.

#### Scenario: Nearby place gets higher effective weight
- **WHEN** Place A at 500m and Place B at 3000m have equal other scores
- **THEN** Place A's distance_decay (0.985) produces a higher recommendation_score than Place B's (0.407)

### Requirement: Place Repository layer
The system SHALL provide `PlaceRepository` with async methods: `find_by_id`, `find_by_city`, `find_nearby` (lat, lng, radius_km, limit), `find_by_emotion`, `find_by_atmosphere` (atmosphere_id or atmosphere_group), `find_by_need` (need_type, min_score), `upsert_from_poi`. All queries SHALL use async SQLAlchemy sessions.

#### Scenario: Find nearby places
- **WHEN** `find_nearby(lat=31.23, lng=121.47, radius_km=3, limit=10)` is called
- **THEN** the repository returns up to 10 places within 3km, ordered by distance ascending

#### Scenario: Upsert from POI API
- **WHEN** `upsert_from_poi(poi_data, city_id)` is called with a POI that already exists (matched by `poi_source + poi_source_id`)
- **THEN** the existing record is updated (name, address, tags) and no duplicate is created

#### Scenario: Find places by atmosphere group
- **WHEN** `find_by_atmosphere(atmosphere_group="safety", city_id=shanghai, limit=10)` is called
- **THEN** the repository returns up to 10 places with atmosphere_id in the "safety" group

#### Scenario: Find places by need score
- **WHEN** `find_by_need(need_type="recovery", min_score=0.7, lat=31.23, lng=121.47, radius_km=3)` is called
- **THEN** the repository returns places within 3km with need_scores.recovery >= 0.7

### Requirement: POI API client
The system SHALL provide an `AmapClient` that wraps 高德 Web Service API for POI search. The client SHALL implement rate limiting (max 50 req/min), request caching (TTL 24h), and graceful degradation (return cached results on API failure).

#### Scenario: POI search by category and location
- **WHEN** `search_poi(city='上海', category='餐饮', lat=31.23, lng=121.47, radius=3000)` is called
- **THEN** the client returns a list of POI results with name, address, lat, lng, category, and distance

#### Scenario: Rate limit hit
- **WHEN** the client exceeds 50 requests in 1 minute
- **THEN** subsequent requests return cached results if available, or raise `POIRateLimitError`

### Requirement: Emotion tag mapping v1
The system SHALL map POI categories to emotion labels using a rule-based mapping table (`POI_CATEGORY_TO_EMOTION` in YAML). For unmapped categories, the system SHALL use LLM inference with confidence threshold 0.7. The mapping SHALL also populate the `ARCHETYPE_TO_EMOTION` lookup (eliminating the current duplication in place_lookup.py and poi_retrieval_service.py) as a single source-of-truth YAML entry.

#### Scenario: Rule-based mapping for common category
- **WHEN** a POI with category "咖啡厅" is processed
- **THEN** it receives emotion tags `["安慰", "独处"]` with weight 0.8 from the rule table

#### Scenario: LLM fallback for unmapped category
- **WHEN** a POI with category "剧本杀" is processed (no rule match)
- **THEN** the LLM is called to infer emotion tags, and results with confidence >= 0.7 are persisted

#### Scenario: Single source of archetype mapping
- **WHEN** the system needs to resolve archetype "quiet_cafe" to emotion labels
- **THEN** it reads from the YAML mapping table rather than hardcoded dicts in place_lookup.py or poi_retrieval_service.py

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
