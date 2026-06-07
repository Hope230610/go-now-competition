## MODIFIED Requirements

### Requirement: Nearby search API endpoint
The system SHALL expose `POST /api/v1/places/nearby` accepting `{ lat, lng, radius_km, emotion_filter?, city_id?, limit? }` and returning ranked places within the specified radius. Each result SHALL include `atmosphere_summary` and `photo_urls` fields.

#### Scenario: Basic nearby search
- **WHEN** a request is made with `lat: 31.23, lng: 121.47, radius_km: 3, limit: 10`
- **THEN** the response contains up to 10 places within 3km sorted by composite score (emotion_match * 0.6 + proximity * 0.4), each with `atmosphere_summary` and `photo_urls`

#### Scenario: Nearby search with emotion filter
- **WHEN** a request includes `emotion_filter: "放松"`
- **THEN** only places with matching emotion tags are returned, ranked by weight * proximity

### Requirement: Geofence auto-suggestion
The system SHALL support tiered radius queries: "close" (≤1km), "nearby" (1-3km), "accessible" (3-5km). When no radius is specified, the system SHALL return places from all tiers grouped by proximity band.

#### Scenario: Tiered nearby results
- **WHEN** a nearby search is made without explicit radius
- **THEN** the response includes `close` (≤1km), `nearby` (1-3km), and `accessible` (3-5km) groups, each with up to 5 places

### Requirement: Emotion-weighted ranking
The ranking function SHALL compute: `score = emotion_match_score * 0.6 + (1 - normalized_distance) * 0.4`. When `distance_decay_factor` is set on PlaceEmotion, the emotion_match_score SHALL be adjusted by distance decay before ranking. The ranking SHALL additionally consider `atmosphere_match` when the request includes atmosphere tags: `score = emotion_match_score * 0.5 + proximity * 0.3 + atmosphere_match * 0.2`.

#### Scenario: Close place with moderate emotion match beats far place with high match
- **WHEN** Place A is 500m away with emotion_match 0.6
- **AND** Place B is 4000m away with emotion_match 0.9
- **THEN** Place A ranks higher (score ≈ 0.56) than Place B (score ≈ 0.39)

#### Scenario: Atmosphere tags boost matching places
- **WHEN** a nearby search includes `atmosphere_tags: ["quiet", "cozy"]`
- **AND** Place A has `contextual_attrs: {atmosphere: "quiet"}` and Place B has `contextual_attrs: {atmosphere: "energetic"}`
- **THEN** Place A receives an atmosphere_match boost and ranks higher than Place B (all else equal)

### Requirement: Pipeline place enrichment integration
The `PipelineAdapter._persist_results()` method SHALL set `RecommendationItem.place_id` to the actual place ID from `POIRetrievalService` results instead of hardcoded 0. The enrichment SHALL apply to ALL recommendation items (not just item 0). The attribute lookup SHALL use `context.selected_candidates[0]` (not `context.selected_archetype`).

#### Scenario: Pipeline recommends real place
- **WHEN** the pipeline completes and `POIRetrievalService` returns a Place with `id: 42` for the selected archetype
- **THEN** `RecommendationItem.place_id` is set to `42` (not 0)

#### Scenario: All items enriched with place data
- **WHEN** the pipeline generates 3 recommendation items and POI retrieval returns 3 candidates
- **THEN** each item has a distinct `place_id` from the POI results

#### Scenario: Pipeline fallback when no nearby place found
- **WHEN** `POIRetrievalService` returns no result within the user's area
- **THEN** the city fallback is used and `place_id` is set to the fallback place's ID (or null if fallback is not in DB)
