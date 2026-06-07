## ADDED Requirements

### Requirement: Two-tier POI retrieval service
The system SHALL provide a `POIRetrievalService` that retrieves real-world POI candidates for a given archetype and user location using two tiers: (1) seed cache from `PlaceEmotion` table, (2) live search from `AmapClient`. The service SHALL return a list of `POICandidate` objects, each containing `place_id`, `name`, `address`, `latitude`, `longitude`, `atmosphere_attrs`, `photo_urls`, `poi_source`, and `emotion_match_score`.

#### Scenario: Seed cache returns sufficient results
- **WHEN** `retrieve(archetype="quiet_cafe", city="上海", lat=31.23, lng=121.47)` is called and the `PlaceEmotion` table has 3+ matching places
- **THEN** the service returns seed results without calling AmapClient, ordered by `emotion_match_score * proximity`

#### Scenario: Seed cache insufficient triggers live search
- **WHEN** `retrieve(archetype="active_outdoor", city="杭州", lat=30.25, lng=120.17)` is called and the `PlaceEmotion` table has 0 matching places for Hangzhou
- **THEN** the service calls `AmapClient.search_poi()` with POI categories derived from the archetype and the user's lat/lng, returning up to 5 results

#### Scenario: Both tiers return empty
- **WHEN** seed cache returns 0 results and AmapClient returns 0 results or fails
- **THEN** the service returns an empty list (fallback handling is in `failure-governance-recommendation`)

### Requirement: Archetype-to-POI-category mapping
The system SHALL maintain an `ARCHETYPE_TO_POI_CATEGORY` mapping that translates each archetype ID (e.g., `"quiet_cafe"`, `"active_outdoor"`, `"slow_walk"`) to one or more Amap POI categories (e.g., `"咖啡厅"`, `"风景名胜"`, `"公园广场"`).

#### Scenario: Known archetype maps to POI categories
- **WHEN** archetype is `"quiet_cafe"`
- **THEN** mapped POI categories include `["咖啡厅", "茶馆", "书店"]`

#### Scenario: Unknown archetype uses default categories
- **WHEN** archetype is `"custom_unknown"` with no explicit mapping
- **THEN** the system uses default categories `["风景名胜", "公园广场"]`

### Requirement: Proximity-weighted ranking of POI candidates
The `POIRetrievalService` SHALL rank candidates using: `final_score = emotion_match_score * 0.6 + proximity_score * 0.3 + atmosphere_match * 0.1`, where `proximity_score = max(0, 1 - distance_km / 10)` and `atmosphere_match` is the Jaccard similarity between the user's desired atmosphere tags and the place's `contextual_attrs`.

#### Scenario: Close place with good emotion match ranks highest
- **WHEN** Place A is 0.5km away with emotion_match 0.7 and atmosphere_match 0.8
- **AND** Place B is 5km away with emotion_match 0.9 and atmosphere_match 0.6
- **THEN** Place A has higher `final_score` (≈0.65) than Place B (≈0.58)

#### Scenario: Very far place is penalized heavily
- **WHEN** a place is 15km away
- **THEN** its `proximity_score` is 0.0 and it is unlikely to rank in top results unless all other candidates are also far

### Requirement: POI result caching
The `POIRetrievalService` SHALL cache AmapClient results with a TTL of 24 hours, keyed by `(city, poi_category, lat_rounded_2dp, lng_rounded_2dp)`. Cache hits SHALL skip the AmapClient call entirely.

#### Scenario: Cache hit avoids API call
- **WHEN** `retrieve()` is called with the same city, category, and approximate location within 24 hours
- **THEN** the service returns cached results without calling AmapClient

#### Scenario: Cache expires after TTL
- **WHEN** cached results are older than 24 hours
- **THEN** the next `retrieve()` call invokes AmapClient and refreshes the cache

### Requirement: Pipeline integration point
The `POIRetrievalService` SHALL be called in `ai_pipeline.py` after Step 2.7 (archetype selection) and before Step 3 (expression generation). The top 3 ranked POI candidates SHALL be injected into the expression generation prompt context.

#### Scenario: POI data injected into expression prompt
- **WHEN** Step 2.7 selects archetype "quiet_cafe" and POIRetrievalService returns 3 candidates
- **THEN** the Step 3 prompt context includes `poi_candidates: [{name, address, atmosphere, photo_url}, ...]` alongside the archetype

#### Scenario: No POI data gracefully degrades
- **WHEN** POIRetrievalService returns empty results
- **THEN** the Step 3 prompt context omits `poi_candidates` and the LLM generates a description without specific place names (but the fallback governance layer will still prevent abstract words)
