## Context

Go Now is an AI emotional decision assistant. Its runtime pipeline converts user emotional input into place recommendations with behavioral push messages. The system already has:

- **ExperimentService**: hash-bucket variant assignment, session-level experiment_context, policy override injection
- **OutcomeEvaluationRecord**: 24h/7d delayed evaluation with emotion_delta, behavioral_completion, stabilization_signal
- **BehaviorAggregator**: behavioral state computation (frozen/resistant/activated/exploratory/recovering/overloaded)
- **PolicyEngine**: 8 intervention policies with experiment override as Priority 1
- **InterventionProfile**: empathy_weight, action_weight, info_density, memory_injection tunables
- **GovernanceCapabilityGate**: permitted/prohibited dimension enforcement

**The critical gap**: Outcome evaluations are never linked back to experiment variants. The attribution chain is broken:

```
Session → experiment_context → recommendation → 24h evaluation
                                                    ↑
                                              NOT linked
                                              to variant
```

Without this linkage, the system cannot learn which intervention strategies actually work for which emotional-behavioral states.

**Constraints**: Architecture is frozen until Ignition (L4) + Reality Validation. This change must be additive — no modifications to core pipeline flow, scoring, or governance boundaries.

## Goals / Non-Goals

**Goals:**

1. Close the attribution chain: variant → intervention → outcome → variant
2. Enable state-stratified behavioral learning ("which intervention works for which state?")
3. Provide human-readable, governance-reviewable learning reports
4. Maintain full explainability — every attribution has a traceable reasoning chain
5. Preserve all existing governance boundaries (anti-manipulation, anti-coercion, protected states)

**Non-Goals:**

1. Automatic policy mutation based on experiment results
2. Multi-dimensional factorial experiments
3. Concurrent overlapping experiments on the same behavioral dimension
4. Real-time optimization or reinforcement learning
5. Engagement-maximizing metrics (we optimize for behavior activation, not screen time)
6. Statistical significance testing beyond basic confidence intervals (MVP scale)
7. User-facing experiment dashboards

## Decisions

### Decision 1: Single-Dimension Experiments Only (v1)

**Choice**: Each experiment operates on exactly ONE intervention dimension. No factorial designs.

**Rationale**: 
- Go Now's sample size is small (MVP). Factorial experiments need N× more samples per cell.
- Single-dimension experiments produce interpretable, auditable results: "empathy intensity matters" vs. "empathy×density interaction p=0.03" (unreadable).
- Governance review requires simplicity. Reviewing "change X, observe Y" is tractable; reviewing "change X×Z interaction" is not.
- Composability is deferred to v2 when sample sizes support it.

**Alternatives considered**:
- Full factorial: rejected — sample size requirements infeasible at MVP scale, governance complexity unacceptable.
- Bandit algorithms: rejected — requires automatic reallocation, violates "human-reviewed learning" principle.

### Decision 2: Attribution via Exposure Records, Not Just Session Context

**Choice**: Create explicit `exposure_records` that capture the full intervention state at the moment of recommendation delivery, separate from the session-level experiment_context.

**Rationale**:
- `experiment_context` on EmotionSession is a snapshot at session creation. The actual intervention applied (policy, dial settings, prompt variant) may differ due to runtime overrides (safety valve, adaptive dial, governance gate).
- Attribution requires knowing what was *actually delivered*, not what was *planned*.
- Exposure records become the single source of truth for "what intervention did this user receive?"

**Alternatives considered**:
- Extend experiment_context with more fields: rejected — couples session lifecycle to experiment lifecycle, makes attribution fragile to session mutations.
- Post-hoc reconstruction from policy_log: rejected — policy_log doesn't capture all dial parameters; reconstruction is lossy.

### Decision 3: Attribution Linked to Outcome via Recommendation FK

**Choice**: `attribution_records` reference both `exposure_record_id` and `outcome_evaluation_record_id`, forming a many-to-one bridge.

**Rationale**:
- One exposure can have multiple outcome windows (24h, 7d). Each window produces a separate attribution.
- Linking via recommendation_id alone is insufficient — the same recommendation could theoretically be re-evaluated.
- Explicit FK chain: `session → exposure → recommendation → outcome → attribution` provides full traceability.

