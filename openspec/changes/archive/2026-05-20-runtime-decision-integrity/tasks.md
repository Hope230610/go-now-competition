## 1. Runtime Correctness Fixes

- [x] 1.1 Fix scoring rerank type mismatch in `ai_pipeline.py` — when `scored_candidates` contains dicts instead of archetype objects, the rerank path crashes silently. Fix the isinstance check and ensure `score_candidates()` receives correct types. **Governance: No governance impact. Bug fix only.**
- [x] 1.2 Fix per-item rerank mapping — when rerank produces new scores, ensure `context.selected_candidates` and `context.selected_archetype_name` are updated from the reranked list, not the original. **Governance: No governance impact.**
- [x] 1.3 Fix lazy-loading async safety in `_create_scoring_service` (`pipeline_adapter.py:76-84`) — the `get_success_rate` call may trigger lazy-loaded relationships on detached SQLAlchemy objects. Wrap in async-safe context or ensure eager loading. **Governance: No governance impact.**

## 2. Tracking Completion

- [x] 2.1 Add `context.fallback_used["scoring"]` tracking in `ai_pipeline.py:693-731` — set `True` on exception or when `resolved_scoring is None`, set `False` after successful rerank. **Governance: Activates existing fallback_governance.md §5 monitoring intent.**
- [x] 2.2 Add `context.fallback_used["behavioral_state"]` tracking in `pipeline_adapter.py:129-140` — set `True` in the existing `except` block. **Governance: No governance impact. Observability addition.**
- [x] 2.3 Add `context.fallback_used["constraint_gate"]` tracking in `ai_pipeline.py:637-639` — set `True` in the existing `except` block. **Governance: No governance impact. Observability addition.**

## 3. Decision Integrity Schema

- [x] 3.1 Create `DecisionIntegrityResponse` Pydantic model
- [x] 3.2 Add `decision_integrity` field to `AnalyzeResponse`

## 4. Integrity Aggregation

- [x] 4.1 Implement `build_decision_integrity(context)` function
- [x] 4.2 Wire `build_decision_integrity(context)` into AnalyzeResponse
- [x] 4.3 Add structured log line for decision_integrity

## 5. Ignition Gate Upgrade

- [x] 5.1 Update `runtime-ignition` L3 criteria
- [x] 5.2 Add integrity gate regression tests (11 tests, all passing)

## 7. Regression Tests

- [x] 7.1 Test scoring accepts ScoredArchetypeOutput
- [x] 7.2 Test integrity aggregation correctness
- [x] 7.3 Test full fallback detection

## 6. Vocabulary Freeze

- [x] 6.1 Add `decision-integrity` vocabulary to `openspec/project.md`
