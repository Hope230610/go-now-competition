## 1. Place Data Layer — Schema & Migration

- [x] 1.1 Create `cities` table model (`backend/app/models/discovery/city.py`) with fields: id, name, name_en, center_lat, center_lng, default_radius_km, is_active. No governance impact — new table, no existing behavior changed.
- [x] 1.2 Add `city_id` (UUID FK), `poi_source` (enum: seed/amap/google), `poi_source_id` (nullable string), `geofence_radius` (float) fields to `Place` model. Governance: schema change only, no pipeline behavior change.
- [x] 1.3 Add `distance_decay_factor` (float, default 1.0) field to `PlaceEmotion` model. Governance: additive field, backward compatible.
- [x] 1.4 Create Alembic migration: create `cities` table, alter `places` and `place_emotions` tables, migrate 15 existing seed records to `city_id=Shanghai`. Governance: data migration, reversible.
- [x] 1.5 Seed `cities` table with Shanghai (31.23, 121.47) and Beijing (39.90, 116.40) records.

## 2. Place Repository & POI Client

- [x] 2.1 Create `repositories/place_repository.py` with async methods: `find_by_id`, `find_by_city`, `find_nearby` (lat/lng/radius/limit with PostGIS ST_DWithin), `find_by_emotion`, `upsert_from_poi`. Governance: new module, no existing code modified.
- [x] 2.2 Create `core/city_registry.py` — `CityRegistry` service with `get_by_name`, `get_by_id`, `get_nearest` (from coordinates). Load active cities at startup. Governance: new service, no pipeline impact.
- [x] 2.3 Create `services/poi_client.py` — `AmapClient` wrapping 高德 Web Service API. Implement rate limiting (50 req/min), 24h caching, graceful degradation. Governance: external API integration, no pipeline change.
- [x] 2.4 Create `core/poi_config.py` — API key management from env vars, quota tracking, daily counter. Governance: config only.

## 3. Emotion Tag Mapping

- [x] 3.1 Create `spec/emotion_space/poi_emotion_mapping.yaml` — rule-based mapping table for POI categories → emotion labels + weights (cafe→安慰/独处, park→放松, gym→释放, etc.). Governance: new spec file, no existing spec modified.
- [x] 3.2 Create `services/emotion_tag_mapper.py` — rule-based mapper that reads YAML mapping + LLM fallback for unmapped categories (confidence threshold 0.7). Governance: new service, no pipeline modification.

## 4. Nearby Search Engine

- [x] 4.1 Create `services/nearby_search.py` — `NearbySearchService` with methods: `search(lat, lng, radius_km, emotion_filter?, city_id?, limit?)`, `search_tiered(lat, lng, city_id?)` returning close/nearby/accessible groups. Governance: new service.
- [x] 4.2 Implement ranking function: `score = emotion_match * 0.6 + (1 - normalized_distance) * 0.4` with distance decay adjustment. Governance: new ranking logic, does not modify existing ScoringService.
- [x] 4.3 Create `api/v1/places.py` — `POST /api/v1/places/nearby` endpoint with Pydantic request/response schemas. Governance: new endpoint, no existing endpoint modified.

## 5. Pipeline Place Enrichment

- [x] 5.1 Modify `PipelineAdapter._persist_results()` to set `RecommendationItem.place_id` from place_lookup result instead of hardcoded 0. Governance: **modifies existing pipeline adapter behavior** — must keep backward compatible (null when no place found).
- [x] 5.2 Update place_lookup service to accept optional user coordinates for location-aware matching. Governance: extends existing service interface, backward compatible (optional param).
- [x] 5.3 Update `prompts/recommendation_generation.txt` to allow specific place names when place data is available (remove "do not recommend specific place names" constraint conditionally). Governance: **modifies prompt template** — must preserve behavior when place data is absent.

## 6. Multi-City Support

- [x] 6.1 Implement city inference from coordinates in `NearbySearchService` — find nearest city center when city_id not provided. Governance: new logic in new service.
- [x] 6.2 Create POI seed script (`scripts/seed_pois.py`) to batch-fetch and seed 50+ places per city from 高德 API with auto emotion tagging. Governance: operational script, no runtime impact.
- [x] 6.3 Run seed script for Shanghai (50+ POIs) and Beijing (50+ POIs) covering 咖啡厅/书店/公园/餐厅/美术馆/健身房/花店/电影院. (Requires AMAP_API_KEY + running DB — run manually)

## 7. Frontend — Map Component

- [x] 7.1 Install dependencies: `mapbox-gl`, `react-map-gl`. Add `VITE_MAPBOX_TOKEN` env var. Governance: new frontend dependency, no backend change.
- [x] 7.2 Create `components/map/MapExplorer.tsx` — base Mapbox component with zoom/pan, centered on city default or user location. Governance: new component.
- [x] 7.3 Create `components/map/PlaceMarker.tsx` — emotion-colored markers with weight-based sizing. Colors: 安慰=yellow, 放松=green, 释放=coral, 探索=blue, 治愈=lavender, 刺激=orange, 回忆=pink. Governance: new component.
- [x] 7.4 Create `components/map/PlaceDetailModal.tsx` — click-to-open modal with place name, address, emotion reason, avg stay duration, action prompt. Governance: new component.
- [x] 7.5 Create `components/map/EmotionLegend.tsx` — color legend for emotion markers. Governance: new component.

## 8. Frontend — Discovery Feed Integration

- [x] 8.1 Add `getNearbyPlaces`, `getPlaceDetail` methods to `services/apiService.ts` with TypeScript interfaces. Governance: extends existing service.
- [x] 8.2 Refactor `Discover.tsx` to include MapExplorer alongside existing card feed in a split/toggle layout. Governance: **modifies existing page** — must preserve card-only fallback when map fails to load.
- [x] 8.3 Implement feed→map sync: clicking a feed card with coordinates pans/zooms map to that location. Governance: new interaction in modified component.
- [x] 8.4 Implement map→feed sync: clicking a marker scrolls the corresponding feed card into view. Governance: new interaction in modified component.
- [x] 8.5 Add nearby places section to discovery feed API response — extend `discovery_feed` endpoint to include `nearby_places` when user location is provided. Governance: **extends existing API response** — additive field, backward compatible.

## 9. Tests

- [x] 9.1 Write unit tests for `PlaceRepository` — find_by_id, find_by_city, find_nearby, upsert_from_poi. Governance: new test file, no production change.
- [x] 9.2 Write unit tests for `NearbySearchService` — ranking function, tiered search, emotion filter. Governance: new test file.
- [x] 9.3 Write unit tests for `EmotionTagMapper` — rule-based mapping, LLM fallback, confidence threshold. Governance: new test file.
- [x] 9.4 Write unit tests for `CityRegistry` — get_by_name, get_nearest, unknown city error. Governance: new test file.
- [x] 9.5 Write integration test for pipeline place enrichment — verify RecommendationItem.place_id is set correctly. Governance: tests existing behavior change.
- [x] 9.6 Write API tests for `POST /api/v1/places/nearby` — basic search, emotion filter, tiered results, city scoping. Governance: new test file.

## 10. Configuration & Hardening

- [x] 10.1 Add `AMAP_API_KEY` and `VITE_MAPBOX_TOKEN` to `.env.example` and Docker env config. Governance: config only.
- [x] 10.2 Add PostGIS extension to Docker Compose postgres service. Governance: infrastructure change.
- [x] 10.3 Implement quota warning log in AmapClient at 80% daily limit. Governance: new logging, no behavior change.
- [x] 10.4 Add fallback to static seed data when POI API is unavailable. Governance: resilience improvement.
