## 1. Data Model

- [x] 1.1 Create `app/schemas/action_intent.py`: define `ActionIntentType` enum (GO_OUT / STAY / UNKNOWN) and `ActionIntent` dataclass (detected, intent_type, matched_pattern). Pure data, no dependencies. Governance: no runtime impact.

## 2. Intent Detector

- [x] 2.1 Create `app/services/behavior/intent_detector.py`: implement `detect_action_intent(user_input: str) -> ActionIntent`. STAY patterns first, then GO_OUT patterns, fallback UNKNOWN. Compile regex patterns at module level. Governance: deterministic rule engine, no AI risk.
- [x] 2.2 Write unit tests in `backend/tests/unit/test_intent_detector.py`: cover all spec test cases including edge cases (empty string, mixed signals like "不想出去走走", Chinese punctuation). Governance: test-only, no runtime impact.

## 3. Pipeline Integration

- [x] 3.1 Add `action_intent: ActionIntent | None` field to `PipelineContext` in `app/spec/runtime/context.py`. Default None. Governance: context field addition, no behavior change.
- [x] 3.2 Insert Step 1.2 in `app/spec/runtime/ai_pipeline.py` after Emotion Analysis, before Cognitive Resolution. Call `detect_action_intent(user_input)`, store result in `context.action_intent`. Compute `recommendation_required = (intent_type == GO_OUT)`. Log `pipeline.action_intent.detected` event. Governance: new pipeline step, deterministic, no LLM.
- [x] 3.3 Pass `recommendation_required` to `calibrate()` call in Step 2.2. Governance: parameter addition to existing call.

## 4. Intervention Dial Floor Constraint

- [x] 4.1 Add `recommendation_required: bool = False` parameter to `calibrate()` in `app/services/behavior/intervention_dial.py`. When True: enforce `info_density = max(info_density, 1)` and remove "scenario", "expression", "place_lookup" from `skip_pipeline_steps`. Governance: floor constraint only, does not override policy selection.
- [x] 4.2 Add `recommendation_required: bool = False` parameter to `AdaptiveInterventionDial.calibrate()` and pass through to base `calibrate()`. Governance: same floor constraint applies to adaptive path.
- [x] 4.3 Write unit tests for floor constraint in `backend/tests/unit/test_intervention_dial.py`: verify empathy_only policy with recommendation_required=True produces info_density=1 and skip_steps without scenario/expression. Governance: test-only.

## 5. Persistence & Audit

- [x] 5.1 Add `action_intent_type` (String, nullable), `action_intent_matched_pattern` (String, nullable), `recommendation_required` (Boolean, nullable) columns to `BehaviorPolicyLog` model in `app/models/behavior/behavior_policy_log.py`. Governance: schema extension, no behavior change.
- [x] 5.2 Create Alembic migration for new BehaviorPolicyLog columns. Governance: additive migration, no data loss risk.
- [x] 5.3 Update `_persist_results()` in `app/services/pipeline_adapter.py` to write action_intent fields from PipelineContext to BehaviorPolicyLog. Governance: audit trail extension.

## 6. End-to-End Verification

- [x] 6.1 Verify Case 1: input "想出去透透气" → intent=GO_OUT, recommendation_required=True, recommendation appears in response. Run via test or manual curl. Governance: validates full integration.
- [x] 6.2 Verify Case 2: input "想出去走走，但心情不太好" → intent=GO_OUT, empathy present AND recommendation present (not pure empathy). Governance: validates coexistence of empathy + recommendation.
- [x] 6.3 Verify Case 3: input "不想出门" → intent=STAY, recommendation_required=False, behavior unchanged from baseline. Governance: validates negative intent detection.
- [x] 6.4 Verify Case 4: input "今天有点烦" → intent=UNKNOWN, recommendation_required=False, behavior unchanged from baseline. Governance: validates no regression for non-intent inputs.