```
┌──────────┐    ┌──────────┐    ┌──────────────┐    ┌──────────┐
│ Session  │───▶│ Exposure │───▶│ Recommendation│───▶│ Outcome  │
│          │    │ Record   │    │              │    │Evaluation│
└──────────┘    └──────────┘    └──────────────┘    └────┬─────┘
     │               │                                    │
     └───────────────┴────────────────────────────────────┘
                         Attribution Record
                    (links exposure + outcome)
```

### Decision 4: State Snapshot at Exposure Time

**Choice**: Each `exposure_record` stores a frozen snapshot of the user's behavioral state at the moment of intervention.

**Rationale**:
- Behavioral state changes over time. Attributing an outcome to "frozen state" requires knowing the user WAS frozen when the intervention was applied.
- Snapshots enable retrospective stratification without requiring real-time state tracking.
- The snapshot is compact: state label, momentum, resistance, fatigue, p_go_out. ~8 fields.

**Alternatives considered**:
- Reference to UserBehaviorState by FK: rejected — state mutates; FK points to current state, not historical state.
- Recompute state at attribution time: rejected — state may have changed; historical computation is unreliable.

### Decision 5: Governance Review Mandatory for Learning Reports

**Choice**: Learning reports are generated but NOT automatically applied. Policy recommendations require human governance review before any action.

**Rationale**:
- Go Now's core philosophy is anti-manipulation. Automatic optimization creates drift toward manipulation-adjacent patterns.
- Behavioral data is noisy at MVP scale. Automated decisions on noisy data amplify bias.
- Governance review creates an audit trail: "human X approved change Y based on insight Z."
- The ShadowAdaptationManager already exists for shadow-mode testing — learning insights feed into shadow mode, not runtime.

**Alternatives considered**:
- Automatic policy mutation with safety bounds: rejected — safety bounds are gameable; "low pressure" optimization still drifts.
- A/B test auto-winner promotion: rejected — premature at MVP scale; requires statistical power we don't have.

### Decision 6: Conservative Statistical Methodology

**Choice**: Wilson score confidence intervals + minimum sample thresholds. No p-values, no Bayesian methods, no sequential testing.

**Rationale**:
- Wilson intervals work well for small samples and bounded proportions (0-1).
- Minimum sample thresholds (N≥30 per variant-state cell) prevent acting on noise.
- No p-values avoids the "significant but meaningless" trap common in small-sample behavioral data.
- Sequential testing (always-valid p-values) is deferred to v2 when traffic warrants it.

**Alternatives considered**:
- Bayesian A/B testing: rejected — prior selection is subjective; adds complexity without clear benefit at MVP scale.
- Fisher's exact test: rejected — computationally fine but less intuitive for governance review than confidence intervals.

### Decision 7: Dimension Variants as Configuration, Not Prompts

**Choice**: Dimension variants store parameter overrides (intervention dial settings, policy constraints, prompt template keys) rather than raw prompt text.

**Rationale**:
- Prompt text is LLM-generated at runtime from InterventionProfile parameters.
- Storing parameter overrides (e.g., `empathy_weight: 0.9, info_density: "minimal"`) keeps variants portable across prompt template versions.
- Prompt template changes don't invalidate experiment assignments.

**Alternatives considered**:
- Full prompt templates per variant: rejected — creates maintenance burden; prompt evolution invalidates experiments.
- YAML/config files: rejected — loses type safety; Pydantic schemas are already in place.

## Risks / Trade-offs

**[Risk] Insufficient sample size for state-stratified analysis** → Mitigation: Minimum N=30 per cell. Cells below threshold report "insufficient data" rather than producing unreliable insights. Aggregate (non-stratified) results available as fallback.

**[Risk] Attribution lag (24h-7d delay)** → Mitigation: Attribution is batch-computed by the circulation job. Real-time attribution is not required for learning reports. Design explicitly supports delayed evaluation windows.

**[Risk] Survivorship bias in behavioral completion** → Mitigation: Attribution records distinguish between "user didn't go out" vs. "user didn't respond to feedback prompt" (censored data). Reports flag when censoring rate exceeds 40%.

