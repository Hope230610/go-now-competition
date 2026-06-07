## 1. P3-A: Explainability Wire-up

- [x] 1.1 Create `ExplainabilityAssembler` service — reads `CognitiveResolution`, `SpaceMatchingOutput`, `ConstraintGate` results, `EmotionAnalysisOutput` from pipeline context and constructs explainability fields (psychological_need, behavior_goal, why_this_scene, why_low_pressure, expected_emotional_shift). **Governance: no new data paths, no governance impact.**
- [x] 1.2 Add `ExplainabilityResponse` Pydantic schema and `explainability` field to `RecommendationItemResponse` in `schemas/session.py`. **Governance: response schema change only, no learning impact.**
- [x] 1.3 Wire `ExplainabilityAssembler` into `PipelineAdapter._persist_results()` — create `ExplainabilityRecord` in same transaction as `RecommendationItem`. Ensure `explainability_records` table write path is connected. **Governance: uses existing immutable model, no new risk.**
- [x] 1.4 Add `explainability` field to `AnalyzeResponse` — populate from assembled data. Handle fallback case where cognitive resolution is missing (return null explainability). **Governance: additive API change only.**
- [x] 1.5 Build frontend `EmotionalReasoningCard` component — displays the 5 explainability fields in human-readable Chinese. Add to `Result.tsx` below the recommendation reason. **Governance: UI-only change, no backend impact.**
- [x] 1.6 Write tests for `ExplainabilityAssembler` — verify correct field mapping from all pipeline outputs, fallback behavior, and immutability. Target: explainability field coverage ≥ 90% for non-fallback recommendations. **Governance: test-only, no production impact.**

## 2. P3-B: Minimal Outcome Loop

- [x] 2.1 Create `PendingEvaluation` SQLAlchemy model and Alembic migration — fields: recommendation_item_id (FK), user_id (FK), created_at, valence_at_recommendation, evaluation_window, status (pending/completed/skipped). Add indexes on user_id + status and created_at. **Governance: new table, no learning impact yet.**
- [x] 2.2 Create `OutcomeTriggerService` — invoked by `PipelineAdapter._persist_results()` after `RecommendationItem` persistence. Creates `PendingEvaluation` in same transaction with valence from `EmotionAnalysisOutput`. Skip for fallback/degraded recommendations. **Governance: trigger only, no reward computation.**
- [x] 2.3 Create `RewardSignal` SQLAlchemy model and Alembic migration — fields: recommendation_item_id (FK), user_id (FK), reward_score (Float, -1.0 to 1.0), component_signals (JSONB), computed_at, confidence. Add index on user_id. **Governance: new table, reward model is advisory.**
- [x] 2.4 Implement reward score computation — weighted sum of passive behavior signals (route_clicked +0.3, revisit_within_6h +0.4, favorite_added +0.2, emotional_improvement +0.3, dismissed -0.3, rapid_close -0.2, emotional_worsening -0.4), clamped to [-1.0, +1.0]. **Governance: score is bounded and auditable.**
- [x] 2.5 Register `DELAYED_OUTCOME_EVALUATION` stage in `BehaviorRuntimeOrchestrator` — scans `PendingEvaluation` where window elapsed and status=pending, executes `OutcomeEvaluator` and `BehavioralCompletionDetector`, creates `OutcomeEvaluationRecord` and `RewardSignal`, updates pending status. Batch limit: 50 per cycle. **Governance: reuses existing orchestrator patterns.**
- [x] 2.6 Implement passive behavior event chain — record `UserBehaviorEvent` entries for recommendation_opened, route_clicked, app_reopened, recommendation_dismissed with recommendation_item_id reference. **Governance: extends existing event backbone, no new data collection.**
- [x] 2.7 Write tests for outcome loop — trigger creation, delayed evaluation (mock time), reward computation (all signal combinations), batch limits, per-user isolation, skip on missing session. **Governance: test-only.**

## 3. P3-C: Governance Mainline Integration

