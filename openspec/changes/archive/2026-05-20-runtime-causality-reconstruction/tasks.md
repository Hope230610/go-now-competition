# Tasks: Runtime Causality Reconstruction

## 1. Scoring Fix (A1) — Fix Data Path

- [x] **1.1** Create late-bound scoring callable in `pipeline_adapter.py`. Instead of creating `ScoringService` before pipeline execution, create a factory function that generates scoring service with real emotion/scenario params after they're available. Governance: modifies existing service wiring, no new logic.
- [x] **1.2** Modify `ai_pipeline.py` step 2.9 to accept late-bound scoring callable. Scoring step calls the factory to get a configured `ScoringService` with real `success_rate`. Governance: modifies step 2.9 execution, backward compatible (None check already exists).
- [x] **1.3** Update `FeedbackStatus` enum to include `COMPLETED` in the Alembic migration. Current migration defines `pending`, `submitted`, `expired` but not `completed`. Add new migration to fix enum drift. Governance: DB migration fix, additive enum value.
- [x] **1.4** Update `SessionStatus` handling in `EmotionSessionRepository.update_status()` to handle P2 states (`ACTIVE`, `FEEDBACK_PENDING`, `CLOSED`). Add if/elif branches. Governance: extends existing method, no existing logic changed.

## 2. Behavioral State Entity (A2) — New Core Entity

- [x] **2.1** Create `models/behavior/user_behavior_state.py` with `UserBehaviorState` SQLAlchemy model. Fields: `user_id` (PK), `current_state`, `momentum`, `resistance_level`, `activation_capacity`, `last_emotion`, `last_archetype`, `last_intervention`, `recent_patterns` (JSON), `trajectory` (JSON), `success_signal`, `updated_at`. Governance: new model file, additive to schema.
- [x] **2.2** Create Alembic migration `xxxx_add_user_behavior_state.py`. Table `user_behavior_state` with unique index on `user_id`. Governance: new migration, additive table, no existing tables modified.
- [x] **2.3** Create `repositories/behavior_state.py` with `BehaviorStateRepository`: `get_by_user_id(user_id)`, `upsert(user_id, state)`. Governance: new repository, additive to data access layer.
- [x] **2.4** Add `UserBehaviorState` to `models/__init__.py` exports. Governance: additive export.

## 3. Behavioral Aggregation (A3) — Log → State

- [x] **3.1** Create `services/behavior/behavior_aggregator.py` with `BehaviorAggregator` class. Implement `compute_state(feedbacks) -> str`: derive behavioral state from last 5 feedback outcomes (frozen/resistant/activated/exploratory/recovering/overloaded). Governance: new service file, pure computation, no existing logic.
- [x] **3.2** Implement `compute_momentum(feedbacks) -> float`: slope of success signal over last 10 sessions. Returns -1.0 to 1.0. Governance: pure computation.
- [x] **3.3** Implement `compute_resistance(feedbacks, logs) -> float`: ratio of "didn't go out" to total recommendations. Returns 0.0 to 1.0. Governance: pure computation.
- [x] **3.4** Implement `extract_patterns(logs) -> list[str]`: extract recurring behavioral patterns from InteractionLog (e.g., "prefers_cafe_when_stressed", "night_walk_success"). Governance: pure computation, pattern extraction.
- [x] **3.5** Implement `compute(user_id, db) -> UserBehaviorState`: orchestration function that fetches feedbacks/logs, computes all state fields, returns assembled `UserBehaviorState`. Governance: orchestrator, reads existing data, produces new entity.
- [x] **3.6** Write unit tests for behavioral aggregator: test state derivation for each of 6 states, test momentum computation, test cold start (0-1 feedbacks), test trajectory array management. Governance: test only.

## 4. Pipeline Context Injection (A4) — Cross-Session Memory

- [x] **4.1** Extend `PipelineContext` dataclass in `spec/runtime/context.py`: add `user_behavior_state: UserBehaviorState | None = None`, `behavioral_context: dict`, `trajectory_summary: dict`. Governance: additive dataclass fields with defaults, no existing logic affected.
- [x] **4.2** Create `services/behavior/state_loader.py` with `load_behavioral_context(user_behavior_state) -> dict`: convert `UserBehaviorState` to injectable context dict for prompts. Governance: new file, pure transformation.
- [x] **4.3** Create `build_trajectory_summary(user_behavior_state) -> dict`: compute trajectory direction (upward/downward/stable), velocity (sessions per state change), and recent state sequence from stored trajectory array. Governance: pure computation.
- [x] **4.4** Modify `pipeline_adapter.py` `execute()`: after constructing `PipelineContext`, load `UserBehaviorState` via `BehaviorStateRepository`, populate `user_behavior_state`, `behavioral_context`, `trajectory_summary` on context. Governance: modifies pipeline initialization, additive context fields.
- [ ] **4.5** Write integration test: verify `PipelineContext` has populated `behavioral_context` after state loading (with mock UserBehaviorState). Governance: test only.

