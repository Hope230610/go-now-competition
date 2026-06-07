## 1. Repository Layer — Memory Recall Query

- [x] 1.1 Add `get_last_successful_outing(user_id, lookback_days=14)` method to `RecommendationRepository`. Query: `went_out=True AND mood_after NOT IN ('worse', None) AND feedback_at > now - 14 days`, ordered by `feedback_at DESC`, limit 1. Join `EmotionSession` → `EmotionAnalysis` for emotion context. **Governance impact:** Extends existing repository; no new tables or migrations. Aligns with `recovery-memory` dual-purpose declaration.

- [x] 1.2 Add unit test for `get_last_successful_outing`: verify it returns the most recent qualifying outing, excludes `mood_after='worse'`, excludes `mood_after=None`, respects 14-day window, handles cold start (no outings). **Governance impact:** Test-only; no production change.

## 2. Memory Enrichment Layer

- [x] 2.1 Create `build_memory_context(recommendation, emotion_analysis)` function in `state_loader.py`. Accepts a Recommendation + EmotionAnalysis pair, returns an optional formatted memory snippet STRING (not a dict). Format: `[Memory]\n{time_delta}, when you felt {emotion}, you went for {activity}. You {outcome} afterward.`. Time delta computed from `feedback_at` relative to now. Returns `None` if data is incomplete. **Governance impact:** Pure function, no state mutation. Extends existing `state_loader.py` module. Hard rule: returns string, NOT structured data.

- [x] 2.2 Create `is_recallable_outing(recommendation)` safety filter function in `state_loader.py`. Returns `True` only when `went_outcome=True AND mood_after NOT IN ('worse', None)`. This is the hard safety boundary — must be testable in isolation. **Governance impact:** Safety-critical filter; must have dedicated test coverage.

- [x] 2.3 Add unit tests for `build_memory_context`: verify correct formatting with full data, graceful handling of missing location_name (fall back to activity_type), time delta calculation (today, 3 days ago, 14 days ago), returns None for incomplete data. **Governance impact:** Test-only.

- [x] 2.4 Add unit test for `is_recallable_outing`: verify `mood_after='worse'` → False, `mood_after=None` → False, `went_outcome=False` → False, `mood_after='better'` → True, `mood_after='same'` → True, `went_outcome=True + mood_after='much_better'` → True. **Governance impact:** Safety validation test.

## 3. Pipeline Integration

- [x] 3.1 Modify `pipeline_adapter.py` `execute()` method: after `load_behavioral_context()` (line ~193), add memory recall call. Query `get_last_successful_outing(user_id)`. If result exists and passes `is_recallable_outing()`, call `build_memory_context()` to get a string. Pass this string (or empty string) to `format_behavioral_context_for_prompt()`. Do NOT store memory in `context.behavioral_context` dict. **Governance impact:** Enriches existing data flow; no new pipeline step, no new context variable, no prompt contract change. Hard rule: memory is string-parameter, not dict-key.

- [x] 3.2 Modify `format_behavioral_context_for_prompt()` in `state_loader.py`: add `memory_snippet: str = ""` parameter. When non-empty, append after statistics block with blank line separator. When empty, append neutral continuity phrase: "最近几天你主要在处理日常状态。" Output is always a flat string. **Governance impact:** Extends existing formatting function signature; backward compatible (default param). Hard rule: string-appended, not structured.

- [x] 3.3 Add priority rule to motivation prompt compiler: in `_compile_motivation()` in `prompt_compiler.py`, add instruction under `## 关键要求`: "Use the memory snippet for narrative tone only. Use behavioral statistics for emotional intensity calibration. Do not let positive memory override negative behavioral trends." **Governance impact:** Prompt instruction change; no template variable change. This is the "personality stabilizer."

- [x] 3.4 Add observability logging: emit `pipeline.memory_recall` structlog event with `user_id`, `recall_found` (bool), `memory_injected` (bool), `outings_eligible` (int count). Place in pipeline_adapter after recall query. **Governance impact:** Observability only; no functional change.

## 4. Integration Testing

- [x] 4.1 Add integration test: mock a user with one successful outing (went_out=True, mood_after='better') → verify formatted behavioral_context string contains a `[Memory]` block. **Governance impact:** Test-only; validates end-to-end data flow.

- [x] 4.2 Add integration test: mock a user with only negative outings (mood_after='worse') → verify formatted behavioral_context contains NO memory block, but DOES contain neutral continuity phrase. **Governance impact:** Safety + cold-start regression test.

- [x] 4.3 Add integration test: mock a cold-start user (no outings) → verify no errors, formatted behavioral_context contains statistics + neutral phrase, motivation prompt renders correctly. **Governance impact:** Cold-start personality continuity test.

- [x] 4.4 Add integration test: verify recommendation prompt is NOT affected by memory enrichment (no memory data in recommendation prompt variables). **Governance impact:** Statelessness boundary test.

- [x] 4.5 Add test for priority rule: mock behavioral_context with low success_rate + positive memory → verify motivation prompt contains both and the priority instruction is present. **Governance impact:** Personality stabilizer validation.

## 5. Spec Archival

- [x] 5.1 Run `openspec verify` to validate all specs are correctly structured and acceptance criteria are met. **Governance impact:** Spec governance validation.

- [x] 5.2 Archive the change with `openspec archive` once all tests pass. Update `openspec/specs/continuity-recall/spec.md` with the finalized spec. **Governance impact:** Formalizes the new capability in the spec registry.