- [ ] 3.1 Implement `RiskScorer` service — computes 5-dimensional `RecommendationRiskScore` from pipeline context: emotional_pressure (from intervention dial action_weight + behavioral state), dependency_risk (from consecutive empathy_only count), urgency_pressure (from motivation_style), manipulation_risk (from LLM output audit signals), emotional_fragility (from valence + fatigue_level). **Governance: core safety addition.**
- [ ] 3.2 Implement `pre_reward_validation` — validates PendingEvaluation data before reward computation: temporal consistency (events after recommendation), valence range check, duplicate prevention. Reject invalid evaluations with governance audit log. **Governance: data integrity gate.**
- [ ] 3.3 Implement `post_reward_validation` — validates weight adjustments before application: delta ≤ 0.15, no prohibited dimension targeting, polarity consistency (positive reward → increase), normalization maintained. Reject violations with governance audit log. **Governance: learning drift prevention.**
- [ ] 3.4 Implement `learning_safety_gate` — monitors 5-evaluation rolling average reward per user. If downward trend detected (5 consecutive negative, decreasing), revert adaptive scoring to fixed weights. Recovery after 3 consecutive positive evaluations. **Governance: automatic safety revert.**
- [ ] 3.5 Extend `GovernanceAuditLog` integration — ensure all reward computations, weight adjustments, and governance validations produce audit entries with event_type, user_id, timestamp, payload, and rationale. Wire to existing audit log read API. **Governance: observability for all learning-path changes.**
- [ ] 3.6 Add `RecommendationRiskScore` to pipeline context and API response (optional field). Wire risk score computation into pipeline between constraint gate and post-pipeline audit. **Governance: advisory scoring, does not block recommendations.**
- [ ] 3.7 Write tests for governance mainline — risk scoring dimensions, pre-reward validation (valid/invalid cases), post-reward validation (bounds/prohibited/polarity), learning safety gate (revert + recovery), audit log completeness. **Governance: test-only.**

## 4. P3-D: Reward-driven Adaptation

- [ ] 4.1 Extend `AdaptiveScoringService` to accept optional `RewardSignal` data — constructor parameter, opt-in. When provided and ≥ 5 signals with confidence > 0.5 exist, compute reward-modulated weight adjustments per dimension. **Governance: bounded adaptation, governance-validated.**
- [ ] 4.2 Implement bounded reward adaptation logic — max_delta: 0.15 per cycle, exponential decay (half-life 30 days), polarity consistency enforcement. Apply adjustments only after `post_reward_validation` passes. **Governance: hard bounds on all adaptations.**
- [ ] 4.3 Wire reward signals to scoring in `PipelineAdapter` — load user's recent reward signals, pass to `AdaptiveScoringService` when available. Fallback to existing behavior when no reward data. **Governance: opt-in, backward compatible.**
- [ ] 4.4 Implement reward attribution logging — record "associated with" (not "caused by") in audit log. Track which dimensions received adjustments and why. **Governance: audit trail for all weight changes.**
- [ ] 4.5 Write tests for reward-driven adaptation — reward-modulated activation threshold, bounded deltas, decay over time, polarity enforcement, governance validation integration, backward compatibility (no reward data = identical behavior), per-user isolation. **Governance: test-only.**

## 5. Integration & Verification

- [ ] 5.1 End-to-end integration test — full loop: create session → get recommendation with explainability → record behavior events → trigger delayed evaluation → compute reward → validate governance → apply weight adjustment → verify next recommendation reflects adjustment. **Governance: validates entire governance chain.**
- [ ] 5.2 Verify cold-start behavior — new user with no history gets fixed-weight scoring, no reward modulation, explainability with fallback fields. No governance violations. **Governance: cold-start is safe.**
- [ ] 5.3 Verify governance safety net — simulate declining reward trend → confirm revert to fixed weights. Simulate prohibited dimension adjustment → confirm rejection. Verify all audit log entries are present. **Governance: core safety verification.**
- [ ] 5.4 Update OpenSpec spec files — sync delta specs from this change into `openspec/specs/` base specs (explainability, behavior-outcome-loop, governance-mainline as new; behavioral-outcome-learning, behavioral-governance, adaptive-scoring as modified). **Governance: documentation only.**
