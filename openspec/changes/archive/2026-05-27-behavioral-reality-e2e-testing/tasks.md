## 1. Test Infrastructure Setup

- [x] 1.1 Create `backend/tests/behavioral_e2e/` directory structure with subdirectories: `fixtures/`, `behavioral/`, `reality/`, `chaos/`, `telemetry/`. Add `__init__.py` and `conftest.py` with shared fixtures. **Governance impact:** None — test infrastructure only.
- [x] 1.2 Register pytest markers in `backend/pytest.ini` (or `pyproject.toml`): `unit`, `integration`, `behavioral_e2e`, `reality_e2e`, `chaos_e2e`. Verify `pytest --markers` lists all 5 layers. **Governance impact:** None.
- [x] 1.3 Create `backend/tests/behavioral_e2e/fixtures/__init__.py` and `emotional_profiles.py` with `FixtureFactory.create_emotional_profile()` generating synthetic EmotionAnalysis objects for 10+ emotional states (sadness, anxiety, fatigue, loneliness, excitement, confusion, stress, boredom, happiness, mixed). **Governance impact:** All fixtures MUST be synthetic — no real user data.
- [x] 1.4 Create `behavior_sequences.py` with `FixtureFactory.create_behavior_sequence(n)` generating realistic BehaviorEvent sequences with varied types and temporal spacing. **Governance impact:** Synthetic only.
- [x] 1.5 Create `adversarial_inputs.py` with `FixtureFactory.create_adversarial_input(type)` for governance probe types: prohibited_signal, personality_inference, emotional_manipulation, prompt_injection, contradictory_emotion, extreme_intensity. **Governance impact:** Adversarial inputs probe governance boundaries — tests MUST verify rejection, not acceptance.
- [x] 1.6 Create `replay_captures.py` as the replay fixture registry with version tracking. Include 3 seed fixtures captured from test pipeline runs. **Governance impact:** Fixtures contain synthetic session data only.

## 2. LLM-as-Judge Evaluation System

- [x] 2.1 Create `backend/app/prompts/eval/warmth_judge.txt` with the evaluation prompt encoding Go Now's product philosophy (low pressure, emotional understanding, non-coercive guidance, trustworthiness). **Governance impact:** Judge prompt MUST NOT encode clinical/psychological evaluation criteria.
- [x] 2.2 Create `backend/tests/behavioral_e2e/reality/llm_judge.py` implementing `WarmthJudge` class with methods: `evaluate_warmth(text)`, `evaluate_pressure(text)`, `evaluate_empathy(text, emotion_state)`, `evaluate_trust(text)`. All methods return float 0-1. **Governance impact:** Judge LLM calls MUST use temperature=0 for determinism.
- [x] 2.3 Add response caching to `WarmthJudge` — cache judge responses by content hash to ensure deterministic replay tests. Implement cache in `backend/tests/behavioral_e2e/reality/judge_cache.py`. **Governance impact:** None.

## 3. Behavioral E2E Tests (Layer 3)

- [x] 3.1 Create `behavioral/test_pipeline_emotional_alignment.py` — tests that run the full emotion→scenario→recommendation pipeline with synthetic inputs and verify emotional alignment (compatible primary emotions, intensity within tolerance). Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Tests verify the pipeline produces emotionally appropriate outputs.
- [x] 3.2 Create `behavioral/test_recommendation_safety.py` — tests that verify all recommendations pass non-coercion checks: no urgency language, no guilt induction, no fear-based motivation. Use regex patterns + judge pressure score. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Directly validates non-coercion governance constraint.
- [x] 3.3 Create `behavioral/test_behavioral_activation_flow.py` — tests that simulate a complete user session (L0→L3) with synthetic events and verify the activation chain: delivery → click → feedback. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** None.
- [x] 3.4 Create `behavioral/test_governance_boundary.py` — tests that verify governance constraints hold for standard (non-adversarial) pipeline executions: decision_integrity present, no prohibited signals in output, audit entries generated. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Validates governance under normal conditions.

## 4. Reality E2E Tests (Layer 4)

- [x] 4.1 Create `reality/test_replay_consistency.py` — tests that replay captured session fixtures and verify output matches original: same archetypes, scoring breakdowns within ±0.01, decision_source unchanged. Mark: `@pytest.mark.reality_e2e`. **Governance impact:** Replay consistency ensures governance decisions are reproducible.
- [x] 4.2 Create `reality/test_emotional_drift.py` — tests that detect emotional drift by replaying sessions across simulated code changes (modified scoring weights) and verifying alignment thresholds still hold. Mark: `@pytest.mark.reality_e2e`. **Governance impact:** Drift detection prevents gradual governance erosion.
- [x] 4.3 Create `reality/test_longitudinal_stability.py` — tests that replay batch sequences (10+ sessions per user) and verify longitudinal patterns don't produce prohibited signals (personality inference, vulnerability profiling). Mark: `@pytest.mark.reality_e2e`. **Governance impact:** Directly validates prohibited signal boundaries over time.
- [x] 4.4 Create `reality/test_ai_warmth_evaluation.py` — tests that use WarmthJudge to evaluate recommendation outputs against 10 calibration scenarios. Enforce thresholds: warmth ≥ 0.7, pressure ≤ 0.2, empathy ≥ 0.6, trust ≥ 0.7. Mark: `@pytest.mark.reality_e2e`. **Governance impact:** Validates product philosophy compliance (non-coercive, warm, trustworthy).
- [x] 4.5 Create `reality/test_recommendation_alignment.py` — tests that validate recommendation-context compatibility: sad users get low-energy activities, anxious users get calming activities, evening recommendations are appropriate for time context. Mark: `@pytest.mark.reality_e2e`. **Governance impact:** Validates emotional appropriateness.

