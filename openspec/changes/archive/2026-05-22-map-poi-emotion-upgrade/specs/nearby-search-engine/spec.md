## ADDED Requirements

### Requirement: Nearby search API endpoint
The system SHALL expose `POST /api/v1/places/nearby` accepting `{ lat, lng, radius_km, emotion_filter?, city_id?, limit? }` and returning ranked places within the specified radius.

#### Scenario: Basic nearby search
- **WHEN** a request is made with `lat: 31.23, lng: 121.47, radius_km: 3, limit: 10`
- **THEN** the response contains up to 10 places within 3km sorted by composite score (emotion_match * 0.6 + proximity * 0.4)

#### Scenario: Nearby search with emotion filter
- **WHEN** a request includes `emotion_filter: "放松"`
- **THEN** only places with matching emotion tags are returned, ranked by weight * proximity

### Requirement: Geofence auto-suggestion
The system SHALL support tiered radius queries: "close" (≤1km), "nearby" (1-3km), "accessible" (3-5km). When no radius is specified, the system SHALL return places from all tiers grouped by proximity band.

#### Scenario: Tiered nearby results
- **WHEN** a nearby search is made without explicit radius
- **THEN** the response includes `close` (≤1km), `nearby` (1-3km), and `accessible` (3-5km) groups, each with up to 5 places

### Requirement: Emotion-weighted ranking
The ranking function SHALL compute: `score = emotion_match_score * 0.6 + (1 - normalized_distance) * 0.4`. When `distance_decay_factor` is set on PlaceEmotion, the emotion_match_score SHALL be adjusted by distance decay before ranking.

#### Scenario: Close place with moderate emotion match beats far place with high match
- **WHEN** Place A is 500m away with emotion_match 0.6
- **AND** Place B is 4000m away with emotion_match 0.9
- **THEN** Place A ranks higher (score ≈ 0.56) than Place B (score ≈ 0.39)

### Requirement: Pipeline place enrichment integration
The `PipelineAdapter._persist_results()` method SHALL set `RecommendationItem.place_id` to the actual place ID from `place_lookup` result instead of hardcoded 0. The place lookup SHALL consider user location when available.

#### Scenario: Pipeline recommends real place
- **WHEN** the pipeline completes and place_lookup returns a Place with `id: 42`
- **THEN** `RecommendationItem.place_id` is set to `42` (not 0)

#### Scenario: Pipeline fallback when no nearby place found
- **WHEN** place_lookup returns no result within the user's area
- **THEN** `RecommendationItem.place_id` remains null and the recommendation text does not include a specific place name
