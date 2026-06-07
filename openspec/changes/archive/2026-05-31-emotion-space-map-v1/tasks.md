## 1. Database Migration & Data Model

- [x] 1.1 Create `atmospheres` table with fields: atmosphere_id (string, PK), group (enum: safety/release/exploration/connection/observation), name_zh, name_en, valence_affinity (float -1.0 to 1.0), arousal_range (JSONB), description. Add CHECK constraints. Governance: group enum excludes personality/mental health terms.
- [x] 1.2 Create `scene_archetype_bridge` table with fields: scene_id (string), archetype_id (string), coverage (float 0.0-1.0), mapping_type (enum: direct/partial/inferred), created_at. Add unique constraint on (scene_id, archetype_id).
- [x] 1.3 Alter `places` table: add `atmosphere_id` (nullable FK to atmospheres), add `need_scores` (nullable JSONB: {recovery, exploration, connection, release}). No breaking changes.
- [x] 1.4 Alter `scenes` table: add `atmosphere_requirements` (JSONB array), add `need_dimensions` (JSONB object), add `archetype_id` (nullable string). Backward-compatible defaults (null).
- [x] 1.5 Create graph edge tables: `place_atmosphere_edges` (place_id, atmosphere_id, weight, source, explainability_template), `atmosphere_emotion_edges` (atmosphere_id, emotion_tag, weight, direction enum), `emotion_need_edges` (emotion_tag, need_type, weight), `need_scene_edges` (need_type, scene_id, weight). All with appropriate FK constraints and CHECK constraints.
- [x] 1.6 Create `scoring_weight_config` table: dimension (string PK), weight (float), min_bound (float), max_bound (float), updated_at, updated_by. Seed with default weights.
- [x] 1.7 Seed atmosphere catalog (5 groups with sub-atmospheres), scene_archetype_bridge mappings, and initial graph edge weights from existing YAML specs and category_affordance_mapping.py data.
- [x] 1.8 Seed scene atmosphere_requirements and need_dimensions from SCENE_REQUIRED_ATMOSPHERE and space_archetypes.yaml. Governance: verify no prohibited dimensions in seed data.

## 2. Atmosphere Classification Service

- [x] 2.1 Implement `Atmosphere` SQLAlchemy model (backend/app/models/discovery/atmosphere.py) with group enum, valence_affinity, arousal_range JSONB. Add relationship to Place. Governance: validate against PROHIBITED_DIMENSIONS on write.
- [x] 2.2 Implement `AtmosphereRegistry` service (backend/app/services/atmosphere_registry.py) with in-memory cache: get_all(), get_by_id(), get_by_group(), get_for_place(). Load at startup, refresh on invalidation.
- [x] 2.3 Implement atmosphere classification pipeline (backend/app/services/atmosphere_classifier.py): category→atmosphere rules, contextual_attrs inference, null fallback with logging. Port rules from category_affordance_mapping.py.
- [ ] 2.4 Write unit tests for AtmosphereRegistry and AtmosphereClassifier. Governance: test that prohibited dimension entries are rejected.

## 3. Graph Schema & Bridge

- [x] 3.1 Implement graph edge SQLAlchemy models: PlaceAtmosphereEdge, AtmosphereEmotionEdge, EmotionNeedEdge, NeedSceneEdge (backend/app/models/discovery/emotion_space_edges.py). All immutable with append-only semantics.
- [x] 3.2 Implement SceneArchetypeBridge model (backend/app/models/discovery/scene_archetype_bridge.py) with unique constraint on (scene_id, archetype_id).
- [x] 3.3 Implement SceneArchetypeBridgeRepository with methods: get_archetype_for_scene(scene_id), get_scenes_for_archetype(archetype_id), get_all_mappings().
- [x] 3.4 Implement graph edge repositories (backend/app/repositories/emotion_space_repository.py) with CRUD and traversal query methods. Governance: all writes audit-logged.
- [ ] 3.5 Write unit tests for graph models, bridge table, and repositories.

## 4. Unified Scoring Model

- [x] 4.1 Implement `EmotionSpaceScorer` service (backend/app/services/emotion_space_scorer.py) with the unified formula: raw_score = affinity×0.25 + need_match×0.20 + atmosphere_fit×0.15 + preference×0.15 + popularity×0.10 + freshness×0.10; final = raw × distance_decay × confidence. Include ScoredPlace with full score_breakdown.
- [x] 4.2 Implement individual component calculators: affinity_score (from place_scenes), need_match_score (dot product of user need vector × place need_scores), atmosphere_fit (atmosphere_id vs scene requirements), preference_weight (from PreferenceProfile), popularity (normalized), freshness (from RuntimeFreshness). Each as a pure function.
- [x] 4.3 Implement distance_decay function: e^(-0.3 × distance_km), defaulting to 1.0 when no user location.
- [x] 4.4 Implement `ScoringWeightConfig` repository for reading/writing weights from scoring_weight_config table. Include audit logging on weight changes. Governance: weight sum validation (must equal 0.95), individual weight bounds [0.05, 0.40].
- [x] 4.5 Implement `AdaptiveScoringService` extension: adjust weights based on behavioral state (hesitation → higher affinity, repetition → higher freshness) with governance constraints (no weight > 0.40).
- [ ] 4.6 Write unit tests for EmotionSpaceScorer: cold-start (no preferences), full-attribution place, zero-affinity place, distance decay at various ranges, adaptive weight adjustments. Governance: test weight bounds enforcement.

## 5. Graph Traversal & Need Resolution

