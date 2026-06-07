## 1. Database Models & Migration

- [x] 1.1 Create `ExperimentConfig` SQLAlchemy model in `app/models/experiment/experiment_config.py` — fields: experiment_id, name, hypothesis, start_date, end_date, variants (JSONB), min_sample_size, is_active. Inherits Base, IDMixin, ImmutableMixin. Governance: schema-only, no runtime impact.
- [x] 1.2 Create `UserAssignment` SQLAlchemy model in `app/models/experiment/user_assignment.py` — fields: user_id (FK), experiment_config_id (FK), variant, hash_bucket, assigned_at. Unique constraint on (user_id, experiment_config_id). Governance: new table, no impact on existing tables.
- [x] 1.3 Add `experiment_context` JSONB column to `EmotionSession` model — nullable, server_default null. Comment: "Experiment context: {experiment_id, variant, memory_injected, memory_surface}". Governance: additive column, no migration risk.
- [x] 1.4 Register new models in `app/models/__init__.py` — add ExperimentConfig and UserAssignment to imports and `__all__`. Governance: model registry update.
- [x] 1.5 Generate Alembic migration — `alembic revision --autogenerate -m "add experiment tables"` then review and adjust the generated migration. Verify it creates `experiment_configs`, `user_assignments` tables and adds `experiment_context` column to `emotion_sessions`. Governance: migration review required.
- [x] 1.6 Create seed script or fixture for the initial experiment config — `exp_tone_shift_001` with Control and ToneShift variants, 4-week window. Governance: data seeding, reversible.

## 2. Repositories

- [x] 2.1 Create `ExperimentConfigRepository` in `app/repositories/experiment_config.py` — methods: `get_active_experiment()`, `get_by_experiment_id()`, `create_experiment()`, `deactivate_experiment()`. Governance: read/write for new tables only.
- [x] 2.2 Create `UserAssignmentRepository` in `app/repositories/user_assignment.py` — methods: `get_assignment()`, `create_assignment()`, `count_by_variant()`. Governance: read/write for new table only.

## 3. Experiment Service

- [x] 3.1 Create `ExperimentService` in `app/services/experiment/experiment_service.py` — core logic: `compute_hash_bucket(user_id)` using SHA-256, `assign_variant_from_bucket(bucket, variants)`, `resolve_for_session(user_id)` returning experiment context dict or None. Governance: new service, no modification to existing services.
- [x] 3.2 Create `__init__.py` for `app/services/experiment/` — export ExperimentService. Governance: module init.

## 4. Pipeline Integration

- [x] 4.1 Modify `pipeline_adapter.py` — after behavioral state loading, call `ExperimentService.resolve_for_session(user_id)` and store result as `experiment_context`. Wrap in try/except so experiment failures don't break the pipeline. Governance: additive logic, existing behavior preserved when no experiment is active.
- [x] 4.2 Modify `pipeline_adapter.py` — after memory snippet is built, check `experiment_context.get("memory_injected")`. If False, clear memory_snippet to "" and log `experiment.memory_suppressed`. Governance: conditional gate, existing behavior unchanged for non-experiment users.
- [x] 4.3 Modify `pipeline_adapter.py` — store `experiment_context` on `emotion_session` before pipeline execution (before `_persist_results`). Governance: audit trail, no behavioral change.

## 5. Event System Extension

- [x] 5.1 Extend `ALLOWED_EVENT_TYPES` in `app/services/event_service.py` — add `result_page_viewed`, `scroll_back_detected`, `text_selection_detected`. Governance: additive event types, no impact on existing events.
- [x] 5.2 Update `app/api/v1/events.py` validation — ensure new event types pass through the existing validation gate. Governance: API surface expansion, backward-compatible.

## 6. Frontend Behavioral Tracking

- [x] 6.1 Create `useResultPageTracking` hook in `go_now_frontend/src/hooks/useResultPageTracking.ts` — tracks page view timestamp, first interaction time, scroll-back detection (IntersectionObserver or scroll position), text selection (document.getSelection). Emits events via existing `emitEvent()`. Governance: new hook, no modification to existing hooks.
- [x] 6.2 Integrate `useResultPageTracking` into `Result.tsx` — call the hook with `sessionId`, pass ref to motivation card container for scroll-back detection. Governance: UI instrumentation, no visual change.
- [x] 6.3 Add `result_page_viewed`, `scroll_back_detected`, `text_selection_detected` to frontend event service types. Governance: type extension.

## 7. Analysis Infrastructure

- [x] 7.1 Create experiment analysis query in `app/services/experiment/analysis.py` — SQL queries to compute action_rate, engagement_score, continuity_response per variant. Filter by min_sessions_per_user (5). Governance: read-only analytics, no data modification.
- [x] 7.2 Add `GET /api/v1/experiment/status` endpoint — returns active experiment config, variant assignment counts, and whether min_sample_size is met. Governance: admin endpoint, read-only.

## 8. Tests

- [x] 8.1 Unit tests for `compute_hash_bucket()` — deterministic: same input produces same output. Uniform: distribution across 1000 synthetic users is roughly even. Governance: test-only.
- [x] 8.2 Unit tests for `assign_variant_from_bucket()` — correct variant mapping for 2-variant and 3-variant configs. Edge cases: bucket 0, bucket 99, single variant. Governance: test-only.
- [x] 8.3 Unit tests for `ExperimentService.resolve_for_session()` — returns None when no active experiment. Returns correct variant context. Creates assignment on first call, returns existing on second. Governance: test-only.
- [x] 8.4 Unit tests for pipeline adapter experiment gating — memory snippet cleared for Control variant. Memory snippet preserved for ToneShift variant. No experiment = default behavior. Governance: test-only.
- [x] 8.5 Integration test for end-to-end experiment flow — seed experiment config → trigger pipeline → verify session has experiment_context → verify memory injection matches variant. Governance: integration test.
