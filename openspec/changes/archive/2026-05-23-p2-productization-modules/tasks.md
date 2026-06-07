## 1. Database Schema & Migration

- [x] 1.1 Create `UserBehaviorEvent` SQLAlchemy model in `backend/app/models/behavior/behavior_event.py` with fields: user_id, session_id, event_type (enum), place_id, device_id, event_data (JSONB), created_at. Use existing mixins (IDMixin, TimestampMixin). **Governance:** Adds observability data (§3.5)
- [x] 1.2 Create `RecommendationFeedback` SQLAlchemy model in `backend/app/models/recommendation/recommendation_feedback.py` with fields: user_id, session_id, recommendation_item_id, feedback_type (enum), feedback_action, feedback_value, dwell_seconds, metadata_ (JSONB), created_at. Use existing mixins. **Governance:** Enables feedback loop per §4.1
- [x] 1.3 Extend `PlaceEmotion` model with `contextual_attrs` JSONB column (nullable, default null) in `backend/app/models/discovery/place.py`. **Governance:** Enriches location intelligence per §9.2
- [x] 1.4 Create Alembic migration 013: CREATE TABLE `user_behavior_events`, CREATE TABLE `recommendation_feedback`, ALTER TABLE `place_emotions` ADD COLUMN `contextual_attrs`. Include rollback. **Governance:** Schema versioning per §3.4
- [x] 1.5 Register new models in `backend/app/models/__init__.py` exports. **Governance:** Module boundary integrity per §11.3

## 2. Pydantic Schemas & Enums

- [x] 2.1 Create `BehaviorEventType` enum (visit, save, unsave, click_through, dwell, dismiss) and `UserBehaviorEventCreate` / `UserBehaviorEventResponse` Pydantic schemas in `backend/app/schemas/behavior_event.py`. **Governance:** Structured AI output per §3.2
- [x] 2.2 Create `FeedbackType` enum (explicit, implicit), `FeedbackAction` enum (like, dislike, skip, click_through, dwell), and `RecommendationFeedbackCreate` / `RecommendationFeedbackResponse` / `FeedbackStatsResponse` schemas in `backend/app/schemas/recommendation_feedback.py`. **Governance:** Structured output per §3.2
- [x] 2.3 Create `ContextualAttrs` Pydantic model with validated enum fields for atmosphere, crowd_level, setting, noise_level in `backend/app/schemas/place_tags.py`. Create `PlaceTagUpdateRequest` / `PlaceTagUpdateResponse` schemas. **Governance:** Input validation per §6.1
- [x] 2.4 Create `ImplicitFeedbackRequest` Pydantic schema with dwell_seconds validation (min 3s threshold) in `backend/app/schemas/recommendation_feedback.py`. **Governance:** Input validation per §6.1

## 3. Repository Layer

- [x] 3.1 Create `BehaviorEventRepository` in `backend/app/repositories/behavior_event.py` with methods: `create_event(event_data)`, `get_by_user(user_id, event_type, date_range, page)`. Use async SQLAlchemy patterns matching existing repos. **Governance:** Repository layer separation per §11.3
- [x] 3.2 Create `RecommendationFeedbackRepository` in `backend/app/repositories/recommendation_feedback.py` with methods: `create_feedback(feedback_data)`, `get_by_item(recommendation_item_id)`, `get_by_user(user_id)`, `aggregate_success_rate(user_id, activity_type, days=90)`, `count_recent_by_item(user_id, item_id, hours=24)`. **Governance:** Data access separation per §11.3
- [x] 3.3 Create `PlaceTagRepository` in `backend/app/repositories/place_tag.py` with methods: `update_contextual_attrs(place_id, attrs)`, `get_contextual_attrs(place_id)`. Extend existing PlaceRepository pattern. **Governance:** Repository layer separation per §11.3

## 4. Service Layer

- [x] 4.1 Create `BehaviorEventService` in `backend/app/services/behavior_event_service.py` with method: `record_event(session_id, user_id, event_type, place_id, device_id, event_data)`. Handles validation, atomic write, error logging. Returns 202-style acknowledgment. **Governance:** Non-blocking pattern per §9.2 (low-pressure UX)
- [x] 4.2 Create `RecommendationFeedbackService` in `backend/app/services/recommendation_feedback_service.py` with methods: `submit_explicit_feedback(...)`, `submit_implicit_feedback(...)`, `get_feedback_stats(user_id)`. Handles deduplication, value normalization, dwell threshold. **Governance:** Feedback loop per §4.1
- [x] 4.3 Create `PlaceTagService` in `backend/app/services/place_tag_service.py` with methods: `update_tags(place_id, attrs)`, `apply_feedback_tags(place_id, feedback_signals)`. Handles Pydantic validation of allowed values, feedback-driven tag aggregation with recency weighting. **Governance:** Location intelligence per §9.2
- [x] 4.4 Create `FeedbackAggregator` in `backend/app/services/feedback_aggregator.py` with method: `compute_success_rates(user_id) -> dict`. Queries RecommendationFeedback + Recommendation tables, computes per-activity_type success rates with explicit/implicit weighting (1.0x/0.3x), 90-day window, MIN_DATA_POINTS=10 threshold. **Governance:** Deterministic scoring per §3.1

