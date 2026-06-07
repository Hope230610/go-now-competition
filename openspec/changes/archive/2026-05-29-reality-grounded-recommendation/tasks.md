## 1. Bug Fix — Enable Existing Place Lookup

- [x] 1.1 Fix `context.selected_archetype` attribute bug in `backend/app/services/pipeline_adapter.py:520` — change to `context.selected_candidates[0]` with safe fallback. **Governance impact**: None — pure bug fix within existing service boundary.

- [x] 1.2 Extend place enrichment loop in `pipeline_adapter.py:1102-1108` to iterate over all recommendation items (not just `rec_items[0]`). **Governance impact**: None — existing method boundary unchanged.

- [x] 1.3 Add unit test for the fixed place enrichment path — verify `place_id` is set correctly when `selected_candidates` contains a valid archetype. **Governance impact**: None.

## 2. POI Retrieval Service

- [x] 2.1 Create `backend/app/services/poi_retrieval_service.py` with `POIRetrievalService` class implementing `retrieve(archetype_id, city, lat, lng) -> list[POICandidate]`. **Governance impact**: New service file — stays within backend/app/services boundary.

- [x] 2.2 Define `POICandidate` Pydantic model in `backend/app/schemas/poi.py` with fields: `place_id`, `name`, `address`, `latitude`, `longitude`, `atmosphere_attrs`, `photo_urls`, `poi_source`, `emotion_match_score`. **Governance impact**: None — new schema file.

- [x] 2.3 Implement Tier 1 (seed cache) — query `PlaceEmotion` + `Place` tables by archetype-to-emotion mapping and city, ranked by `emotion_match_score * proximity`. **Governance impact**: None — uses existing ORM models.

- [x] 2.4 Implement Tier 2 (Amap live search) — call existing `AmapClient.search_poi()` with POI categories derived from `ARCHETYPE_TO_POI_CATEGORY` mapping when Tier 1 returns < 2 results. **Governance impact**: None — uses existing client.

- [x] 2.5 Implement Tier 3 (city fallback) — define `CITY_FALLBACK_PLACES` dict with at least 3 curated places per city (Shanghai, Beijing, Hangzhou, Shenzhen) plus a default list. **Governance impact**: None — static data.

- [x] 2.6 Implement proximity-weighted ranking: `final_score = emotion_match * 0.6 + proximity * 0.3 + atmosphere_match * 0.1`. **Governance impact**: None — internal service logic.

- [x] 2.7 Add 24h result cache for AmapClient calls keyed by `(city, poi_category, lat_rounded_2dp, lng_rounded_2dp)`. **Governance impact**: None — internal caching.

- [x] 2.8 Define `ARCHETYPE_TO_POI_CATEGORY` mapping YAML config in `backend/app/config/poi_categories.yaml` mapping all 6 archetypes to Amap POI categories. **Governance impact**: None — config file.

- [x] 2.9 Write unit tests for `POIRetrievalService` — test seed-only path, seed+Amap path, empty result path, cache hit path. **Governance impact**: None.

## 3A. Location Request Wiring

- [x] 3A.1 Extend `AnalyzeRequest` in `backend/app/schemas/session.py` — add optional fields `user_lat: float | None = None`, `user_lng: float | None = None`, `user_city: str | None = None`. Add validators: lat in [-90, 90], lng in [-180, 180]. **Governance impact**: Schema change — additive optional fields, non-breaking for existing callers.

- [x] 3A.2 Update `go_now_frontend/src/pages/Home.tsx` `handleStart()` — call `navigator.geolocation.getCurrentPosition()` before `analyzeEmotion()`. On success, include `lat`/`lng` in the request. On failure/denial, proceed without coordinates and show a lightweight toast: "未开启定位，将先给你城市级推荐". **Governance impact**: Frontend change — no backend contract change beyond 3A.1.

- [x] 3A.3 Update `analyzeEmotion()` in `go_now_frontend/src/services/apiService.ts` — accept optional `lat`/`lng`/`city` parameters and include them in the POST body. **Governance impact**: Frontend API client change.

- [x] 3A.4 Update `process_analyze_request()` in `backend/app/services/session.py` — accept optional `user_lat`, `user_lng`, `user_city` keyword arguments and pass them to `PipelineAdapter.execute()`. **Governance impact**: Function signature change — additive kwargs, backward-compatible.

- [x] 3A.5 Add `user_lat: float | None = None`, `user_lng: float | None = None`, `user_city: str | None = None` to `PipelineContext` dataclass in `backend/app/spec/runtime/context.py`. **Governance impact**: Context field addition — additive, no existing code affected.

- [x] 3A.6 Update `PipelineAdapter.execute()` in `backend/app/services/pipeline_adapter.py` — populate `PipelineContext.user_lat`, `user_lng`, `user_city` from the request parameters. **Governance impact**: Wiring change within existing adapter.

