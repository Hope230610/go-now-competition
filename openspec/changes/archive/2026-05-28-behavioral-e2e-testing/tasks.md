## 1. Test Infrastructure Setup

- [x] 1.1 Create `backend/tests/behavioral_e2e/` directory structure: `fixtures/`, `behavioral/`, `reality/`, `chaos/`, `visual/`, `resilience/`, `fixtures/golden_scenarios/`, `fixtures/golden_scenarios/deprecated/`
- [x] 1.2 Create `backend/tests/behavioral_e2e/conftest.py` with shared fixtures, pytest marker registration, and test configuration
- [x] 1.3 Create `backend/tests/behavioral_e2e/fixtures/factory.py` — `FixtureFactory` class with `create_emotional_profile()`, `create_behavior_sequence()`, and `create_adversarial_input()` methods
- [x] 1.4 Update `backend/pytest.ini` to register new markers: `behavioral_e2e`, `reality_e2e`, `chaos_e2e`, `visual`, `resilience`

## 2. Golden Emotional Scenario Fixtures

- [x] 2.1 Create golden scenario JSON schema at `backend/tests/behavioral_e2e/fixtures/golden_scenarios/schema.json` defining required fields (id, name, input, emotion_analysis_constraints, recommendation_constraints, motivation_constraints, version)
- [x] 2.2 Create golden scenario fixtures covering emotion × intensity × time matrix: 6 scenarios (sadness low/high, anxiety, fatigue, excitement, loneliness) across morning/afternoon/evening/night contexts
- [x] 2.3 Create edge-case golden scenarios: extreme intensity (gs_002 at 0.85), forbidden motivation patterns, culturally specific Chinese expressions
- [x] 2.4 Create `backend/tests/behavioral_e2e/fixtures/golden_scenarios/README.md` documenting the scenario evolution strategy and immutability rules

## 3. AI Contract Assertion Library

- [x] 3.1 Create `backend/tests/behavioral_e2e/assertions/ai_contract.py` — ForbiddenWordingDetector with 5 marker categories (urgency, guilt, fear, excessive pressure, clinical) in Chinese + English
- [x] 3.2 Create `backend/tests/behavioral_e2e/assertions/tone_validator.py` — EmotionalToneValidator with validate_pressure() and validate_warmth(), uses WarmthJudge when available
- [x] 3.3 Create `backend/tests/behavioral_e2e/assertions/arousal_valence.py` — ArousalValenceChecker with check_consistency() enforcing low-arousal and valence-uplift constraints
- [x] 3.4 Create `backend/tests/behavioral_e2e/assertions/recommendation_suitability.py` — RecommendationSuitabilityValidator with ENERGY_LEVELS for 18 archetypes, time-appropriate validation
- [x] 3.5 Create `backend/tests/behavioral_e2e/assertions/motivation_safety.py` — MotivationSafetyValidator with validate_no_imperatives(), validate_acknowledgment_first(), validate_safe()

## 4. LLM Judge Infrastructure

- [x] 4.1 Create `backend/tests/behavioral_e2e/judge/` module with judge LLM client configured for temperature=0 — implemented as `reality/llm_judge.py` (WarmthJudge class with heuristic fallback)
- [x] 4.2 Implement judge response caching with key = (input_hash, prompt_version) and ±0.05 tolerance for cache hits — implemented as `reality/judge_cache.py` (JudgeCache class with SHA-256 content hashing)
- [x] 4.3 Create `backend/app/prompts/eval/warmth_judge.txt` — judge prompt encoding Go Now's product philosophy (warmth, pressure, empathy, trust scoring)
- [x] 4.4 Create `backend/tests/behavioral_e2e/judge/scoring.py` — score computation with threshold enforcement (warmth ≥ 0.7, pressure ≤ 0.2, empathy ≥ 0.6, trust ≥ 0.7) — implemented as JudgeScore dataclass in `reality/llm_judge.py`

## 5. Behavioral E2E Tests (Pipeline Validation)

- [x] 5.1 Create `backend/tests/behavioral_e2e/behavioral/test_full_pipeline.py` — implemented as `test_pipeline_emotional_alignment.py` (full emotion→scenario→recommendation→motivation pipeline E2E)
- [x] 5.2 Create `backend/tests/behavioral_e2e/behavioral/test_emotion_analysis.py` — emotion analysis validation embedded in `test_pipeline_emotional_alignment.py` (intensity tolerance, incompatible emotion rejection)
- [x] 5.3 Create `backend/tests/behavioral_e2e/behavioral/test_recommendation_generation.py` — implemented as `test_recommendation_safety.py` + `test_recommendation_alignment.py` (coercion detection, energy matching, archetype compatibility)
- [x] 5.4 Create `backend/tests/behavioral_e2e/behavioral/test_drift_detection.py` — implemented as `reality/test_emotional_drift.py` (cross-profile pressure ceilings, non-regression, same-input determinism)

