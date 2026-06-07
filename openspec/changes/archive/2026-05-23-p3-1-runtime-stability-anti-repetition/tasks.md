## 1. Data Layer — DB Models & Migration

- [x] 1.1 Create `runtime_metrics` table model (RuntimeMetricRecord: user_id, metric_name, metric_value, window_start, window_end, computed_at) — Governance: new table, non-breaking
- [x] 1.2 Create `freshness_adjustments` table model (FreshnessAdjustmentRecord: user_id, session_id, repetition_penalty, diversity_boost, novelty_weight, freshness_score, computed_at) — Governance: new table, non-breaking
- [x] 1.3 Create `prompt_drift_snapshots` table model (PromptDriftSnapshot: session_id, user_id, prompt_hash, input_hash, is_drift, recorded_at) — Governance: new table, non-breaking
- [x] 1.4 Write Alembic migration for all 3 new tables with proper indexes (user_id, session_id, created_at) — Governance: migration required before service layer

## 2. RecommendationFreshnessService

- [x] 2.1 Implement `compute_repetition_score(db, user_id, place_type, n_sessions=5) -> float` — queries UserBehaviorEvent + RecommendationFeedback for recent place_type frequency — Governance: no pipeline change, read-only query
- [x] 2.2 Implement `compute_diversity_entropy(db, user_id, n_sessions=10) -> float` — Shannon entropy over place_type distribution — Governance: pure computation, no side effects
- [x] 2.3 Implement `compute_novelty_elasticity(db, user_id) -> float` — ratio of new place_types accepted vs rejected in recent sessions — Governance: read-only
- [x] 2.4 Implement `compute_freshness_adjustment(db, user_id, candidate_place_types) -> FreshnessAdjustment` — aggregates above signals into adjustment output — Governance: data class output, no side effects
- [x] 2.5 Write unit tests for repetition_score, diversity_entropy, novelty_elasticity, and freshness_adjustment with cold-start, normal, and degraded scenarios — Governance: test-only

## 3. ScoringService Upgrade

- [x] 3.1 Update `WEIGHTS` dict: emotion_match=0.25, scenario_fit=0.20, behavioral_freshness=0.15, diversity_recovery=0.15, novelty_elasticity=0.10, context_relevance=0.10 — Governance: weight change, affects scoring output
- [x] 3.2 Replace `_compute_history_boost` with `_compute_behavioral_freshness` that combines success_rate × diversity_entropy × novelty_elasticity — Governance: scoring logic change
- [x] 3.3 Add `repetition_penalty` and `fatigue_risk` as subtractive terms in `score_candidates` — Governance: new scoring dimensions
- [x] 3.4 Update `_create_scoring_service` in PipelineAdapter to accept FreshnessAdjustment and inject into ScoringService constructor — Governance: pipeline integration point
- [x] 3.5 Update `RecommendationItem.metadata_` JSONB to include new score components (behavioral_freshness, repetition_penalty, fatigue_risk) — Governance: schema evolution, backward compatible
- [x] 3.6 Write unit tests for new scoring formula with cold-start, warm, and degraded scenarios — Governance: test-only

## 4. RuntimeObservatoryService

- [x] 4.1 Implement `detect_recommendation_loops(db, user_id, threshold=3) -> list[LoopSignal]` — scans BehaviorPolicyLog for repeated archetypes — Governance: read-only query
- [x] 4.2 Implement `detect_emotional_recurrence(db, user_id, consecutive=4) -> RecurrenceSignal | None` — scans EmotionAnalysis for persistent unresolved emotions — Governance: read-only
- [x] 4.3 Implement `detect_fatigue_cascade(db, user_id) -> CascadeSignal | None` — correlates UserBehaviorState.fatigue_level trend with success_signal trend — Governance: read-only
- [x] 4.4 Implement `detect_motivation_decay(db, user_id, window=10) -> DecaySignal | None` — tracks satisfaction trend for motivation-bearing sessions — Governance: read-only
- [x] 4.5 Implement `compute_health_score(db, user_id) -> RuntimeHealthScore` — aggregates all detection signals into composite score — Governance: computation only
- [x] 4.6 Write unit tests for each detector with healthy, warning, and critical scenarios — Governance: test-only

## 5. RecommendationReplayService

- [x] 5.1 Implement `assemble_replay(db, session_id) -> ReplayData` — JOINs EmotionAnalysis + UserBehaviorState + BehaviorPolicyLog + Recommendation + RecommendationFeedback via session_id — Governance: read-only assembly
- [x] 5.2 Implement replay response schema (ReplayResponse Pydantic model) with nullable fields for missing data — Governance: new API schema
- [x] 5.3 Implement `GET /api/v1/runtime/replay/{session_id}` endpoint with 404 handling — Governance: new endpoint, non-breaking

## 6. Runtime Metrics API Endpoints

- [x] 6.1 Implement `GET /api/v1/runtime/health` endpoint — returns health_score + flagged signals — Governance: new read-only endpoint
- [x] 6.2 Implement `GET /api/v1/runtime/loops` endpoint — returns detected recommendation loops — Governance: new read-only endpoint
- [x] 6.3 Implement `GET /api/v1/runtime/diversity` endpoint — returns diversity_entropy + place_type distribution — Governance: new read-only endpoint
- [x] 6.4 Implement `GET /api/v1/runtime/drift` endpoint — returns prompt drift indicators — Governance: new read-only endpoint

## 7. Context Budget Policy

- [x] 7.1 Define context budget constants (current_session=300, behavior_state=250, memory_recall=150, preference_signals=150, intervention_policy=200, observatory_flags=100 tokens) — Governance: hardcoded limits
- [x] 7.2 Implement `BehavioralContextCompiler.compile(raw_context, budgets) -> CompiledContext` — signal extraction → relevance ranking → compression → prompt-ready output — Governance: prompt modification
- [x] 7.3 Implement priority-based compression: retain current_state, fatigue_level, last_emotion, success_signal; compress recent_patterns, place_type_success, intervention_type_success — Governance: prompt content control
- [x] 7.4 Integrate BehavioralContextCompiler into PipelineAdapter's `_build_response` path, replacing direct `format_behavioral_context_for_prompt` call — Governance: pipeline integration
- [x] 7.5 Write tests for context budget enforcement with under-budget, over-budget, and priority-compression scenarios — Governance: test-only

## 8. Prompt Drift Detection

- [x] 8.1 Implement prompt hash computation (SHA-256 of compiled prompt string) — Governance: pure computation
- [x] 8.2 Implement drift detection: compare input_hash (SHA-256 of user_input + behavioral_context) with prompt_hash across sessions — Governance: read-only comparison
- [x] 8.3 Record PromptDriftSnapshot on each pipeline execution — Governance: write-once per session
- [x] 8.4 Write tests for drift detection with identical inputs producing same/different prompts — Governance: test-only

## 9. Integration & Verification

- [x] 9.1 Wire FreshnessService into PipelineAdapter._create_scoring_service (Phase 1 integration point) — Governance: pipeline modification
- [x] 9.2 Wire ObservatoryService check into post-pipeline flow (log health score, flag degradation) — Governance: pipeline modification
- [x] 9.3 Wire ContextCompiler into motivation prompt assembly — Governance: prompt modification
- [x] 9.4 Run full test suite (existing 677 tests + new tests) to verify no regressions — Governance: regression gate
- [x] 9.5 Verify all new endpoints via API smoke tests — Governance: API verification
