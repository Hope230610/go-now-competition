## 1. RecoveryGoal Domain

- [x] 1.1 Create `backend/app/services/route_planner/recovery_goal.py` with `RecoveryGoal` enum (5 values: RESTORE_ENERGY, REDUCE_STIMULATION, LIGHT_SOCIAL, RELEASE_PRESSURE, SEEK_NOVELTY) and Chinese display labels
- [x] 1.2 Implement emotion-to-RecoveryGoal mapping (fatigue→RESTORE_ENERGY, anxiety→REDUCE_STIMULATION, boredom→SEEK_NOVELTY, stress→RELEASE_PRESSURE, loneliness→LIGHT_SOCIAL, sadness→RESTORE_ENERGY, fallback→RESTORE_ENERGY)
- [x] 1.3 Implement need-to-RecoveryGoal resolution from existing EmotionNeedResult.need field for backward compatibility
- [x] 1.4 Define RecoveryGoal-to-scene-type affinity matrix with scores (0.0–1.0) for each goal × scene type pair
- [x] 1.5 Unit tests for RecoveryGoal enum, emotion mapping, need resolution, and affinity matrix

## 2. Scene Profile System

- [x] 2.1 Create `backend/app/services/route_planner/scene_profile.py` with `SceneProfile` frozen dataclass (quiet_score, recovery_score, social_score, novelty_score, energy_score)
- [x] 2.2 Build scene profile registry for 12 core scene types: quiet_cafe, park_bench, bookstore, river_walk, viewpoint, art_space, indie_shop, market, nature_trail, spa, community_space, open_square
- [x] 2.3 Implement `get_scene_profile(scene_id: str) -> SceneProfile` with fallback to default profile (all 0.5) for unknown scenes
- [x] 2.4 Implement `score_scene_goal_affinity(profile: SceneProfile, goal: RecoveryGoal) -> float` with goal-specific dimension weights
- [x] 2.5 Integrate SceneProfile lookup into `stop_scene_mapping.py` — enrich STOP_SCENE_MAP lookups with profile data
- [x] 2.6 Unit tests for SceneProfile construction, registry lookup, fallback, and affinity scoring

## 3. Recovery Route Generator

- [x] 3.1 Create `backend/app/services/route_planner/recovery_route_generator.py` with `RecoveryRouteGenerator` class that wraps RouteBuilder + RouteScorer
- [x] 3.2 Implement recovery narrative template system — Jinja2-style templates keyed on RecoveryGoal + stop sequence, producing per-step Chinese descriptions
- [x] 3.3 Write narrative templates for all 5 RecoveryGoals with warm, supportive tone matching project AI voice guidelines
- [x] 3.4 Implement `generate_recovery_route()` method: emotion → RecoveryGoal → recovery sequence → candidates → routes → recovery-first scoring → narrative assembly
- [x] 3.5 Ensure generator preserves existing RoutePlan structure (stops, legs, scores, risk_notes) and adds recovery_goal + recovery_narrative fields
- [x] 3.6 Unit tests for RecoveryRouteGenerator: emotion input → recovery-framed output, narrative generation, backward compatibility

## 4. Scoring Upgrade

- [x] 4.1 Add `RECOVERY_FIRST` preset to `ScoringWeights` in `route_scorer.py`: recovery_fit=0.30, emotion_fit=0.20, distance_cost=0.10, time_cost=0.10, crowd_risk=0.10, preference_match=0.10, novelty=0.10
- [x] 4.2 Rename "Recovery Value" dimension to "Recovery Fit" in RouteScoreBreakdown and update scoring logic to use SceneProfile affinity
- [x] 4.3 Implement new Recovery Fit scorer: sequence alignment (40%) + per-stop SceneProfile-to-RecoveryGoal affinity (60%)
- [x] 4.4 Update `_generate_explanation()` to use recovery-focused language for the RECOVERY_FIRST preset
- [x] 4.5 Unit tests for weight rebalance, Recovery Fit computation, and explanation generation

## 5. Schema & API Updates

- [x] 5.1 Add `RecoveryGoal` enum to `backend/app/schemas/route.py` (re-export from recovery_goal module)
- [x] 5.2 Add `recovery_goal: str` and `recovery_narrative: list[RecoveryStepNarrative]` fields to `RoutePlanResponse` schema
- [x] 5.3 Add `RecoveryStepNarrative` Pydantic model (step_number, scene_type, duration_minutes, description) to route schemas
- [x] 5.4 Update `POST /routes/plan` endpoint to use RecoveryRouteGenerator and return recovery-framed response
- [x] 5.5 Ensure backward compatibility — existing RoutePlan fields preserved, new fields are additive

## 6. Frontend: Recovery Route UI

- [x] 6.1 Add "生成恢复路线" secondary CTA button on `Result.tsx` — navigates to `/routes` with emotion + location context
- [x] 6.2 Update `RouteResult.tsx` header copy: "为你生成了恢复路径" + RecoveryGoal explanation card at top
- [x] 6.3 Update `RouteCard.tsx` to display recovery goal badge and recovery narrative in expanded view
- [x] 6.4 Update `RouteTimeline.tsx` stop reasons to use recovery-focused descriptions from API response
- [x] 6.5 Add recovery goal Chinese labels to frontend (RESTORE_ENERGY→"恢复能量", etc.)
- [x] 6.6 Update `apiService.ts` — add recovery_goal and recovery_narrative types to RoutePlanResponse interface

## 7. Integration & Verification

- [x] 7.1 End-to-end test: emotion "fatigue" → RecoveryGoal RESTORE_ENERGY → recovery-framed routes with narrative
- [x] 7.2 Verify backward compatibility: existing `/routes/plan` contract unchanged, new fields additive only
- [x] 7.3 Verify UI copy changes render correctly in browser — recovery framing on Result page and RouteResult page