## 5. Motivation Prompt Injection (A5) — Behavioral Continuity

- [x] **5.1** Extend motivation prompt template in `spec/core/` YAML: add `{{behavioral_context}}` placeholder section with instructions for the LLM to reference behavioral patterns naturally. Governance: modifies prompt template, additive placeholder.
- [x] **5.2** Modify `_wrap_motivation_llm()` in `ai_pipeline.py`: render `{{behavioral_context}}` with formatted context from `context.behavioral_context`. Include recent trajectory, patterns, and momentum summary. Governance: modifies prompt rendering, additive data injection.
- [ ] **5.3** Verify prompt injection does not violate `AIBehaviorController` anti-manipulation rules (NO_FEAR, NO_EXAGGERATION, NO_DISPARAGE, NO_URGENCY). Run existing behavior controller tests. Governance: verification only, no code change.
- [ ] **5.4** Write test: verify motivation prompt with behavioral context injection produces structurally valid output (JSON parseable, contains required fields). Governance: test only.

## 6. Feedback State Update (A6) — Close the Loop

- [x] **6.1** Modify `feedback_service.py` `submit_feedback()`: after existing outcome write, call `BehaviorAggregator.compute(user_id)` and `BehaviorStateRepository.upsert()`. Governance: modifies existing service, additive logic after existing flush.
- [x] **6.2** Ensure feedback state update is non-blocking: if `BehaviorAggregator.compute()` fails, log warning but don't fail the feedback submission. Governance: defensive coding, graceful degradation.
- [x] **6.3** Update trajectory array on state update: append current state to `trajectory` JSON, trim to last 10 entries. Governance: array management within existing entity.

## 7. API Integration

- [x] **7.1** Modify `api/v1/sessions.py` `analyze()`: ensure `user_id` is available in the pipeline execution path (currently uses `get_default_user_id()`). Pass `user_id` to `PipelineAdapter.execute()`. Governance: modifies endpoint, additive parameter propagation.
- [x] **7.2** Modify `pipeline_adapter.py` `execute()`: accept and propagate `user_id` for behavioral state loading. Governance: extends existing method signature (additive parameter).

## 8. Enum and Migration Fixes

- [x] **8.1** Create Alembic migration to add `COMPLETED` value to `feedback_status` PostgreSQL ENUM. Current migration only defines `pending`, `submitted`, `expired`. Governance: migration fix, additive enum value.
- [x] **8.2** Verify `EmotionSessionRepository.update_status()` handles all `SessionStatus` values including P2 states. Add missing elif branches for `ACTIVE`, `FEEDBACK_PENDING`, `CLOSED`. Governance: extends existing conditional, no existing branches modified.

## 9. Integration Testing

- [x] **9.1** Test scoring fix: create mock feedback data, verify `get_success_rate()` returns non-None with real emotion/scenario params, verify `history_boost` is non-zero when data exists. Governance: test only.
- [x] **9.2** Test behavioral state creation: submit feedback → verify `user_behavior_state` row created with correct state derivation. Governance: test only.
- [x] **9.3** Test full causal loop: analyze → feedback (negative) → next analyze → verify recommendation changes (archetype A frequency reduced). Governance: test only.
- [x] **9.4** Test behavioral continuity: submit 3 feedbacks → verify motivation prompt contains behavioral context reference. Governance: test only.
- [x] **9.5** Test cold start: new user with no history → verify pipeline behaves identically to current behavior (no behavioral injection, scoring defaults to 0.0). Governance: test only.
- [ ] **9.6** Test backward compatibility: existing `/analyze` response schema unchanged, new fields are internal only. Governance: test only.

## 10. State Derivation Validation

- [ ] **10.1** Manual verification: run 5 sessions with deliberate feedback patterns, verify behavioral state transitions correctly. Governance: manual validation.
- [ ] **10.2** Verify causality C1: give negative feedback on archetype X → next session archetype X is not recommended (or frequency reduced). Governance: manual validation.
- [ ] **10.3** Verify continuity C2: after 3+ sessions, motivation message references behavioral pattern. Governance: manual validation.
