## Context

Go Now's backend has 12+ behavioral subsystems (interpretation, preference signals, longitudinal learning, recovery cycle, temporal intelligence, outcome learning, reality alignment, governance, observatory, adaptive scoring, adaptive intervention) built as independent services. The current pipeline is a linear request-response flow: API → PipelineAdapter → SpecBoundAIPipeline → result. Behavior events are recorded by `BehaviorEventService` and a signal extraction job is "enqueued" — but no consumer exists. The `longitudinal_integration.py` module defines integration functions (`compute_recovery_adjustment`, `compute_longitudinal_scoring_adjustment`, etc.) but they are not called from the pipeline execution path.

The core problem: **behavioral data flows in (event collection) but does not circulate back (adaptive refresh)**. Each subsystem was built with the assumption that some higher-level orchestrator would call it at the right time. That orchestrator does not exist.

**Current architecture boundaries:**

- `SpecBoundAIPipeline` owns synchronous recommendation generation (sub-second, request-blocking)
- `PipelineAdapter` owns session lifecycle, context loading, and result persistence
- Post-pipeline operations (observatory health check, drift snapshots) are non-blocking but fire-and-forget
- No async job infrastructure is defined at spec level — multiple specs reference "enqueue async job" without a queue contract

**Phase constraint:** Architecture is FROZEN until Ignition (L4) and Reality Validation. The orchestrator must work within existing boundaries — no new external dependencies, no new LLM calls for orchestration logic itself.

## Goals / Non-Goals

**Goals:**

1. Close the behavioral feedback loop: every behavior event eventually flows through interpretation → signal extraction → longitudinal update → adaptive refresh
2. Define a clear sync/async boundary: pre-pipeline context loading is synchronous (must complete before recommendation); post-event circulation is asynchronous (eventual consistency)
3. Make every existing behavioral subsystem reachable through a single orchestration path — no more orphaned "enqueue async job" references
4. Prevent behavioral runtime instability: runaway adaptation, identity locking, overfitting, repetitive loops, stale anchoring
5. Ensure all orchestration mutations are governance-validated and audit-logged with trace IDs
6. Provide observability into the behavioral circulation loop health

**Non-Goals:**

1. Real-time streaming event processing (batch intervals are sufficient for behavioral adaptation)
2. New LLM calls within the orchestrator itself (orchestration logic is rule-based; LLM calls remain in the recommendation pipeline)
3. Cross-user behavioral modeling or social features
4. New user-facing API endpoints (orchestration is internal infrastructure)
5. External job queue dependencies (Redis/RabbitMQ) — start with in-process asyncio task queue
6. Autonomous agent behavior or self-modifying orchestration rules

## Decisions

### D1: Orchestrator is a service-layer coordinator, not a new framework

**Choice:** `BehaviorRuntimeOrchestrator` as a plain Python class in `backend/app/services/orchestration/`, using asyncio tasks for background work.

**Alternatives considered:**
- Celery/ARQ task queue: Over-engineered for current scale; adds external dependency and deployment complexity. Revisit at L5+ if throughput demands it.
- FastAPI BackgroundTasks only: Too limited — no retry, no state tracking, no job prioritization.
- Event-driven pub/sub (Redis Streams): No need for fan-out at current scale; adds operational complexity.

**Rationale:** The orchestrator coordinates existing services. It does not replace them. Using asyncio tasks keeps the system single-process, debuggable, and dependency-free. The queue abstraction is behind an internal interface so the implementation can be swapped later.

### D2: Two-tier execution model — sync pre-pipeline, async post-event

**Choice:** Split orchestration into two execution tiers:

**Tier 1 — Synchronous (pre-pipeline, request-blocking):**
- Load last-computed behavioral state (PreferenceProfile, RecoveryCycleProfile, TemporalProfile)
- Load behavioral runtime state (exploration/recovery/hesitation/etc.)
- Validate governance constraints on loaded state
- Inject compiled behavioral context into PipelineContext
- Latency budget: <50ms (DB reads only, no computation)

**Tier 2 — Asynchronous (post-event, non-blocking):**
- Behavioral interpretation of new events
- Signal extraction and longitudinal state update
- Recovery cycle re-computation
- Temporal profile update
- Outcome evaluation
- Reality alignment check
- Adaptive refresh (recompute derived state for next session)
- Dispatched after event receipt or session completion, runs in background

