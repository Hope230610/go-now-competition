# Design: Runtime Causality Reconstruction

## Context

Go Now's pipeline (`emotion → cognitive resolution → space matching → constraint gate → archetype selection → expression → motivation`) is functional but stateless across sessions. The `InteractionLog` and `Recommendation` models contain behavioral data, but nothing reads it back into pipeline decisions. The scoring service exists but is initialized with empty parameters before emotion analysis runs.

Phase A introduces cross-session behavioral state as an additive layer, without redesigning the existing pipeline structure.

## Goals / Non-Goals

**Goals:**
- Feedback modifies future recommendation generation (causality proven)
- User has persistent behavioral state across sessions (continuity established)
- Motivation prompts reference recent behavioral patterns (perception of understanding)
- Scoring service receives real emotion/scenario parameters (data path fixed)

**Non-Goals:**
- Full behavioral state machine with transition rules (Phase B)
- Two-layer recommendation model (intervention + spatial)
- Frontend changes or new API endpoints
- ML-based learning or weight adaptation
- Observability dashboard (separate change)

## Decisions

### D1: Single Behavioral State Entity (Not Per-Emotion Profiles)

**Decision:** One `user_behavior_state` row per user, tracking aggregate behavioral state. Not per-emotion or per-archetype profiles.

**Rationale:** At current scale (<1000 sessions), per-emotion profiles would have insufficient data per profile to be meaningful. A single behavioral state per user provides a coherent "where are you now" signal. Per-emotion granularity can be added in Phase B when data volume supports it.

**Alternatives considered:**
- Per-user-per-emotion profiles: Rejected — cold start problem per profile; most emotions would have 0-2 data points
- Per-user-per-archetype profiles: Rejected — same data sparsity issue
- Aggregated success rates only (no state): Rejected — provides statistics but not "momentum" or trajectory

### D2: Behavioral State Computed, Not Learned

**Decision:** Behavioral state is derived deterministically from recent feedback outcomes. No ML, no RL, no embeddings.

**Rationale:** With <1000 sessions, any learned model would overfit. Deterministic derivation from feedback outcomes (went_out + satisfaction) is interpretable, debuggable, and sufficient for initial causality validation.

**Alternatives considered:**
- RL-based state inference: Rejected — requires exploration that could degrade UX; data insufficient
- Bayesian state estimation: Rejected — over-engineered for current scale
- LLM-inferred state: Rejected — adds latency and cost; rule-based derivation sufficient

### D3: State Injection at Pipeline Start (Not Per-Step)

**Decision:** Load behavioral state once before CognitiveResolver, store on PipelineContext. Not injected at each pipeline step.

**Rationale:** Behavioral state is a pre-pipeline context, not a per-step modifier. Injecting at the start keeps the existing pipeline logic unchanged — CognitiveResolver, ConstraintGate, and Selection all receive state via context if they need it, but their core logic remains identical.

**Alternatives considered:**
- Per-step state injection: Rejected — adds coupling between behavioral state and every pipeline step
- Separate behavioral pipeline: Rejected — creates parallel execution path; too complex for Phase A
- Post-pipeline state update only: Rejected — doesn't close the forward causality loop (state → recommendation)

### D4: Motivation Prompt Injection (Not Expression Prompt)

**Decision:** Behavioral context is injected into the **motivation** prompt, not the **expression** prompt.

**Rationale:** Expression generates the recommendation description (place/archetype narrative). Motivation generates the action-pushing message. Behavioral trajectory awareness ("recently, lower-pressure spaces seem to help") belongs in the motivational framing, not the place description. This also avoids corrupting the LLM's recommendation narration with behavioral metadata.

**Alternatives considered:**
- Inject into expression prompt: Rejected — would cause LLM to narrate behavioral history instead of describing the place
- Inject into both prompts: Rejected — doubles LLM call complexity; motivation alone is sufficient
- Create a third "context" prompt: Rejected — adds LLM call latency; motivation prompt has capacity for context

### D5: State Recomputation on Feedback (Not Real-Time)

**Decision:** Behavioral state is recomputed when feedback is submitted (event-driven), not continuously.

**Rationale:** Behavioral state changes at feedback boundaries (user reports outcome), not continuously. Recomputing on feedback submission is the natural trigger point. No background jobs, no polling, no scheduled recomputation.

**Alternatives considered:**
- Scheduled recomputation (cron): Rejected — adds infrastructure complexity; event-driven is sufficient
- Real-time streaming computation: Rejected — overkill; feedback events are infrequent
- Lazy recomputation (on next session): Rejected — delays state update; previous-session feedback should be reflected immediately

### D6: Trajectory as Last-10 Array (Not Full History)

**Decision:** Store last 10 behavioral states as trajectory. Not full history.

**Rationale:** Trajectory is used for trend computation (momentum direction, velocity). Last 10 is sufficient for 7-day trend windows. Full history adds storage complexity without proportional insight at current scale.