- [x] 5.1 Implement graph traversal service (backend/app/services/graph_traversal.py): EmotionAnalysis → Need (top 2 via emotion_need_edges) → Scene (top 3 per need via need_scene_edges) → Place (via place_scenes). Record traversal path and edge metadata for explainability.
- [x] 5.2 Implement need vector computation: derive user need_vector from EmotionAnalysis.potential_needs + emotion_need_edges. Normalize to sum=1.0.
- [x] 5.3 Implement atmosphere preference derivation: map user valence/arousal to desired atmosphere group (negative valence → safety/release, positive valence → exploration/connection, high arousal → release/exploration, low arousal → safety/observation).
- [ ] 5.4 Write unit tests for graph traversal: single-need path, multi-need merge, missing edges, cold-start (no emotion data).

## 6. Integration — Migrate Existing Services

- [x] 6.1 Refactor `ScenePlaceMatcher` to delegate to `EmotionSpaceScorer` instead of using the multiplicative formula. Keep the existing interface but change internal scoring. Shadow mode: run old and new in parallel, log comparison for 2 weeks.
- [ ] 6.2 Refactor `POIRetrievalService` ranking to use `EmotionSpaceScorer`. Replace hardcoded `emotion_match * 0.6 + proximity * 0.3 + atmosphere * 0.1` with unified formula.
- [ ] 6.3 Refactor `NearbySearchService` ranking to use `EmotionSpaceScorer`. Replace `emotion_match * 0.6 + proximity * 0.4`.
- [ ] 6.4 Eliminate duplicate `ARCHETYPE_TO_EMOTION` dicts in place_lookup.py and poi_retrieval_service.py. Single source of truth in YAML. Both files read from the YAML mapping.
- [ ] 6.5 Wire `PipelineAdapter._create_scoring_service` to use the new `EmotionSpaceScorer` when ESM feature flag is enabled.
- [ ] 6.6 Write integration tests: verify that the refactored services produce equivalent or better ranked results compared to the old formulas using fixture data.

## 7. Batch Computation — Need Scores & Atmosphere

- [x] 7.1 Implement batch atmosphere classifier: run classification pipeline on all existing places without atmosphere_id. Report coverage percentage.
- [x] 7.2 Implement batch need_scores computer: compute need_scores for all places from atmosphere + emotion labels + behavior affordances. Handle places with insufficient data (null need_scores).
- [ ] 7.3 Run batch jobs and verify: ≥80% POI category coverage, identify unclassified places for manual review. Governance: verify no prohibited dimensions in computed values.

## 8. Explainability Integration

- [x] 8.1 Implement graph-edge explainability assembler: traverse the scoring path and concatenate edge explainability_templates with variable substitution (emotion_context, place_name, need_description). Output structured Chinese text.
- [ ] 8.2 Update `ExplainabilityAssembler` to use graph-edge templates when available, falling back to existing hardcoded mappings for places without graph edges.
- [ ] 8.3 Wire explainability into the recommendation response: each recommended place includes a `why_here` explanation assembled from the graph path.
- [ ] 8.4 Write unit tests for explainability: full graph path, partial path (missing edges), template variable substitution, fallback behavior.

## 9. Visualization & Debug Endpoints

- [x] 9.1 Implement debug endpoint schemas (backend/app/schemas/emotion_space_debug.py): HeatmapResponse, ClusterGraphResponse, NeedDistributionResponse, AtmosphereDistributionResponse, AffinityOverlayResponse.
- [x] 9.2 Implement `/api/v1/emotion-space/debug/heatmap` endpoint: aggregate places into spatial grid, compute emotion density and dominant emotion per cell. Gate behind GO_NOW_DEBUG_MODE env var.
- [x] 9.3 Implement `/api/v1/emotion-space/debug/cluster` endpoint: build graph nodes and edges for a given city or scene. Gate behind GO_NOW_DEBUG_MODE.
- [x] 9.4 Implement `/api/v1/emotion-space/debug/needs` and `/api/v1/emotion-space/debug/atmospheres` endpoints: aggregate need and atmosphere distributions for a city. Gate behind GO_NOW_DEBUG_MODE.
- [x] 9.5 Implement `/api/v1/emotion-space/debug/affinity` endpoint: compute per-place affinity overlay for a user. Gate behind GO_NOW_DEBUG_MODE.
- [ ] 9.6 Write integration tests for debug endpoints: verify responses match expected schemas, verify 404 when debug mode disabled.

## 10. Data Update Workflows

- [ ] 10.1 Implement daily update job (backend/app/scripts/daily_esa_refresh.py): refresh preference profiles (last 24h), recalculate affinity scores, update need_scores for places with new data. Idempotent upsert semantics.
- [ ] 10.2 Implement weekly calibration job (backend/app/scripts/weekly_esa_calibration.py): validate atmosphere classifications, recalibrate graph edge weights from 7-day feedback, detect recommendation loops.
- [ ] 10.3 Implement monthly optimization job (backend/app/scripts/monthly_esa_optimize.py): identify low-weight edges, detect bridge drift, compile graph health report.
- [ ] 10.4 Wire jobs into the orchestration scheduler or define cron entry points. Test idempotency and resumability.
- [ ] 10.5 Write unit tests for each update workflow: simulate data scenarios, verify idempotency, verify loop detection.

## 11. Discovery Feed Update

- [x] 11.1 Update `DiscoveryFeedResponse` schema to include `emotion_space_dimensions` field (need_vector, atmosphere_preference, graph_traversal_summary).
- [ ] 11.2 Update `feed_aggregator.py` to use graph traversal for Section 1 space curation instead of the current scene-only path. Include atmosphere_id and need_type in each card.
- [x] 11.3 Update `SpaceCurationCard` schema to include atmosphere_id, need_type, score_breakdown.
- [ ] 11.4 Write integration tests for the updated discovery feed: verify emotion_space_dimensions populated, verify cards include new fields, verify cold-start defaults.