**Alternatives considered:**
- All-synchronous: Would add 100-500ms to every recommendation request. Unacceptable for UX.
- All-asynchronous: Would mean first-session users get no behavioral context. Unacceptable for product quality.
- Hybrid with per-stage sync/async selection: Too complex; the sync/async boundary is naturally at the pipeline entry point.

**Rationale:** The pipeline is the latency-critical path. Pre-pipeline loading is read-only and fast. Post-event processing can tolerate seconds of delay — behavioral adaptation operates on timescales of days, not milliseconds.

### D3: Behavioral runtime state machine with typed states

**Choice:** Define a `BehavioralRuntimeState` enum with explicit states and deterministic transitions:

```
exploration → (repetition detected) → repetition_risk
exploration → (fatigue rising) → overload
exploration → (emotion stagnant) → emotional_drift
recovery → (velocity stalls) → hesitation
recovery → (relapse detected) → recovery (reset timer)
hesitation → (intervention effective) → exploration
hesitation → (no intervention response) → frozen
overload → (governance override) → recovery
repetition_risk → (novelty intervention) → exploration
emotional_drift → (reality alignment correction) → exploration
validation_needed → (governance pass) → previous state
```

**State fields:** `current_state`, `entered_at`, `transition_count_24h`, `last_intervention_response`, `damping_factor`.

**Damping:** After 3+ transitions in 24h, apply damping factor (0.5) to suppress rapid oscillation. State machine will not transition more than once per 15-minute window unless triggered by governance override.

**Alternatives considered:**
- Continuous scoring (no discrete states): Harder to reason about, debug, and apply governance rules to. Discrete states provide clear audit points.
- Hierarchical state machine (HSM): Over-engineered for current state count. Flat enum with transition table is sufficient and more transparent.

**Rationale:** Discrete states make the runtime explainable ("user is in recovery state because X, Y, Z") and enable governance to apply state-specific constraints. Damping prevents flapping between states.

### D4: Async job contract with idempotency and bounded retries

**Choice:** Define an internal `CirculationJob` protocol:

```python
@dataclass
class CirculationJob:
    job_id: str          # deterministic: f"{user_id}:{stage}:{trigger_event_id}"
    user_id: str
    stage: str           # interpretation, signal_extraction, longitudinal_update, etc.
    priority: int        # 0=critical, 1=normal, 2=deferred
    created_at: datetime
    attempts: int = 0
    max_attempts: int = 3
    payload: dict        # stage-specific input data
```

**Idempotency:** `job_id` is deterministic — same trigger event always produces the same job_id. Duplicate submissions are deduplicated.

**Retry:** Exponential backoff (1s, 5s, 25s). After max_attempts, the job is logged as failed and the stage is marked as degraded for that user. Degraded stages are skipped in subsequent orchestrations until the next successful run.

**Consistency model:** Eventual consistency with a freshness guarantee — the system guarantees that behavioral state is updated within 5 minutes of event receipt under normal load. Under degradation, the system falls back to stale state with a staleness flag.

**Alternatives considered:**
- At-least-once with idempotent consumers: Same outcome, but explicit job_id deduplication is simpler to reason about.
- Exactly-once: Not achievable in a single-process system without 2PC. Idempotency provides equivalent semantics.
- No retry, fail-silent: Too risky — transient DB errors would permanently skip behavioral updates.

### D5: Orchestration stages as a directed pipeline

**Choice:** Define stages as an ordered pipeline with explicit failure behavior:

| Stage | Input | Output | Failure Behavior | Retry | Consistency |
|-------|-------|--------|-----------------|-------|-------------|
| **intake** | Raw BehaviorEvent | Interpreted event envelope | Skip event, log warning | No (event is logged regardless) | N/A |
| **interpretation** | Event envelope | BehavioralInterpretation | Use fallback (no interpretation) | 2x, 1s backoff | Eventual |
| **signal_extraction** | Interpretation + history | Updated PreferenceSignals | Use stale signals | 3x, exp backoff | Eventual |
| **longitudinal_update** | New signals | LongitudinalPreferenceState | Use stale state | 3x, exp backoff | Eventual |
| **recovery_update** | Session pair data | RecoveryCycleProfile | Use stale profile | 2x, 5s backoff | Eventual |
| **temporal_update** | Session timestamp data | TemporalProfile | Use stale profile | 2x, 5s backoff | Eventual |
| **outcome_evaluation** | Recommendation + feedback | OutcomeEvaluationRecord | Skip evaluation, retry next cycle | 1x, 30s backoff | Eventual |
| **reality_alignment** | Outcome + longitudinal state | Alignment correction | No correction (risky to skip) | 1x, 60s backoff | Eventual |
| **governance_validation** | All updated signals | Validation result (pass/block) | Block all mutations until validated | 2x, 1s backoff | Synchronous (blocking) |
| **adaptive_refresh** | Validated state | Refreshed runtime context | Use stale context | 1x, 5s backoff | Eventual |
| **observability** | Stage results + timing | Structlog entry + metrics | No-op (observability never blocks) | No | N/A |