- [x] 3A.7 Update `ai_pipeline.py` `_wrap_expression_llm()` (after Step 2.7) — read `context.user_lat`, `context.user_lng`, `context.user_city` and pass them to `POIRetrievalService.retrieve()`. If all are `None`, skip POI retrieval and fall through to Tier 3 city fallback only. **Governance impact**: POI retrieval integration — see also task 3.2.

- [x] 3A.8 Add AmapClient guard in `backend/app/services/poi_retrieval_service.py` Tier 2 path — check `AMAP_API_KEY` is non-empty before calling `AmapClient.search_poi()`. If empty, log warning and skip to Tier 3. **Governance impact**: Defensive guard — prevents empty-key API calls.

- [x] 3A.9 Extend `RecommendationItemResponse` in `backend/app/schemas/session.py` — add `latitude: float | None = None`, `longitude: float | None = None`, `distance_km: float | None = None`, `place_id: int | None = None`. **Governance impact**: Response schema change — additive fields, non-breaking for existing consumers.

- [x] 3A.10 Write unit tests: (a) `AnalyzeRequest` accepts and validates lat/lng; (b) `process_analyze_request` passes location through to adapter; (c) `PipelineContext` carries location to POI retrieval; (d) missing coordinates triggers fallback path; (e) empty `AMAP_API_KEY` skips Tier 2. **Governance impact**: None.

## 3. Prompt Enrichment — Ground LLM in Real Places

- [x] 3.1 Update `backend/app/spec/compiler/prompt_compiler.py` — add `poi_context` parameter to expression generation prompt template. When POI candidates are present, inject place names, addresses, atmosphere descriptions into the prompt. **Governance impact**: Prompt template change — must not alter the governance boundary contract (Step 3 input/output schema remains the same).

- [x] 3.2 Update `backend/app/spec/runtime/ai_pipeline.py` `_wrap_expression_llm()` — call `POIRetrievalService.retrieve()` after Step 2.7, pass results to the enriched prompt template. **Depends on 3A.7** — location coordinates must be available in `PipelineContext` before this task can pass them to the retrieval service. **Governance impact**: Enrichment of existing Step 3 — no new pipeline stage added.

- [x] 3.3 Update `RecommendationItemOutput` schema in `backend/app/spec/compiler/schema_compiler.py` — add `place_name` (str), `place_area` (str), `atmosphere_tags` (list[str]), `map_search_query` (str), `latitude` (float | None), `longitude` (float | None), `distance_km` (float | None), `place_id` (int | None) fields. Remove `"location_name": "地点类型"` instruction. **Governance impact**: Schema change — existing API consumers need migration notice.

- [x] 3.4 Update the expression generation prompt to instruct LLM: "Use the provided POI candidate names as `place_name`. Do NOT invent place names." **Governance impact**: Prompt constraint change — ensures LLM output is reality-grounded.

- [x] 3.5 Add post-LLM validation: if `place_name` is not in the POI candidates list and is in the abstract word blocklist, replace with top-ranked candidate. **Governance impact**: Safety gate — enforces recommendation-rendering spec constraint.

- [x] 3.6 Write integration test: mock POIRetrievalService with known candidates, verify that Step 3 output contains real place names. **Governance impact**: None.

## 4. Fallback Reform — Eliminate Abstract Placeholders

- [x] 4.1 Replace `_RECOMMENDATION_DEFAULTS` in `backend/app/spec/enforcement/fallback_manager.py` — remove all abstract `location_name` values ("想去的地方", "附近的店", "街道"). Replace with `{placeholder: "__POI_AWARE__"}` marker. **Governance impact**: Fallback template change — must not break existing fallback triggers.

- [x] 4.2 Replace `_ARCHETYPE_FALLBACK` in `fallback_manager.py` — remove abstract values ("户外", "展览/书店", "街道"). Replace with `{placeholder: "__POI_AWARE__"}` marker. **Governance impact**: Same as 4.1.

- [x] 4.3 Implement `get_recommendation_fallback()` v2 in `fallback_manager.py` — when marker `__POI_AWARE__` is detected, call `POIRetrievalService` to get real place data. If POI retrieval fails, use `CITY_FALLBACK_PLACES`. **Governance impact**: Fallback logic change — must preserve existing fallback trigger conditions.

- [x] 4.4 Add abstract word blocklist enforcement at API response boundary — validate `place_name` and `place_area` against `["想去的地方", "户外", "某个地方", "适合你的地点", "出门探索", "目的地"]` before sending response. **Governance impact**: New safety gate — additive, does not change existing behavior.

- [x] 4.5 Write unit tests for all fallback paths: LLM timeout with POI data, LLM timeout without POI data, safety audit failure, schema validation failure. **Governance impact**: None.