**[Risk] Experiment dimension confounding** → Mitigation: v1 only allows one active experiment per dimension, and only ONE dimension experiment active at a time. This eliminates cross-dimension confounding by construction.

**[Risk] Governance bottleneck** → Mitigation: Learning reports are batch-generated weekly. Governance review is asynchronous. No experiment requires real-time governance approval — only learning insight application does.

**[Trade-off] Single-dimension limits learning speed** → Accepted: At MVP scale, the statistical power doesn't support multi-dimension experiments anyway. Single-dimension is the honest choice.

**[Trade-off] Human-reviewed learning is slower** → Accepted: Speed is not the priority. Correctness, safety, and explainability are. The system can accelerate in v2/v3 when trust is established.

## Migration Plan

### Phase 1: Variant Tagging + Attribution Linkage (Foundation)

1. Add `dimension`, `dimension_value` to `ExperimentConfig` model
2. Create `exposure_records` table — one row per pipeline execution per experiment
3. Create `attribution_records` table — links exposure → outcome evaluation
4. Extend `OutcomeEvaluationRecord` with `attribution_record_id` FK
5. Modify `ExperimentService.resolve_for_session()` to emit full exposure context
6. Modify pipeline adapter to write exposure record before recommendation generation
7. Modify circulation job outcome_evaluation_stage to create attribution records
8. **Backfill**: Link existing experiment_context sessions to new exposure records where possible

**Feature flag**: `EXPERIMENT_ATTRIBUTION_ENABLED` — controls whether attribution records are written. Default OFF. Enables gradual rollout.

**Rollback**: Disable feature flag. Exposure/attribution tables remain but are not written to. No impact on existing behavior.

### Phase 2: State-Stratified Analysis

1. Add behavioral state snapshot fields to exposure_records
2. Create `BehavioralLearningService` — computes variant-outcome metrics segmented by state
3. Add state-stratification to `analysis.py` — per-variant, per-state metric computation
4. Create API endpoint for attributed experiment results
5. Add confidence interval computation per state-variant cell

**Feature flag**: `BEHAVIORAL_LEARNING_ANALYSIS` — controls whether state-stratified analysis runs.

### Phase 3: Learning Report Generation

1. Create `LearningReportGenerator` — produces human-readable reports
2. Create `learning_insights` table — persists generated insights
3. Create report template system (markdown-based, audit-friendly)
4. Add weekly report generation to circulation job
5. Create governance review interface (API endpoint for report retrieval + approval workflow)

**Feature flag**: `LEARNING_REPORT_GENERATION` — controls whether reports are generated.

### Phase 4: Governed Policy Recommendation

1. Create `PolicyRecommender` — suggests policy adjustments based on learning insights
2. Add recommendation approval workflow (governance review required)
3. Shadow-mode deployment of recommended policy changes
4. A/B validation of shadow recommendations before runtime promotion

**Feature flag**: `GOVERNED_POLICY_RECOMMENDATION` — controls whether recommendations are generated.

### Observability

- All phases add structured logging via structlog
- `RuntimeMetric` entries for: exposure_record_created, attribution_record_created, learning_report_generated, policy_recommendation_created
- Prometheus counters for experiment pipeline throughput
- Dashboard query templates for attribution chain completeness

## Open Questions

1. **Experiment dimension for MVP**: Which dimension should the first experiment target? The user's original proposal suggests "behavioral push message tone" — but this overlaps with the existing ToneShift experiment. Should v1 experiments start with a different dimension (e.g., ACTION_PRESSURE or INFO_DENSITY)?

2. **Backfill strategy for existing sessions**: Current experiment_context sessions lack behavioral state snapshots and exposure records. Should we attempt reconstruction from policy_log, or start fresh attribution from Phase 1 forward only?

3. **Learning report frequency**: Weekly batch generation was proposed. Should there be an on-demand generation capability for governance review, or is weekly cadence sufficient?

4. **Shadow mode integration**: The existing `ShadowAdaptationManager` operates independently. Should learning insights feed INTO shadow adaptation, or should they be parallel systems?

5. **Minimum viable experiment**: What's the smallest experiment we can run to validate the attribution pipeline works? A 2-variant, single-dimension, 30-user-per-variant experiment? Or smaller?