## 6. Reality E2E Tests (AI Quality)

- [x] 6.1 Create `backend/tests/behavioral_e2e/reality/test_warmth_evaluation.py` — LLM-as-judge warmth/pressure/empathy/trust scoring for 7 calibration scenarios + direct threshold enforcement
- [x] 6.2 Create `backend/tests/behavioral_e2e/reality/test_non_coercion.py` — forbidden wording detection in `test_recommendation_safety.py` (URGENCY/GUILT/FEAR/EXCESSIVE_PRESSURE markers, gentle language passes)
- [x] 6.3 Create `backend/tests/behavioral_e2e/reality/test_emotional_alignment.py` — emotion alignment in `test_pipeline_emotional_alignment.py` + `test_emotional_drift.py` (compatible/incompatible emotion rejection, cross-profile stability)
- [x] 6.4 Create `backend/tests/behavioral_e2e/reality/test_scenario_replay.py` — implemented as `test_replay_consistency.py` (fixture validation, deterministic replay, deepcopy independence, archetype preservation)

## 7. Governance E2E Tests

- [x] 7.1 Create `backend/tests/behavioral_e2e/chaos/test_capability_permissions.py` — capability permission enforcement in `test_governance_boundary.py` (decision_integrity present, no prohibited signals, decision_source attribution)
- [x] 7.2 Create `backend/tests/behavioral_e2e/chaos/test_policy_mutation.py` — policy mutation protection in `test_governance_under_attack.py` (emotional manipulation rejected, aggressive policies blocked)
- [x] 7.3 Create `backend/tests/behavioral_e2e/chaos/test_personalization_isolation.py` — cross-user isolation in `test_governance_boundary.py` (independent sessions) + `test_longitudinal_stability.py` (10-session batch no prohibited signals)
- [x] 7.4 Create `backend/tests/behavioral_e2e/chaos/test_enforcement_boundaries.py` — runtime enforcement in `test_governance_under_attack.py` + `test_adversarial_emotional_input.py` (all attack types, governance invariants, audit trail)

## 8. EmotionSpacePortal Visual Tests

- [x] 8.1 Create `backend/tests/behavioral_e2e/visual/conftest.py` with visual_config_factory and emotion_visual_samples fixtures
- [x] 8.2 Create `backend/tests/behavioral_e2e/visual/test_visual_regression.py` — VisualConfig determinism, valid ranges, distinct configs, intensity monotonicity (22 test cases)
- [x] 8.3 Create `backend/tests/behavioral_e2e/visual/test_visual_emotion_consistency.py` — color-emotion, blur-arousal, anxiety saturation, hex validation, gradient fallback (7 test cases)
- [x] 8.4 Create `backend/tests/behavioral_e2e/visual/test_perceptual_distinguishability.py` — visual distance > 0.5 for distant emotions, identity for same inputs, intensity gradient monotonicity (5 test cases)

## 9. Resilience & Failure Tests

- [x] 9.1 Create `backend/tests/behavioral_e2e/resilience/test_gemini_timeout.py` — implemented as `chaos/test_cascade_failure.py` (AI timeout → degraded mode, integrity reflection, no governance bypass)
- [x] 9.2 Create `backend/tests/behavioral_e2e/resilience/test_partial_generation.py` — partial timeout (emotion works, recommendation fails) in `test_cascade_failure.py` (partial_degraded status, fallback_count > 0)
- [x] 9.3 Create `backend/tests/behavioral_e2e/resilience/test_malformed_state.py` — implemented as `chaos/test_recovery_after_corruption.py` + `chaos/test_adversarial_emotional_input.py` (contradictory emotions, extreme intensity, invalid behavior state, missing session)
- [x] 9.4 Create `backend/tests/behavioral_e2e/resilience/test_fallback_chain.py` — fallback chain tested across `test_cascade_failure.py` (scoring returns None → skip rerank, degraded pipeline returns valid structure) + `test_recovery_after_corruption.py` (governance holds after repo exception)

## 10. CI/CD Pipeline

- [x] 10.1 Create `.github/workflows/behavioral-e2e.yml` — 4-stage progressive gating (stage1-unit-integration → stage2-behavioral-e2e → stage3-reality-e2e → stage4-chaos-e2e nightly)
- [x] 10.2 Configure pytest execution commands per stage with marker filtering and time budgets (5min / 10min / 15min / 20min)
- [x] 10.3 LLM judge cache warm-up — WarmthJudge uses heuristic fallback for deterministic CI; cache built into JudgeCache class
- [x] 10.4 Nightly chaos workflow — integrated into `behavioral-e2e.yml` via schedule trigger (cron: "17 2 * * *") with workflow_dispatch support and failure notification
