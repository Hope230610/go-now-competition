## ADDED Requirements

### Requirement: POI retrieval failure fallback
When `POIRetrievalService` returns zero candidates for all tiers (seed + live + cache), the system SHALL use a curated city-level fallback place list (`CITY_FALLBACK_PLACES`) keyed by city. Each city entry SHALL contain at least 3 well-known, publicly accessible places with pre-configured atmosphere attributes.

#### Scenario: POI retrieval fails for Hangzhou
- **WHEN** `POIRetrievalService` returns empty for city "杭州" and all archetypes
- **THEN** the system selects from `CITY_FALLBACK_PLACES["杭州"]` (e.g., "西湖景区", "河坊街", "天目里") and uses the highest-ranked match for the user's emotion

#### Scenario: City not in fallback list
- **WHEN** user's city is not in `CITY_FALLBACK_PLACES`
- **THEN** the system uses the default fallback list (`CITY_FALLBACK_PLACES["default"]`) containing nationally known places (e.g., "当地市中心步行街", "最近的公园")

### Requirement: Geolocation permission failure handling
When the user denies geolocation permission or location is unavailable, the system SHALL still produce real place recommendations by using the user's registered city (from user profile) or the most recent session's city. The system SHALL NOT output abstract placeholder words under any circumstance.

<!-- TODO (Runtime Enhancement): Backend should include a `degradation_hint` in AnalyzeResponse
     when both location and city are unknown, with text "开启定位后可以推荐你附近的地方".
     Currently only the frontend toast covers this case. -->

#### Scenario: Location unavailable but city known
- **WHEN** geolocation is denied but user profile has `city: "上海"`
- **THEN** the system retrieves POI candidates for Shanghai with city-level precision (no lat/lng filtering) and still returns real place names

#### Scenario: Location and city both unknown
- **WHEN** geolocation is denied and user profile has no city
- **THEN** the system uses the default city fallback list and includes a gentle prompt: "开启定位后可以推荐你附近的地方"

### Requirement: LLM expression failure fallback
When the LLM expression generation (Step 3) fails (timeout, schema validation error, safety audit failure), the `FallbackManager` SHALL use POI-aware fallback templates instead of abstract templates. The fallback SHALL select the top-ranked POI candidate from the retrieval results and populate the recommendation item with its real data.

#### Scenario: LLM timeout with POI data available
- **WHEN** Step 3 LLM call times out but `POIRetrievalService` returned 3 candidates
- **THEN** the fallback uses candidate[0]'s `name`, `address`, and `atmosphere_attrs` to populate the recommendation item

#### Scenario: LLM timeout with no POI data
- **WHEN** Step 3 LLM call times out and POI retrieval returned empty
- **THEN** the fallback uses `CITY_FALLBACK_PLACES` for the user's city

#### Scenario: Safety audit failure
- **WHEN** Step 3.5 safety audit rejects the LLM output
- **THEN** the fallback replaces the rejected item with the next POI candidate's data, not with abstract templates

### Requirement: Image failure handling
When the `image_url` for a recommended place is null or the image fails to load, the frontend SHALL display the `EmotionSpacePortal` component with the default emotion-themed visual (current behavior). The system SHALL NOT show a broken image or gray placeholder.

#### Scenario: POI has no photo URL
- **WHEN** the POI candidate has `photo_urls: []`
- **THEN** `image_url` is set to `null` in the output and the frontend renders the emotion-themed fallback visual

#### Scenario: Image load failure
- **WHEN** the frontend attempts to load `image_url` and the request fails (404, timeout)
- **THEN** the `EmotionSpacePortal` component falls back to the emotion-themed visual with a smooth opacity transition

### Requirement: Absolute prohibition of abstract fallback outputs
The `FallbackManager` SHALL enforce a hard constraint: no recommendation output, regardless of failure path, SHALL contain the strings "想去的地方", "户外" (as standalone `place_name`), "某个地方", "适合你的地点", "出门探索", "目的地" in the `place_name` or `place_area` fields. This constraint SHALL be validated at the API response boundary.

#### Scenario: Abstract word blocked at API boundary
- **WHEN** any code path produces `place_name: "想去的地方"`
- **THEN** the API response layer catches this and replaces it with the city fallback before sending the response to the client

#### Scenario: All fallbacks exhausted
- **WHEN** even `CITY_FALLBACK_PLACES` is somehow empty (should never happen)
- **THEN** the system returns `place_name: "你所在城市的中心区域"` — a real-world referent, not an abstract concept
