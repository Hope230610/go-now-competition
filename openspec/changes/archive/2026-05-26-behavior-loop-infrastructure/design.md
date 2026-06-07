## Context

Go Now's AI pipeline (emotion → scenario → recommendation → motivation) runs 13 internal steps, but only 3 produce user-facing output. The behavioral intelligence layer (state machine, recovery cycles, 20-signal preference taxonomy, adaptive scoring) is fully operational but operates open-loop — there is no mechanism for the system to learn whether its recommendations actually helped users act.

Key existing infrastructure:
- `OutcomeEvaluator` + `BehavioralCompletionDetector` — pure computation, no trigger
- `ArchetypeExplainabilityBuilder` — runs in pipeline, trace not wired to API
- `AdaptiveScoringService` — adjusts weights from preferences, no reward verification
- `GovernanceV2` — crisis detection, constraint gates, post-pipeline audit all enforced; but not on the learning path
- `BehaviorRuntimeOrchestrator` — 11-stage circulation pipeline with async job queue

**Architecture is FROZEN** per phase policy. This change operates within the existing FastAPI/SQLAlchemy/async stack. No new external dependencies.

## Goals / Non-Goals

**Goals:**
1. Close the behavior feedback loop: recommendation → user action → outcome evaluation → reward signal → scoring adjustment → improved next recommendation
2. Expose the internal explainability chain to users via API and frontend
3. Add continuous risk scoring on the learning path to prevent drift toward manipulation
4. Validate the full loop end-to-end with bounded, auditable adaptation

**Non-Goals:**
- No RL/autonomous policy evolution
- No self-modifying prompts or unsupervised adaptation
- No GPS dwell tracking, geo-surveillance, or forced check-ins
- No AI companion behavior,主动关怀, or engagement optimization
- No new external services or infrastructure (no Redis, no Celery — use existing async job queue)
- No new LLM calls for explainability (use existing pipeline computation)

## Decisions

### D1: Explainability as pipeline wire-up, not new computation

**Decision:** Wire existing internal traces (CognitiveResolution, SpaceMatchingOutput, ArchetypeSelectionTrace, InterventionCalibration) to `AnalyzeResponse` via an `ExplainabilityAssembler`. No new LLM calls.

**Rationale:** The 13-step pipeline already computes psychological_need, behavior_goal, space_requirements, archetype scoring, and constraint filtering. The data exists — it's just not in the response schema. Adding an LLM call for "explain why" would be slow, expensive, and redundant.

**Alternative considered:** Generate explanations via a separate LLM call post-pipeline. Rejected: adds latency, cost, and a second failure mode for no real benefit.

### D2: Outcome trigger at recommendation persistence, not at session end

**Decision:** `OutcomeTriggerService` creates `PendingEvaluation` records inside `PipelineAdapter._persist_results()`, immediately after `RecommendationItem` is saved. The evaluation window (24h/7d) starts from this moment.

**Rationale:** Tying trigger to persistence ensures every recommendation gets an evaluation record. Waiting for session end is unreliable (user might close app without explicit session end).

**Alternative considered:** Trigger at session end. Rejected: unreliable signal; many sessions end via app close without explicit termination.

### D3: Delayed evaluation via orchestrator circulation, not a separate worker

**Decision:** Reuse the existing `CirculationJobQueue` for delayed evaluations. Add a new stage `DELAYED_OUTCOME_EVALUATION` that scans for due `PendingEvaluation` records and executes scoring.

**Rationale:** The orchestrator already handles async background jobs with retry, trace, and lifecycle management. Adding a separate Celery/Redis worker introduces new infrastructure for a problem the existing system already solves.

**Alternative considered:** Separate background worker (Celery/Redis). Rejected: adds infrastructure dependency; orchestrator already provides the needed execution model.

### D4: Reward signal as a simple bounded score, not RL

**Decision:** `RewardSignal.reward_score ∈ [-1.0, +1.0]` computed from passive behavior events (route click, revisit, favorite, emotional delta, dismiss, rapid close). Fed to `AdaptiveScoringService` as a weight adjustment multiplier with `max_delta: 0.15`.

