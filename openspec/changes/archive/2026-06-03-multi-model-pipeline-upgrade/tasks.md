## 1. Multi-Model Provider Infrastructure

- [x] 1.1 Create `backend/app/ai/consensus.py` — `ConsensusProvider` dataclass (name, provider_type, api_key_env, model_id, enabled) and `load_consensus_providers()` function that reads `AI_CONSENSUS_PROVIDERS` env var (JSON array), falling back to single-provider mode when unconfigured. **Governance**: No new budget impact; config only.

- [x] 1.2 Create `backend/app/ai/multi_client.py` — `MultiModelClient` class wrapping multiple `GeminiClient` instances. Method `invoke_parallel(prompt, timeout_s=5)` uses `asyncio.gather` with per-provider timeout, returns list of `(provider_name, response_text, latency_ms, error)`. **Governance**: Calls consume from consensus budget pool, not main pipeline budget.

- [x] 1.3 Create `backend/app/ai/consensus_aggregator.py` — `ConsensusAggregator` class with `aggregate(provider_results) -> ConsensusResult` method implementing majority-vote with confidence-weighted fallback. Returns structured `ConsensusResult` dataclass. **Governance**: Aggregation logic is rule-based, no LLM call.

## 2. PipelineAdapter Multi-Model Integration

- [x] 2.1 Modify `backend/app/services/pipeline_adapter.py` — Add `_make_consensus_emotion_callable()` method that creates a callable wrapping `MultiModelClient.invoke_parallel()` + `ConsensusAggregator.aggregate()`. Falls back to existing `_make_emotion_llm_callable()` when consensus providers are unavailable or budget exhausted. **Governance**: Consensus budget check before invocation; fallback logged.

- [x] 2.2 Modify `backend/app/services/pipeline_adapter.py` — Update `execute()` to pass the consensus emotion callable (or fallback) to `self._pipeline.execute()` as the `emotion_llm_call` parameter. The pipeline sees no difference — it receives a callable. **Governance**: Audit log records whether consensus or single-model path was used.

- [x] 3.3 Modify `backend/app/services/pipeline_adapter.py` — Add consensus audit logging in `_persist_results()`: write `consensus_method`, `provider_votes`, `consensus_degraded` into the session's `raw_analysis` JSON field. **Governance**: Consensus provenance available in governance audit trail.

## 3. Emotion-Scene Matching with Consensus Input

- [x] 3.1 Modify `backend/app/spec/runtime/ai_pipeline.py` — In `_wrap_emotion_llm()`, when the callable result contains `consensus_confidence`, multiply the scene mapping confidence by `min(1.0, consensus_confidence)`. When `consensus_degraded`, skip the adjustment. **Governance**: No budget impact; pure computation.

- [x] 3.2 Modify emotion scene resolution logic — When consensus result includes secondary emotions from 2+ providers, include those as supplementary tags in the scene candidate pool. Implement in the scene resolution step after primary emotion mapping. **Governance**: Expanded candidate pool logged for audit.

## 4. Dynamic Emotion Tag Scoring

- [x] 4.1 Create `backend/app/services/scoring/emotion_tag_scorer.py` — `EmotionTagScorer` class with `compute_fit(contextual_attrs, emotion, need_vector) -> float` method. Maps emotion to need preferences, scores each contextual_attr dimension (atmosphere, crowd_level, setting, noise_level), returns weighted average. **Governance**: New score component; weight governed by existing weight governance system.

- [x] 4.2 Modify `backend/app/services/scoring/` (unified scorer) — Add `emotion_tag_fit` as a new component in `RecommendationScore` computation. Default weight 0.12, configurable via weight governance config table. Ensure total weight sum remains 0.95 by adjusting proportionally. **Governance**: New weight registered in governance config; audit-logged on first setup.

- [x] 4.3 Modify `backend/app/spec/runtime/ai_pipeline.py` Step 2.95 — Inject `EmotionTagScorer` into POI retrieval, calling `compute_fit()` for each candidate place and incorporating the score into the unified ranking. **Governance**: Score breakdown includes `emotion_tag_fit` in explainability output.

