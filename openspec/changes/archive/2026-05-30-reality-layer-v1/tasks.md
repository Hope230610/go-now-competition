## 1. Data Model & Migration

- [x] 1.1 Create `Scene` entity model (scenes table: scene_id, name_zh, name_en, emotional_needs JSONB, energy_requirement enum, social_pressure enum, expected_duration_minutes JSONB, weather_suitability JSONB, spatial_type enum, description). Governance: new table, no impact on existing models.
- [x] 1.2 Create `PlaceScene` junction table (place_id FK, scene_id FK, affinity float, source enum, unique constraint on pair). Governance: new junction table, no impact on existing models.
- [x] 1.3 Create `BehaviorAffordance` table (place_id FK, affordance_type enum, confidence float, source enum). Governance: new table, no impact on existing models.
- [x] 1.4 Create `EmotionSceneRule` mapping table (emotion_tag, intensity_min/max, scene_id FK, base_confidence, weight). Governance: new table, no impact on existing models.
- [x] 1.5 Create `SceneResolutionLog` table (session_id, input_tags JSONB, matched_rules JSONB, output_candidates JSONB, low_confidence flag). Governance: new table, audit trail only.
- [x] 1.6 Create `RecommendationExplainability` table (session_id, recommendation_item_id, scene_resolution_log_id, reasoning_chain JSONB). Governance: new table, audit trail only.
- [x] 1.7 Extend `Place` model with `behavior_affordances` JSONB field (default empty array). Governance: additive column, backward-compatible.
- [x] 1.8 Extend `RecommendationFeedback` model with `scene_id` (nullable FK) and `reasoning_chain` (nullable JSONB). Governance: additive nullable columns, backward-compatible.
- [x] 1.9 Write Alembic migration for all new tables and column additions. Governance: migration must be reversible, no data loss.

## 2. Scene Registry

- [x] 2.1 Create Pydantic schemas for Scene (SceneCreate, SceneResponse, SceneListResponse). Governance: new schemas, no impact on existing.
- [x] 2.2 Create `SceneRepository` with async methods: get_all, get_by_id, get_by_emotion_tag, create, update. Governance: new repository, no impact on existing.
- [x] 2.3 Create `SceneRegistry` service with in-memory caching, refresh invalidation, and get_scene_candidates(emotion_tags, intensity) method. Governance: new service, no impact on existing.
- [x] 2.4 Seed default 7 scene archetypes (quiet_recovery, gentle_walk, photo_exploration, people_watching, comfort_food, focus_session, urban_escape) with complete attributes. Governance: seed data only.
- [x] 2.5 Create `GET /api/v1/scenes` endpoint returning full scene catalog. Governance: new endpoint, no impact on existing APIs.
- [x] 2.6 Create `POST /api/v1/scenes` admin endpoint for runtime scene creation. Governance: new admin endpoint, no impact on existing APIs.

## 3. Emotion-Scene Mapping

- [x] 3.1 Create Pydantic schemas for EmotionSceneRule (RuleCreate, RuleResponse). Governance: new schemas, no impact on existing.
- [x] 3.2 Create `EmotionSceneRuleRepository` with CRUD methods. Governance: new repository, no impact on existing.
- [x] 3.3 Create seed mapping rules for all 7 scenes (fatigue→quiet_recovery, boredom→gentle_walk, stress→quiet_recovery, loneliness→people_watching, etc.). Governance: seed data, auditable rules.
- [x] 3.4 Create `SceneResolutionService` implementing deterministic mapping algorithm: collect tags → find rules → compute scores → deduplicate → rank → return top 3. Governance: new service, no impact on existing pipeline.
- [x] 3.5 Implement confidence model: base_confidence × intensity_match_factor × emotion_clarity_factor. Governance: pure computation, auditable.
- [x] 3.6 Implement fallback to default scene "quiet_recovery" when no rules match (confidence 0.3). Governance: graceful degradation, logged.
- [x] 3.7 Create `SceneResolutionLogRepository` and implement resolution logging with low_confidence flag. Governance: audit trail, no impact on existing.

## 4. Scene-Place Matching

- [x] 4.1 Create Pydantic schemas for PlaceScene, BehaviorAffordance, PlaceMatchResult. Governance: new schemas, no impact on existing.
- [x] 4.2 Create `PlaceSceneRepository` with methods: find_by_scene, find_by_place, upsert_affinity. Governance: new repository, no impact on existing.
- [x] 4.3 Create `BehaviorAffordanceRepository` with methods: find_by_place, find_by_affordance_type. Governance: new repository, no impact on existing.
- [x] 4.4 Create category-to-affordance YAML mapping table (咖啡厅→[solo_sit, quiet_eat], 图书馆→[study_work, solo_sit], etc.). Governance: seed config, auditable.
- [x] 4.5 Create `ScenePlaceMatcher` service implementing score formula: scene_affinity × atmosphere_fit × distance_decay × preference_adjustment. Governance: new service, pure computation.
- [x] 4.6 Implement atmosphere_fit computation comparing place contextual_attrs against scene requirements. Governance: pure computation, auditable.
- [x] 4.7 Extend `PlaceRepository` with find_by_scene and find_by_affordance async methods. Governance: additive methods, no impact on existing.
- [x] 4.8 Create seed place-scene associations for existing 15 seed places. Governance: seed data enrichment.