**Alternatives considered:**
- Full history: Rejected — unbounded growth; trend computation only needs recent window
- Last 3: Rejected — too short for meaningful trend (less than 1 week of daily usage)
- Last 30: Rejected — sufficient but adds JSONB payload size; 10 is the minimum viable window

## Architecture

### New Runtime Flow

```
User Input
  │
  ▼
[Emotion Analysis] ── LLM ──→ emotion_label
  │
  ├─── NEW ─── [Load UserBehaviorState]
  │            reads from user_behavior_state table
  │            computes: behavioral_state, momentum, trajectory_summary
  │            stores on PipelineContext
  │
  ▼
[Cognitive Resolver] ── Rules ──→ cognitive_profile
  │              (unchanged — receives state via context if needed)
  ▼
[Space Matching] ── Rules ──→ ranked_archetypes
  │
  ▼
[Constraint Gate] ── Rules ──→ filtered_candidates
  │
  ▼
[Scoring Rerank] ── Rules ──→ reranked (NOW with real success_rate)
  │
  ▼
[Archetype Selection] ── Deterministic ──→ top-1
  │
  ▼
[Expression] ── LLM ──→ recommendation description
  │
  ▼
[Motivation] ── LLM ──→ action prompt
  │                     (NOW with behavioral context injection)
  │
  ▼
[Persist Results]

User Feedback
  │
  ▼
[FeedbackService]
  │
  ├─── EXISTING ─── Write outcome to Recommendation
  │
  └─── NEW ─── [BehaviorAggregator.compute()]
               reads recent InteractionLogs + outcomes
               derives: new_state, momentum_delta, patterns
               writes to user_behavior_state
```

### File Changes

#### A1 — Fix Scoring Break

**`services/pipeline_adapter.py`** (modify):
- Move `get_success_rate()` call from lines 102-108 (before pipeline execution) to after `pipeline_result` is available
- Pass `pipeline_result.emotion_analysis.primary_emotion` and `pipeline_result.scenario.scenario_type` as parameters
- Create `ScoringService` with the real success rate and pass to `pipeline.execute()`

Current broken code:
```python
success_rate = await get_success_rate(
    db,
    primary_emotion="",
    scenario_type="",
)
```

Fixed:
```python
# After pipeline_result is available:
success_rate = await get_success_rate(
    db,
    primary_emotion=pipeline_result.emotion_analysis.primary_emotion,
    scenario_type=pipeline_result.scenario.scenario_type,
)
```

Note: The scoring_service must be created AFTER the pipeline's emotion/scenario steps but BEFORE the reranking step (2.9). This requires either:
- Option A: Two-phase pipeline execution (run steps 1-2.7, then create scoring, then run 2.9-4)
- Option B: Pass scoring_service as a late-bound callable that resolves parameters at step 2.9

Recommended: Option B (late-bound callable) — avoids restructuring the pipeline execution order.

#### A2 — UserBehaviorState Entity

**`models/behavior/user_behavior_state.py`** (new):
```python
class UserBehaviorState(Base):
    __tablename__ = "user_behavior_state"

    user_id: int                    # PK, FK → users
    current_state: str              # frozen|resistant|activated|exploratory|recovering|overloaded
    momentum: float                 # -1.0 to 1.0 (negative=regressing, positive=improving)
    resistance_level: float         # 0.0 to 1.0 (high=resistant to action)
    activation_capacity: float      # 0.0 to 1.0 (capacity to take action)

    last_emotion: str | None        # most recent emotion label
    last_archetype: str | None      # most recent recommended archetype
    last_intervention: str | None   # most recent intervention type

    recent_patterns: JSON           # list of extracted behavioral patterns
    trajectory: JSON                # list of last 10 state snapshots

    success_signal: float           # 0.0 to 1.0 (rolling success rate)

    updated_at: datetime
```

**`alembic/versions/xxxx_add_user_behavior_state.py`** (new):
- CREATE TABLE with columns matching model
- Index on `user_id` (unique)

#### A3 — Behavioral Aggregation Layer

**`services/behavior/behavior_aggregator.py`** (new):

Core functions:
- `compute_state(feedbacks, logs) -> str`: Derives behavioral state from recent outcomes
  - `frozen`: 0 successful outings in last 5 sessions
  - `resistant`: 1-2 successful outings in last 5, high negative emotions
  - `activated`: 3+ successful outings in last 5
  - `exploratory`: 4+ successful outings with diverse archetypes
  - `recovering`: improving trajectory from frozen/resistant
  - `overloaded`: high satisfaction but high-intensity emotions consistently

- `compute_momentum(feedbacks) -> float`: Slope of success signal over last 10 sessions
  - Positive = improving, Negative = regressing, Zero = stable