## 5. Spatial Intent Understanding

- [x] 5.1 Create `backend/app/services/spatial_intent_service.py` with `SpatialIntentService` class implementing `resolve(user_input: str) -> SpatialIntent`. **Governance impact**: New service file — within backend/app/services boundary.

- [x] 5.2 Define `SpatialIntent` Pydantic model: `primary_intent` (enum), `spatial_need` (enum), `atmosphere_tags` (list[str]), `confidence` (float). **Governance impact**: None.

- [x] 5.3 Implement rule-based keyword matching layer with `INTENT_KEYWORD_RULES` config — map common Chinese keywords ("拍照", "累", "无聊", "饿", etc.) to intents. **Governance impact**: None — static rules.

- [x] 5.4 Implement LLM fallback for unmatched inputs — send user input to Gemini with structured output prompt for intent decomposition. **Governance impact**: LLM call in new service — must respect existing rate limits and timeout budgets.

- [x] 5.5 Integrate intent signal into archetype selection in `ai_pipeline.py` Step 2.7 — apply +0.1 score boost to archetypes matching the intent's `spatial_need`. **Governance impact**: Scoring change within Step 2.7 — does not change pipeline structure.

- [x] 5.6 Write unit tests for keyword matching (common inputs), LLM fallback (ambiguous inputs), low-confidence graceful fallback. **Governance impact**: None.

## 6. Data Model Extensions

- [x] 6.1 Create Alembic migration to add `photo_urls` (JSONB, default `[]`), `atmosphere_summary` (text, nullable), `poi_category` (string, nullable) columns to `places` table. **Governance impact**: DB migration — requires migration review.

- [x] 6.2 Update `Place` model in `backend/app/models/discovery/place.py` to include new columns. **Governance impact**: Model change — additive columns, non-breaking.

- [x] 6.3 Expand seed data in `backend/app/db/seed_places.py` — add at least 15 places each for Beijing, Hangzhou, Shenzhen with emotion tags, atmosphere summaries, and POI categories. **Governance impact**: Seed data — no schema change.

- [x] 6.4 Run migration and verify seed data loads correctly. **Governance impact**: Migration execution.

## 7. Feedback Extension

- [x] 7.1 Add `place_confirmed`, `place_wrong`, `place_visited` to `FeedbackType` enum in `backend/app/schemas/feedback.py`. **Governance impact**: Enum extension — additive, non-breaking.

- [x] 7.2 Add `correct_place_name` optional field to `FeedbackCreate` schema. **Governance impact**: Schema extension — additive.

- [x] 7.3 Update feedback aggregation in `backend/app/services/feedback_aggregator.py` to compute `confirmation_rate` and `visit_rate` per place. **Governance impact**: Aggregation logic change.

- [x] 7.4 Wire confirmation_rate into `POIRetrievalService` ranking as a ±0.15 adjustment. **Governance impact**: Ranking change — within POI service boundary.

## 8. Frontend — Real Place Visual Rendering

- [x] 8.1 Update `go_now_frontend/src/pages/Result.tsx` — extract `place_name`, `place_area`, `image_url` from recommendation response. Display real place name prominently. **Governance impact**: Frontend change — no backend contract change.

- [x] 8.2 Add `real_place_image_url` prop to `EmotionSpacePortal` component — when provided, use as base image; on load failure, fall back to emotion visual. **Governance impact**: Component prop extension — additive.

- [x] 8.3 Update recommendation card in Result.tsx to show `place_area` (e.g., "西湖区") and `atmosphere_description` instead of generic activity_type. **Governance impact**: UI change.

- [x] 8.4 Update map search integration — use `map_search_query` field for map link/search instead of `location_name`. **Governance impact**: Frontend data binding change.

- [x] 8.5 Add gentle location permission prompt when geolocation is unavailable: "开启定位后可以推荐你附近的地方". **Governance impact**: UI addition.

## 9. Integration Verification

- [x] 9.1 End-to-end test: submit "想拍照" with Shanghai location → verify output contains real place name (not "户外" or "想去的地方"). **Governance impact**: E2E verification — validates all specs.

- [x] 9.2 End-to-end test: submit "好累" with Hangzhou location → verify output contains a real quiet-place recommendation with atmosphere description. **Governance impact**: E2E verification.

- [x] 9.3 End-to-end test: deny geolocation permission → verify output still contains real place name from city fallback. **Governance impact**: Failure path verification.

- [x] 9.4 End-to-end test: simulate AmapClient failure → verify seed fallback works and output still contains real place name. **Governance impact**: Failure path verification.

- [x] 9.5 Verify no API response contains abstract placeholder words by grepping test output for blocklist terms. **Governance impact**: Final safety gate validation.
