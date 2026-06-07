## Why

Go Now has high AI intelligence but broken circulation. The 13-step recommendation pipeline computes deep behavioral signals, but:

1. **No outcome feedback** — `OutcomeEvaluator` exists but `pending_evaluations` is never populated; the evaluation stage always short-circuits.
2. **No explainability delivery** — `ArchetypeExplainabilityBuilder` runs internally but the trace never reaches `AnalyzeResponse`; users see only 1 LLM-generated sentence.
3. **No reward signal** — `AdaptiveScoringService` adjusts weights from preference signals but has no verification loop; personalization is open-loop.
4. **Governance is not on the learning path** — crisis detection and constraint gates are production-ready, but once a reward loop exists, governance must validate the learning itself.

**Why now:** P1-P2 built the intelligence. Before adding more AI capabilities, we must close the behavior loop so the system can verify whether recommendations actually help users act.

## What Changes

- **Wire explainability to API/frontend**: expose `psychological_need`, `behavior_goal`, `why_this_scene`, `why_low_pressure`, `expected_emotional_shift` in the response schema. Add `ExplainabilityAssembler` + frontend reasoning card.
- **Activate outcome evaluation**: add `OutcomeTriggerService` (creates pending evaluations on recommendation) + `DelayedEvaluationWorker` (scans due evaluations, scores, writes reward signals). Introduce `RewardSignal` model with `reward_score ∈ [-1.0, +1.0]`.
- **Governance on learning path**: add `Recommendation Risk Score` (continuous, 5 dimensions), `pre_reward_validation` and `post_reward_validation` gates, `learning_safety_gate` preventing drift toward manipulation.
- **Reward-driven weight adaptation**: connect `RewardSignal` to `AdaptiveScoringService` for bounded weight adjustment (`max_delta: 0.15`, `decay_enabled: true`, `governance_checked: true`).

## Capabilities

### New Capabilities

- `explainability`: Explainability contract — structured reasoning trace (psychological need, behavior goal, scene rationale, emotional shift) exposed to API and frontend. Covers P3-A.
- `behavior-outcome-loop`: Outcome trigger, delayed evaluation worker, reward signal model, and passive behavior event chain. Covers P3-B.
- `governance-mainline`: Risk scoring (5 dimensions), pre/post reward validation, learning safety gate. Covers P3-C.

### Modified Capabilities

- `behavioral-outcome-learning`: Add trigger mechanism — `OutcomeTriggerService` creates `PendingEvaluation` on recommendation creation; delayed worker scans and executes. Current spec defines evaluation model but not the trigger path.
- `behavioral-governance`: Add risk scoring and learning-path governance. Current spec defines signal-level governance; this adds recommendation-level risk scoring and reward-loop validation.
- `adaptive-scoring`: Add reward-driven weight adjustment. Current spec defines preference-signal modulation; this adds closed-loop adaptation via reward feedback with bounded deltas.

## Impact

- **API**: `AnalyzeResponse` schema gains `explainability` field; new `/rewards` read endpoint for observability.
- **Database**: new `reward_signals` table + `pending_evaluations` table; `explainability_records` table gains write path.
- **Background jobs**: new `DelayedEvaluationWorker` (scheduled scan of due evaluations).
- **Services**: new `OutcomeTriggerService`, `ExplainabilityAssembler`, `RiskScorer`; modified `AdaptiveScoringService`, `PipelineAdapter`, governance stage.
- **Governance**: all learning-path changes require governance validation before deployment; reward signals are governance-auditable.
- **Frontend**: new `EmotionalReasoningCard` component in Result page; no new pages.
- **Breaking**: none — all additions are additive; cold-start behavior unchanged.