**Key invariant:** Governance validation MUST succeed before adaptive refresh applies. If governance fails, refresh is skipped and the system uses stale state.

### D6: Runtime refresh is bounded and dampened

**Choice:** All adaptive state updates are bounded by:

1. **Per-session delta limit:** No signal value can change by more than 0.15 in a single session
2. **Damping factor:** After 3+ state transitions in 24h, all updates are multiplied by 0.5
3. **Identity lock prevention:** Long-term signals are capped at 0.8 confidence maximum — the system never becomes "certain" about user preferences
4. **Overfitting guard:** If a user has fewer than 10 sessions, longitudinal influence is linearly scaled from 0.0 to 1.0 (cold-start ramp)
5. **Repetition loop break:** If reality alignment detects self-reinforcing loops, affected signals are decayed at 2x rate for 7 days
6. **Stale anchoring expiry:** Signals not reinforced within 2x their decay half-life are force-decayed to below-threshold confidence

**Alternatives considered:**
- No bounds (let EMA handle convergence): Risk of slow-onset identity locking; EMA converges but does not prevent it.
- Hard bounds only (no damping): Too rigid; legitimate preference shifts would be blocked.
- User-facing preference control: Valuable but out of scope for this change; adds UI/UX complexity.

### D7: Structlog-based observability with trace IDs

**Choice:** Every orchestration run produces a structured log entry with:

```python
{
    "event": "behavioral_circulation",
    "trace_id": f"{user_id}:{session_id}:{unix_ts}",
    "user_id": "anon_xxx",      # pseudonymized
    "stages_completed": [...],
    "stages_failed": [...],
    "state_transition": { "from": "recovery", "to": "exploration", "reason": "..." },
    "damping_active": True,
    "governance_blocks": [],
    "total_latency_ms": 340,
    "health_score": 0.72
}
```

**Health metrics** (exposed via existing `/runtime/health` endpoint):
- `circulation_success_rate`: % of orchestration runs that complete all stages
- `avg_circulation_latency_ms`: Mean end-to-end latency
- `active_loop_count`: Users currently flagged by reality alignment
- `governance_block_rate`: % of mutations blocked by governance
- `staleness_distribution`: Histogram of state freshness across users

**Loop detection:** Observatory computes a `behavioral_loop_score` per user by checking: same state for 5+ consecutive circulations, same recommendation archetype for 3+ sessions, and outcome scores that do not improve over time.

## Risks / Trade-offs

**[R1] Single-process bottleneck** → All orchestration runs in the FastAPI process. Under high load, asyncio task queue could grow unbounded. **Mitigation:** Cap in-flight jobs per user (max 3). Drop lowest-priority jobs when cap is reached. Monitor queue depth via observability metrics. Revisit with external queue at L5+.

**[R2] Stale state on first request** → A new user's first request has no behavioral context. **Mitigation:** This is by design — cold-start users get default profiles. The overfitting guard (6) ensures the system does not over-commit to sparse data.

**[R3] Governance validation latency** → If governance checks are slow, they delay adaptive refresh. **Mitigation:** Governance validation is rule-based (no LLM calls). Current implementation completes in <10ms. If this changes, governance validation can be parallelized with other stages.

**[R4] Damping may suppress legitimate preference shifts** → A user who genuinely changes preferences may have their updates dampened. **Mitigation:** Damping only activates after 3+ transitions in 24h, which is abnormal. Legitimate shifts occur gradually over days and are not affected.

**[R5] Observability overhead** → Structlog entries and metrics computation add overhead. **Mitigation:** Structlog is already used throughout the codebase. Metrics computation is O(1) per user (no aggregation scans). Health score recomputation is triggered by the orchestrator, not polled.

**[R6] Phase policy constraint** → Architecture is frozen until Ignition. The orchestrator must not introduce new architectural patterns that conflict with existing boundaries. **Mitigation:** The orchestrator is a service-layer coordinator using existing patterns (asyncio tasks, structlog, SQLAlchemy async). No new frameworks or external dependencies.