## 5. Discovery Feed Refactor

- [x] 5.1 Extend discovery feed card schema with scene_id, scene_name, emotion_rationale, match_score fields (additive, backward-compatible). Governance: additive fields, no breaking change.
- [x] 5.2 Modify space_curation card generation to use scene-first resolution: resolve scene → match places → bind cards. Governance: modifies existing behavior, requires A/B test consideration.
- [x] 5.3 Implement feed fallback: when no emotion context, use default scenes (quiet_recovery, gentle_walk) with nearby places. Governance: graceful degradation.
- [x] 5.4 Ensure feed backward compatibility: cards without place_id remain valid for clients that don't expect real places. Governance: backward-compatible, no breaking change.

## 6. Explainability

- [x] 6.1 Create rationale template registry with Chinese templates for each scene transition (fatigue_to_quiet_recovery, boredom_to_gentle_walk, etc.). Governance: seed config, auditable.
- [x] 6.2 Create `ReasoningChain` Pydantic model (emotion_tags, emotion_intensity, scene_id, scene_name, match_score, rationale_key). Governance: new schema, no impact on existing.
- [x] 6.3 Create `ExplainabilityAssembler` service that builds reasoning chains from scene resolution + place match results. Governance: new service, no impact on existing.
- [x] 6.4 Extend recommendation item response with reasoning_chain field (additive, nullable, backward-compatible). Governance: additive field, no breaking change.
- [x] 6.5 Create `RecommendationExplainabilityRepository` for persisting audit records. Governance: new repository, audit trail only.
- [x] 6.6 Create `GET /api/v1/analytics/recommendation-reasons` endpoint for scene/rationale aggregation analytics. Governance: new read-only endpoint, no impact on existing.

## 7. Pipeline Integration

- [x] 7.1 Insert `scene_resolution` stage into orchestration pipeline between scenario_reasoning and recommendation_generation. Governance: pipeline modification, must not break existing stages.
- [x] 7.2 Implement scene context propagation: resolved scenes stored in EmotionSession context for downstream consumption. Governance: additive context field, backward-compatible.
- [x] 7.3 Implement pipeline error handling: scene resolution failure → log error, set scene_resolution to null, continue to recommendation. Governance: graceful degradation, no blocking.
- [x] 7.4 Modify recommendation generation to consume scene context when available, fall back to existing emotion-to-place when not. Governance: backward-compatible, fallback to existing behavior.
- [x] 7.5 Implement empty rule table fallback: use default scene "quiet_recovery" with base confidence 0.3. Governance: graceful degradation, logged.

## 8. Feedback Loop

- [x] 8.1 Modify feedback creation to populate scene_id and reasoning_chain from recommendation item. Governance: additive fields, backward-compatible.
- [x] 8.2 Implement scene-level feedback aggregation (per-scene success rates with minimum 5-feedback threshold). Governance: new aggregation logic, no impact on existing.
- [x] 8.3 Implement scene_place affinity update from feedback: positive → +0.05 affinity, negative → -0.03 affinity (capped/floored). Governance: adaptive behavior, logged.
- [x] 8.4 Create `GET /api/v1/users/{user_id}/feedback/scene-stats` endpoint. Governance: new read-only endpoint, no impact on existing.

## 9. Testing & Verification

- [x] 9.1 Write unit tests for SceneResolutionService: single emotion mapping, multiple emotion combination, no-match fallback, low-confidence flagging. Governance: test coverage for deterministic logic.
- [x] 9.2 Write unit tests for ScenePlaceMatcher: score formula computation, atmosphere_fit calculation, distance decay, preference adjustment. Governance: test coverage for scoring logic.
- [x] 9.3 Write unit tests for ExplainabilityAssembler: reasoning chain construction, template rendering, missing template fallback. Governance: test coverage for explainability.
- [x] 9.4 Write integration tests for pipeline scene resolution stage: happy path, error degradation, backward compatibility without scene context. Governance: integration test for pipeline modification.
- [x] 9.5 Write API contract tests: GET /scenes, discovery feed with scene fields, recommendation response with reasoning_chain. Governance: API contract verification.
- [x] 9.6 Write tests for feedback loop: scene context in feedback, scene-level aggregation, affinity update from feedback. Governance: test coverage for adaptive behavior.