## 5. Top-K POI Retrieval and Expression

- [x] 5.1 Modify `backend/app/spec/runtime/ai_pipeline.py` Step 2.95 — Change POI retrieval from Top-1 to Top-3 (configurable K). Sort candidates by unified recommendation score descending, return top K with full score breakdown. Handle edge cases: 0 candidates (fallback), 1-2 candidates (return what's available). **Governance**: K value logged; fallback path unchanged.

- [x] 5.2 Modify `backend/app/spec/runtime/ai_pipeline.py` Step 3 — Update expression generation to produce a recommendation reason per Top-K candidate. Use batch LLM call (all 3 candidates in one prompt) with sequential fallback. Each expression references specific place name and attributes, max 80 chars. **Governance**: Batch call counts as single LLM invocation for budget; sequential fallback counts per-call.

- [x] 5.3 Modify `PipelineResult` and `_build_response()` — Extend `PipelineResult` to hold a list of recommendation candidates. Update `_build_response()` in `pipeline_adapter.py` to populate `AnalyzeResponse.recommendations` with up to 3 `RecommendationItem` entries, each with `rank` field. **Governance**: Response structure change logged; backward-compatible.

## 6. Frontend Top-K Display

- [x] 6.1 Modify `go_now_frontend/src/pages/Result.tsx` — Update recommendation card rendering to handle 1-3 items. Add "AI 推荐" badge to rank-1 card. Display rank number on each card. Ensure horizontal scroll works with variable card count. **Governance**: UI-only change, no backend impact.

- [x] 6.2 Modify `go_now_frontend/src/store/useAppStore.ts` — Add `selectedRecommendationIndex: number | null` to Zustand state. Add `setSelectedRecommendation(index)` action. **Governance**: Client-side state only.

- [x] 6.3 Modify `go_now_frontend/src/pages/Result.tsx` — On "depart" button tap, set `selectedRecommendationIndex`, submit selection feedback via `submitFeedback` with `selection_context` (selected_rank, total_options, unselected_item_ids), then create action session for selected place. **Governance**: Selection feedback flows to existing feedback aggregation pipeline.

## 7. Selection Feedback Backend

- [x] 7.1 Modify feedback model — Add `selection_context` JSONB column to `recommendation_feedback` table via Alembic migration. Column is nullable, backward-compatible. **Governance**: New migration; existing records unaffected.

- [x] 7.2 Modify `backend/app/api/v1/` feedback endpoint — Extend explicit feedback endpoint to accept optional `selection_context` field. When present, create "chosen" feedback for selected item and "not_chosen" (value 0.2) feedback for unselected items, all in one atomic transaction. **Governance**: Backward-compatible; no `selection_context` behaves identically to current.

- [x] 7.3 Modify feedback aggregation — Add `rank_selection_rate` computation to feedback aggregator: `count(selected_rank == rank) / count(total_selection_events)` for ranks 1-3 over 90-day window. Flag `rank_divergence_signal` when rank-1 rate drops below 0.5 in 30-day window. **Governance**: New aggregation metric available for adaptive weight tuning; divergence signal logged.

## 8. Integration Testing

- [x] 8.1 Create `backend/tests/unit/test_consensus_aggregator.py` — Test majority vote, three-way disagreement, degraded fallback, and confidence weighting. **Governance**: Test coverage for consensus correctness.

- [x] 8.2 Create `backend/tests/e2e/test_multi_model_pipeline.py` — E2E test: mock 3 providers, verify consensus result flows through pipeline to `AnalyzeResponse` with Top-3 recommendations. Test single-provider fallback. **Governance**: E2E coverage for consensus + Top-K integration.

- [x] 8.3 Create `backend/tests/unit/test_emotion_tag_scorer.py` — Test `EmotionTagScorer.compute_fit()` with various emotion × contextual_attrs combinations, cold-start defaults, and missing attrs. **Governance**: Unit coverage for new scoring component.