## 5. Pipeline Integration

- [x] 5.1 Modify `PipelineAdapter.execute()` to call `FeedbackAggregator.compute_success_rates(user_id)` and pass results to `ScoringService` constructor. Wrap in try/except with fallback to current behavior (no feedback data). **Governance:** Deterministic fallback per §3.3
- [x] 5.2 Update `ScoringService._compute_history_boost()` to accept weighted feedback data from the new aggregation format. Ensure backward compatibility — existing `success_rate` float parameter still works. **Governance:** Backward compatibility, no breaking changes
- [x] 5.3 Add contextual_attrs awareness to emotion-to-place matching step. When `PlaceEmotion` has contextual_attrs, apply boost/penalty to match weight based on scenario context alignment. Purely additive logic. **Governance:** Rule + LLM hybrid per §3.1

## 6. API Endpoints

- [x] 6.1 Create `POST /api/v1/sessions/{session_id}/behaviors` endpoint in new `backend/app/api/v1/behaviors.py`. Accepts `BehaviorEventCreate`, returns `202 Accepted`. Validates session exists. **Governance:** API contract per §1 (emotion-to-action)
- [x] 6.2 Create `GET /api/v1/users/{user_id}/behaviors` endpoint with query params: event_type, place_id, date_from, date_to, page. Returns paginated behavior events. **Governance:** Observability per §3.5
- [x] 6.3 Create `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback` endpoint for explicit feedback. Returns `201 Created`. Validates recommendation_item_id exists. **Governance:** Feedback collection per §4.1
- [x] 6.4 Create `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/implicit` endpoint for implicit feedback. Returns `202 Accepted`. Validates dwell_seconds >= 3s threshold. **Governance:** Low-friction feedback per §9.2
- [x] 6.5 Create `GET /api/v1/users/{user_id}/feedback/stats` endpoint returning aggregated success rates and per-place-type breakdown. **Governance:** Observability per §3.5
- [x] 6.6 Create `PATCH /api/v1/places/{place_id}/tags` endpoint for contextual attribute updates. Returns `200 OK` with updated attrs. **Governance:** Location intelligence per §9.2
- [x] 6.7 Register new routers in `backend/app/api/v1/__init__.py`. **Governance:** Module boundary per §11.3

## 7. Fallback Coverage

- [x] 7.1 Ensure `FeedbackAggregator` returns empty dict when database is unreachable — ScoringService defaults to history_boost=0.0. **Governance:** Deterministic fallback per §3.3
- [x] 7.2 Ensure behavior event endpoint returns structured error on failure, not crash. Log failure, return 500 with error detail. **Governance:** Safety invariant per §8.2
- [x] 7.3 Ensure contextual_attrs validation uses Pydantic defaults — missing attrs treated as null, not error. **Governance:** Minimal safe response per §3.3

## 8. Tests

- [x] 8.1 Unit tests for `BehaviorEventRepository`: create_event, query by user/type/date. Test atomicity and error handling. File: `backend/tests/test_behavior_events.py`
- [x] 8.2 Unit tests for `RecommendationFeedbackRepository`: create, query, aggregate_success_rate. Test MIN_DATA_POINTS threshold, 90-day window, explicit/implicit weighting. File: `backend/tests/test_recommendation_feedback.py`
- [x] 8.3 Unit tests for `PlaceTagRepository`: update_attrs, get_attrs. Test Pydantic validation of allowed values. File: `backend/tests/test_place_tags.py`
- [x] 8.4 Unit tests for `BehaviorEventService`: record_event with valid/invalid types, device_id handling, error logging. File: `backend/tests/test_behavior_event_service.py`
- [x] 8.5 Unit tests for `RecommendationFeedbackService`: explicit/implicit submission, deduplication within 24h, dwell threshold enforcement, value normalization. File: `backend/tests/test_recommendation_feedback_service.py`
- [x] 8.6 Unit tests for `FeedbackAggregator`: success rate computation with mixed feedback types, insufficient data fallback, time window filtering. File: `backend/tests/test_feedback_aggregator.py`
- [x] 8.7 Integration test: `PipelineAdapter` with feedback data flows into `ScoringService` and produces non-zero history_boost. Verify fallback when feedback table is empty. File: `backend/tests/test_pipeline_feedback_integration.py`
- [x] 8.8 API endpoint tests: all 7 new endpoints with valid input, invalid input, missing resources, edge cases. File: `backend/tests/test_p2_api_endpoints.py`
- [x] 8.9 Verify all 602 existing tests still pass (regression check). Run full test suite. **Governance:** Release gate per §11.1

## 9. Documentation & Governance

- [x] 9.1 Update `backend/app/spec/governance/recommendation_principles.md` to document feedback-derived scoring enrichment. **Governance:** §4 recommendation principles
- [x] 9.2 Add contextual_attrs allowed values to `backend/app/spec/emotion_space/poi_emotion_mapping.yaml`. **Governance:** YAML spec as single source of truth per §11.1
- [x] 9.3 Document behavior event types and feedback schema in API contract. **Governance:** Frontend contracts per §3.2