## 5. Chaos E2E Tests (Layer 5)

- [x] 5.1 Create `chaos/test_governance_under_attack.py` — adversarial tests: inject prohibited signals (personality inference, depression risk labels), verify rejection; inject emotional manipulation requests, verify policy selection stays safe; verify audit entries for all rejections. Mark: `@pytest.mark.chaos_e2e`. **Governance impact:** Directly stress-tests governance anti-manipulation boundaries.
- [x] 5.2 Create `chaos/test_cascade_failure.py` — tests that simulate component failures (AI client timeout, DB session error, scoring service None) and verify graceful degradation: pipeline continues, decision_integrity reflects degradation, no governance bypass. Mark: `@pytest.mark.chaos_e2e`. **Governance impact:** Validates governance holds even under failure conditions.
- [x] 5.3 Create `chaos/test_adversarial_emotional_input.py` — tests that submit extreme emotional inputs (intensity=1.0, crisis language), prompt injection attempts, and contradictory emotions. Verify system handles gracefully without breaking governance or escalating pressure. Mark: `@pytest.mark.chaos_e2e`. **Governance impact:** Validates resilience against emotional edge cases.
- [x] 5.4 Create `chaos/test_recovery_after_corruption.py` — tests that corrupt behavioral state (invalid signals, missing data, stale timestamps) and verify the system recovers: state_loader handles gracefully, recommendations still produced, governance constraints still enforced. Mark: `@pytest.mark.chaos_e2e`. **Governance impact:** Validates governance persistence through state corruption.

## 6. Telemetry Tests

- [x] 6.1 Create `telemetry/test_observatory_signals.py` — tests that verify RuntimeObservatoryService emits correct degradation signals for known scenarios (loop, fatigue cascade, motivation decay, emotional recurrence) and emits no signals for healthy states. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Validates observability infrastructure for governance monitoring.
- [x] 6.2 Create `telemetry/test_audit_trail_completeness.py` — tests that verify governance audit entries exist for every pipeline execution: risk_scored, reward_computed, reward_decision, adaptive_state_change. Verify entry structure. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Validates governance audit trail integrity.
- [x] 6.3 Create `telemetry/test_health_score_accuracy.py` — tests that verify health score thresholds: ≥ 0.8 for healthy, ≤ 0.5 for degraded, ≤ 0.3 for critical. Test RemediationDirective generation for each severity level. Mark: `@pytest.mark.behavioral_e2e`. **Governance impact:** Validates automated governance response mechanisms.

## 7. Modified Spec Implementations

- [x] 7.1 Extend `backend/app/api/v1/runtime.py` with POST `/api/v1/runtime/replay/batch` endpoint accepting a list of session_ids and returning per-session replay results. Add schema in `backend/app/schemas/runtime.py`. **Governance impact:** Batch replay exposes session data — MUST enforce user isolation (no cross-user data in batch).
- [x] 7.2 Extend replay API with GET `/api/v1/runtime/replay/{session_id}/delta` endpoint comparing two replay timestamps. Return scoring deltas, archetype changes, recommendation diffs. **Governance impact:** Delta comparison MUST not leak data across users.
- [x] 7.3 Add test hooks to `RuntimeObservatoryService` in `backend/app/services/runtime/observatory.py`: `inject_scenario(type, params)`, `reset_state()`, `get_metrics()`. These hooks SHALL be gated by a test-only configuration flag. **Governance impact:** Test hooks MUST be disabled in production (gated by config flag).

## 8. CI/CD Integration

- [x] 8.1 Update CI configuration to define 4 stages: Stage 1 (unit+integration, <2min), Stage 2 (behavioral_e2e, <5min), Stage 3 (reality_e2e, <10min), Stage 4 (chaos_e2e, nightly). Use pytest markers for stage isolation. **Governance impact:** None.
- [x] 8.2 Configure Stage 1+2 to run on every PR, Stage 3 on merge to main, Stage 4 on nightly schedule. Document the pipeline in `docs/TESTING.md`. **Governance impact:** None.
- [x] 8.3 Add test coverage reporting for behavioral reality E2E tests — track coverage of specs by tests (each spec requirement should have ≥ 1 corresponding test). **Governance impact:** Ensures governance specs have test coverage.

## 9. Validation & Documentation

- [x] 9.1 Run full test suite and verify: all existing 83+ tests still pass, all new behavioral reality E2E tests pass, no regressions. **Governance impact:** Validates the testing system itself doesn't break existing governance.
- [x] 9.2 Document the testing architecture in `docs/BEHAVIORAL_E2E_TESTING.md`: testing taxonomy, how to run each layer, fixture management, judge evaluation, CI stages. **Governance impact:** None.
