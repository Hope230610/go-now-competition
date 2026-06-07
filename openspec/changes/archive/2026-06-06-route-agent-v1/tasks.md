## 1. ParsedIntent Schema & Domain Models

- [x] 1.1 Add `ParsedIntent` Pydantic model to `backend/app/schemas/route.py` with 11 fields (primary_goal, mood, duration_minutes, travel_radius_km, food_required, queue_tolerance, walking_preference, budget_level, companions, must_have, avoid) and `to_constraint_set()` method
- [x] 1.2 Add `history_affinity` field (default 0.5) to `RouteScoreBreakdown` schema in `backend/app/schemas/route.py`
- [x] 1.3 Add `history_affinity` to `ScoringWeights` dataclass and `as_dict()` in `backend/app/services/route_planner/route_scorer.py` (rebalance all weights to sum=1.0)
- [x] 1.4 Add `history_affinity` to `RECOVERY_FIRST_WEIGHTS` and all `ADJUSTMENT_PRESETS`
- [x] 1.5 Create `backend/app/domain/__init__.py`, `backend/app/domain/emotion/__init__.py`, `backend/app/domain/emotion/recovery_sequence.py` — define RecoveryPhase enum, PhaseConstraint, RecoverySequenceDomain, and 8 predefined recovery curves mapping from existing emotion tags
- [x] 1.6 Create `backend/app/domain/place/__init__.py`, `backend/app/domain/place/emotion_tags.py` — define PlaceEmotionTag enum (8 tags) and PlaceEmotionProfile model

## 2. Place Emotion Tags — SceneProfile Extension

- [x] 2.1 Add `nature_score`, `foodie_score`, `creative_score` fields (default 0.5) to `SceneProfile` dataclass in `backend/app/services/route_planner/scene_profile.py`
- [x] 2.2 Update all 12 SCENE_PROFILES entries with explicit nature_score, foodie_score, creative_score values
- [x] 2.3 Update `score_scene_goal_affinity()` to include new dimensions in GOAL_DIMENSION_WEIGHTS where relevant (e.g., nature_score for RESTORE_ENERGY, foodie_score for SEEK_NOVELTY)
- [x] 2.4 Add `to_emotion_profile()` method on SceneProfile that maps 8 dimensions to PlaceEmotionTag weights

## 3. LLM Intent Parser

- [x] 3.1 Create `backend/app/services/route_agent/__init__.py`
- [x] 3.2 Create `backend/app/prompts/intent_parsing.txt` — Chinese prompt for intent parsing with ParsedIntent JSON schema, 16 emotion tag vocabulary, examples of implicit intent extraction
- [x] 3.3 Create `backend/app/services/route_agent/intent_parser.py` — `IntentParser` class with `async parse(user_text: str) -> ParsedIntent` method: calls GeminiClient.generate_raw(), parses JSON via _extract_json(), validates via Pydantic; fallback to extract_constraints() + default ParsedIntent on failure; structlog for fallback detection

## 4. LLM Route Planner Agent

- [x] 4.1 Create `backend/app/prompts/route_planning.txt` — Chinese prompt for route planning: injects ParsedIntent, candidate POIs (with emotion tags), recovery sequence as hard constraint, preference profile summary; outputs 3 RouteCandidates with per-stop reasoning
- [x] 4.2 Create `backend/app/services/route_agent/route_planner.py` — `LLMRoutePlanner` class with `async plan(parsed_intent, candidates, recovery_sequence, preference_profile) -> list[LLMRouteCandidate]`: calls GeminiClient.generate_raw(), validates output place_ids against candidate pool, filters invalid stops, falls back to RouteBuilder on failure
- [x] 4.3 Add `LLMRouteCandidate` and `LLMRouteStopCandidate` Pydantic models to `backend/app/schemas/route.py` for LLM route planner intermediate output

## 5. Preference Injection — History Affinity Scorer

- [x] 5.1 Implement `_score_history_affinity()` in `RouteScorer`: accept `preference_profile: PreferenceProfile | None` parameter, compute score from place_type signals
- [x] 5.2 Update `score_route()` and `score_routes()` signatures to accept optional `preference_profile` parameter
- [x] 5.3 Update `_generate_explanation()` to include history_affinity dimension explanation
- [x] 5.4 Add structlog output for preference injection: top place_type signals and per-route history_affinity score

## 6. RecoveryRouteGenerator — Upgrade Orchestrator

- [x] 6.1 Update `RecoveryRouteGenerator.__init__()` to instantiate `IntentParser` and `LLMRoutePlanner`
- [x] 6.2 Update `RecoveryRouteGenerator.generate()`: Step 3 → call IntentParser.parse() with fallback to extract_constraints(); Step 5 → call LLMRoutePlanner.plan() with fallback to RouteBuilder.build_routes()
- [x] 6.3 Update `RecoveryRouteGenerator.generate()`: load PreferenceProfile from PreferenceExtractionService (if user_id available), pass to RouteScorer
- [x] 6.4 Add structlog for LLM vs fallback routing: `route_agent.intent_source=llm|rules`, `route_agent.planner_source=llm|rules`
- [x] 6.5 Add structlog for recovery sequence detection: `route_agent.recovery_sequence` logging the detected sequence phases

## 7. Integration & End-to-End Wiring

- [x] 7.1 Update `routes.py` API endpoint: pass user_id from request state to RecoveryRouteGenerator for preference loading
- [x] 7.2 Update `_generate_explanation()` style_summaries to include LLM reasoning when available (from RouteCandidate.reasoning)
- [x] 7.3 Ensure route stop_reason falls back gracefully: LLM reasoning > template reason > default

## 8. Tests

- [x] 8.1 Create `backend/tests/test_intent_parser.py` — test ParsedIntent parsing from various Chinese inputs, test LLM fallback behavior, test to_constraint_set() mapping
- [x] 8.2 Create `backend/tests/test_llm_route_planner.py` — test LLM route output validation, test place_id filtering, test fallback to RouteBuilder
- [x] 8.3 Create `backend/tests/test_recovery_sequence_domain.py` — test all 8 recovery curves, test duration_ratio sums, test scene affinity consistency
- [x] 8.4 Create `backend/tests/test_place_emotion_tags.py` — test SceneProfile extension, test 12 scene type tag values, test to_emotion_profile()
- [x] 8.5 Create `backend/tests/test_history_affinity.py` — test scoring with/without preference profile, test cold start, test weight sums
- [x] 8.6 Create `backend/tests/test_route_agent_integration.py` — end-to-end test: user text → IntentParser → LLMRoutePlanner → RouteScorer → RoutePlanResponse
