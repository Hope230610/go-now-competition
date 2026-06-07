## 1. Interpretation Adapter (FIX 1)

- [x] 1.1 Add `interpret_events()` function to `backend/app/services/behavioral_interpretation/interpreter.py`. Function signature: `def interpret_events(events: list[dict], emotion_valence: float = 0.0) -> list[BehavioralInterpretation]`. Body: instantiate `BehavioralInterpreter()`, call `.interpret(events, emotion_valence)`, return result. Governance impact: none — function stays within existing interpretation scope (behavioral pattern description, not clinical diagnosis).
- [x] 1.2 Verify `stages/interpretation.py` import resolves. Run: `python -c "from app.services.behavioral_interpretation.interpreter import interpret_events; print('OK')"`. Confirm no ImportError. Governance impact: none.

## 2. Pipeline None Safety (FIX 2 + FIX 3)

- [x] 2.1 In `backend/app/spec/runtime/ai_pipeline.py`, around line 618-619 (behavior probability estimation), add None guards before arithmetic: `emotion_intensity = (getattr(emotion_out, 'intensity', None) or 5) / 10.0` and `emotion_valence = getattr(emotion_out, 'valence', None) or 0.0`. Pass these normalized values to `estimate_probability()`. Governance impact: none — neutral defaults preserve existing behavior when data is absent.
- [x] 2.2 In `backend/app/spec/runtime/ai_pipeline.py`, around line 699-704 (intervention dial call), add None guards before calling `calibrate()`: normalize `emotion_intensity` and `emotion_valence` using same pattern as 2.1. Governance impact: none — same neutral default logic.
- [x] 2.3 Run existing test suite: `python -m pytest tests/ -x --tb=short -q`. Confirm no regressions and the two WARNING lines (`pipeline.intervention_dial.error`, `pipeline.behavior_probability.error`) no longer appear in pipeline output. Governance impact: none.

## 3. Intervention Dial Defense-in-Depth (FIX 4)

- [x] 3.1 In `backend/app/services/behavior/intervention_dial.py`, at the top of `calibrate()` function (line ~23), add safe defaults: `strength = policy.strength or 0.5`, `emotion_intensity = emotion_intensity or 0.5`, `emotion_valence = emotion_valence or 0.0`. These catch any upstream None that slips past the pipeline guards. Governance impact: none — defense layer only.
- [x] 3.2 Add unit test in `backend/tests/test_intervention_dial_none_safety.py`: test that `calibrate()` returns valid `InterventionProfile` when called with `policy.strength=None`, `emotion_intensity=None`, `emotion_valence=None`. Governance impact: none.

## 4. Runtime Activation Replay Test

- [x] 4.1 Create `backend/tests/test_runtime_activation_replay.py`. Implement `test_cold_start_produces_neutral_defaults()`: seed empty behavior state, call `estimate_probability()` with zero signals, assert `p_go_out == 0.5` and `signal_quality == "cold_start"`. Governance impact: none.
- [x] 4.2 Add `test_post_feedback_enables_real_estimation()`: create a `BehaviorProbability` with realistic momentum (0.3), success_signal (0.6), fatigue (0.2), call `estimate_probability()`, assert `p_go_out > 0.5` (positive trajectory). Governance impact: none.
- [x] 4.3 Add `test_intervention_dial_valid_profile()`: call `calibrate()` with a valid `PolicyDecision(policy="gentle_push", strength=0.4)` and emotion outputs, assert returned `InterventionProfile` has non-None `strength`, `empathy_weight`, `action_weight`. Governance impact: none.
- [x] 4.4 Add `test_seven_day_adaptation_drift()`: simulate 7 days by sequentially calling `BehaviorAggregator.aggregate()` with progressively positive trajectory entries, then calling `estimate_probability()` each day. Assert that Day 7 `p_go_out` differs from Day 1 by at least 0.1. Assert policy changes at least once across the 7 days. Governance impact: none — validates existing governance holds during adaptation.
- [x] 4.5 Run full test suite: `python -m pytest tests/ -x --tb=short -q`. Confirm all tests pass including new activation replay tests. Governance impact: none.

## 5. Verification

- [x] 5.1 Run `python -m pytest tests/e2e/ -x --tb=short -q` to confirm e2e pipeline test passes (or at least the interpretation/intervention warnings are resolved). Governance impact: none.
- [x] 5.2 Grep pipeline output for degraded steps: confirm `behavior_probability` and `intervention_dial` are no longer in `degraded_steps` list when UserBehaviorState exists. Governance impact: none.