- `compute_resistance(feedbacks, logs) -> float`: Ratio of "didn't go out" to total recommendations

- `extract_patterns(logs) -> list[str]`: Extract recurring patterns (e.g., "prefers_cafe_when_stressed", "walks_success_at_night")

**`repositories/behavior_state.py`** (new):
- `get_by_user_id(user_id) -> UserBehaviorState | None`
- `upsert(user_id, state) -> UserBehaviorState`

#### A4 — Pipeline Context Injection

**`spec/runtime/context.py`** (modify):
Add fields:
```python
# -- P2: Behavioral State (cross-session) ----
user_behavior_state: UserBehaviorState | None = None
behavioral_context: dict = field(default_factory=dict)
trajectory_summary: dict = field(default_factory=dict)
```

**`services/pipeline_adapter.py`** (modify):
Before pipeline execution, load behavioral state:
```python
behavior_state = await behavior_state_repo.get_by_user_id(user_id)
context.user_behavior_state = behavior_state
context.behavioral_context = build_behavioral_context(behavior_state)
context.trajectory_summary = build_trajectory_summary(behavior_state)
```

#### A5 — Motivation Prompt Injection

**`spec/compiler/prompt_compiler.py`** (modify):
Extend motivation prompt template to accept `{{behavioral_context}}` variable:
```
Recent behavioral context:
{{behavioral_context}}

Instructions: Reference this context naturally in your motivation message.
Do NOT directly state behavioral data. Instead, express understanding through
gentle, non-clinical phrasing. Example:
- Instead of "Your success rate for cafe visits is 80%"
- Say "安静的地方似乎对你更有帮助"
```

**`spec/runtime/ai_pipeline.py`** (modify):
In `_wrap_motivation_llm()`, render `{{behavioral_context}}` with formatted context from `context.behavioral_context`.

#### A6 — State Update After Feedback

**`services/feedback_service.py`** (modify):
After existing feedback persistence:
```python
# Existing: write outcome to Recommendation
rec.went_outcome = went_out
rec.satisfaction = satisfaction
rec.feedback_status = FeedbackStatus.COMPLETED
await self.db.flush()

# NEW: recompute behavioral state
state = await BehaviorAggregator.compute(
    db=self.db,
    user_id=user_id,
)
await self._state_repo.upsert(user_id=user_id, state=state)
```

### Behavioral State Derivation Logic

```python
def compute_state(feedbacks: list[FeedbackRecord]) -> str:
    """Derive behavioral state from recent feedback outcomes."""
    if len(feedbacks) < 2:
        return "resistant"  # cold start: assume resistant

    recent = feedbacks[-5:]  # last 5 sessions

    success_count = sum(1 for f in recent if f.went_out and f.satisfaction and f.satisfaction >= 3)
    failure_count = len(recent) - success_count

    # Frozen: no successful outings
    if success_count == 0:
        return "frozen"

    # Overloaded: high success but consistently high-intensity emotions
    if all(f.intensity and f.intensity > 7 for f in recent if f.went_out):
        return "overloaded"

    # Exploratory: high success with diverse archetypes
    if success_count >= 4:
        archetypes = set(f.archetype for f in recent if f.went_out)
        if len(archetypes) >= 3:
            return "exploratory"
        return "activated"

    # Recovering: improving trajectory
    if len(feedbacks) >= 4:
        first_half = feedbacks[-4:-2]
        second_half = feedbacks[-2:]
        first_success = sum(1 for f in first_half if f.went_out) / max(len(first_half), 1)
        second_success = sum(1 for f in second_half if f.went_out) / max(len(second_half), 1)
        if second_success > first_success:
            return "recovering"

    # Resistant: some success but inconsistent
    if success_count >= 2:
        return "resistant"

    return "frozen"
```

## Risks / Trade-offs

**[R1] Cold start — new user has no behavioral state**
→ Mitigation: Default to `resistant` state with zero momentum. System behaves identically to current pipeline (no behavioral injection). State builds after 2+ feedback cycles.

**[R2] Behavioral state computation is simplistic (6 states)**
→ Accepted: This is intentional non-goals scope. Complex state machine is Phase B. 6 states are sufficient to prove causality works.

**[R3] Single behavioral state per user loses per-emotion nuance**
→ Accepted: At current scale, per-emotion data is too sparse. Single aggregate state is more reliable. Per-emotion profiles added in Phase B when data supports it.

**[R4] Motivation prompt injection may degrade prompt quality**
→ Mitigation: Behavioral context is injected as structured data, not free text. Prompt template explicitly instructs LLM to express understanding indirectly, not narrate data. Post-pipeline safety audit catches manipulation patterns.

**[R5] Late-bound scoring callable adds pipeline complexity**
→ Mitigation: Late-bound pattern is isolated to pipeline_adapter.py. Pipeline core logic unchanged. Scoring step 2.9 already handles None gracefully.
