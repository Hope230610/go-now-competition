## MODIFIED Requirements

### Requirement: Place data model with multi-city support
The `places` table SHALL include `city_id` (UUID, FK to cities), `poi_source` (enum: seed/amap/google), `poi_source_id` (nullable string), `geofence_radius` (float, meters), `photo_urls` (JSONB array of strings), `atmosphere_summary` (text, nullable), and `poi_category` (string, nullable — Amap POI category). Existing 15 seed records SHALL be migrated with `city_id` pointing to Shanghai.

#### Scenario: New place created with POI source
- **WHEN** a POI is ingested from 高德 API with source_id "B0FFH3QGK3"
- **THEN** the place record has `poi_source: 'amap'`, `poi_source_id: 'B0FFH3QGK3'`, `city_id` referencing the Shanghai city record, and `poi_category` set to the Amap category (e.g., "咖啡厅")

#### Scenario: Seed data migration
- **WHEN** the Alembic migration runs
- **THEN** all 15 existing places in `places` table have `city_id` set to Shanghai's city_id, `poi_source` set to 'seed', `photo_urls` set to `[]`, and `poi_category` set based on archetype mapping

#### Scenario: Place with photo URLs
- **WHEN** a Place is created with `photo_urls: ["https://example.com/photo1.jpg", "https://example.com/photo2.jpg"]`
- **THEN** the record is persisted and `photo_urls` is retrievable as a list of strings

### Requirement: PlaceEmotion distance decay
The `place_emotions` table SHALL include `distance_decay_factor` (float, 0.0-1.0, default 1.0). When computing recommendation score, the system SHALL apply: `effective_weight = weight * (1 - distance_decay_factor * normalized_distance)`.

#### Scenario: Nearby place gets higher effective weight
- **WHEN** Place A has `weight: 0.8, distance_decay_factor: 0.3` at 500m
- **AND** Place B has `weight: 0.9, distance_decay_factor: 0.3` at 3000m
- **THEN** Place A's effective weight (≈0.76) is higher than Place B's (≈0.63) due to distance decay

### Requirement: Place Repository layer
The system SHALL provide `PlaceRepository` with async methods: `find_by_id`, `find_by_city`, `find_nearby` (lat, lng, radius_km, limit), `find_by_emotion`, `find_by_archetype` (archetype_id, city, limit), `upsert_from_poi`. All queries SHALL use async SQLAlchemy sessions.

#### Scenario: Find nearby places
- **WHEN** `find_nearby(lat=31.23, lng=121.47, radius_km=3, limit=10)` is called
- **THEN** the repository returns up to 10 places within 3km, ordered by distance ascending

#### Scenario: Find by archetype
- **WHEN** `find_by_archetype(archetype_id="quiet_cafe", city="上海", limit=5)` is called
- **THEN** the repository returns up to 5 places in Shanghai with emotion tags matching the "quiet_cafe" archetype, ordered by emotion match score descending

#### Scenario: Upsert from POI API
- **WHEN** `upsert_from_poi(poi_data, city_id)` is called with a POI that already exists (matched by `poi_source + poi_source_id`)
- **THEN** the existing record is updated (name, address, tags, photo_urls) and no duplicate is created

### Requirement: POI API client
The system SHALL provide an `AmapClient` that wraps 高德 Web Service API for POI search. The client SHALL implement rate limiting (max 50 req/min), request caching (TTL 24h), and graceful degradation (return cached results on API failure). The client SHALL return `photo_urls` extracted from the Amap response's `photos` field when available.

#### Scenario: POI search by category and location
- **WHEN** `search_poi(city='上海', category='餐饮', lat=31.23, lng=121.47, radius=3000)` is called
- **THEN** the client returns a list of POI results with name, address, lat, lng, category, distance, and photo_urls

#### Scenario: Rate limit hit
- **WHEN** the client exceeds 50 requests in 1 minute
- **THEN** subsequent requests return cached results if available, or raise `POIRateLimitError`

### Requirement: Emotion tag mapping v1
The system SHALL map POI categories to emotion labels using a rule-based mapping table (`POI_CATEGORY_TO_EMOTION` in YAML). For unmapped categories, the system SHALL use LLM inference with confidence threshold 0.7. The mapping SHALL also populate `atmosphere_summary` as a 1-2 sentence Chinese description of the place's atmosphere.

#### Scenario: Rule-based mapping for common category
- **WHEN** a POI with category "咖啡厅" is processed
- **THEN** it receives emotion tags `["安慰", "独处"]` with weight 0.8 from the rule table and `atmosphere_summary: "安静温暖的空间，适合独处或低声交谈"`

#### Scenario: Atmosphere summary generated for seed places
- **WHEN** a seed place is upserted without `atmosphere_summary`
- **THEN** the system generates a summary from the place's emotion tags and contextual attributes using a template (e.g., "{atmosphere}的{setting}空间，{crowd_level}人群")