**Rationale:** Simple bounded scoring is auditable, predictable, and avoids the complexity of RL. At this stage we need to verify the loop works, not optimize it aggressively.

**Alternative considered:** Multi-armed bandit or Thompson sampling. Rejected: premature optimization; we don't have enough data volume yet.

### D5: Risk scoring as continuous 5-dimensional assessment, not binary gate

**Decision:** `RiskScorer` outputs a continuous `RecommendationRiskScore` with 5 dimensions: emotional_pressure, dependency_risk, urgency_pressure, manipulation_risk, emotional_fragility. Used as a governance signal, not a hard filter.

**Rationale:** Binary pass/fail loses nuance. A recommendation that's slightly risky in one dimension but safe in others should be flagged, not blocked. The risk score feeds into `GovernanceAuditLog` for monitoring.

**Alternative considered:** Binary risk gate (pass/fail). Rejected: too coarse; would either over-block or under-block.

### D6: Governance insertion points — pre-reward and post-reward validation

**Decision:** Two new governance checkpoints:
- `pre_reward_validation`: validates that pending evaluation data is legitimate (not fabricated, within time bounds)
- `post_reward_validation`: validates that weight adjustments derived from reward signals are within bounded ranges and don't violate prohibited dimensions

**Rationale:** The existing governance layer validates signals at creation and scoring. Reward-based adaptation is a new data path that needs its own validation. Pre-reward prevents garbage-in; post-reward prevents drift.

## Risks / Trade-offs

**[Cold-start starvation]** → New users have no outcome data, so the loop doesn't close for them. **Mitigation:** Sparse feedback handler already falls back to engagement signals at <30% coverage. The loop is designed to degrade gracefully.

**[Delayed evaluation latency]** → 24h minimum before any outcome signal exists. **Mitigation:** This is by design — emotional outcomes need time to manifest. The system accumulates evidence, not instant gratification.

**[Reward signal noise]** → Passive signals (route click, app reopen) are noisy proxies for actual behavioral change. **Mitigation:** Confidence decay model reduces weight of low-confidence evaluations. Outcome scores use association, not causation.

**[Governance overhead]** → Additional validation stages add processing time. **Mitigation:** Both pre/post reward validation are pure computation (<5ms each). No LLM calls, no DB writes in the hot path.

**[Architecture freeze tension]** → Adding new pipeline stages and models within a frozen architecture. **Mitigation:** All changes follow existing patterns (stage registration, service composition, model mixins). No new architectural patterns introduced.

## Migration Plan

1. **Phase 1 (P3-A):** Add explainability schema fields to `AnalyzeResponse`. Wire `ExplainabilityAssembler`. No DB migration needed — `explainability_records` table already exists.
2. **Phase 2 (P3-B):** Add `pending_evaluations` table + `reward_signals` table via Alembic migration. Add `OutcomeTriggerService` and `DELAYED_OUTCOME_EVALUATION` stage. Backfill existing recommendations with pending evaluations (optional).
3. **Phase 3 (P3-C):** Add `RecommendationRiskScore` computation to governance stage. Wire `pre_reward_validation` and `post_reward_validation` into orchestrator. No schema changes.
4. **Phase 4 (P3-D):** Connect reward signals to `AdaptiveScoringService`. Add bounded weight adjustment logic. Existing adaptive scoring tests validate no regression.

**Rollback:** Each phase is independently reversible. Phase 1 is pure API change. Phase 2 tables can be dropped. Phase 3/4 are service-level changes with feature flags.

## Open Questions

1. Should `PendingEvaluation` records be created for ALL recommendations, or only for sessions where the user reached a certain engagement threshold? (Affects data volume.)
2. What is the minimum number of reward signals needed before `AdaptiveScoringService` switches from fixed to reward-modulated weights? (Currently planned: 5 evaluations with confidence > 0.5.)
3. Should the explainability card be shown to all users or gated behind a setting? (Product decision.)
4. How should the system handle the case where a user has multiple recommendations in flight simultaneously? (Each gets its own evaluation, but scoring adjustments aggregate.)
