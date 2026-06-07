# Runtime Causality Reconstruction

## Why

Go Now has a **pseudo-adaptive runtime**: the structural loop exists (feedback → scoring → rerank), but causality is broken. User behavior never mutates future recommendation generation.

Three verified fractures:

1. **ScoringService initialization is disconnected** — `get_success_rate("", "")` called before emotion/scenario analysis, always returns `None`, `history_boost` permanently 0.0
2. **PipelineContext is session-scoped** — no cross-session state, no user history, no trajectory. Every pipeline run starts from zero.
3. **Feedback writes to DB but nothing reads it for decisions** — `FeedbackService` persists `outcome_score`/`satisfaction`, but the data path back into the scoring engine passes through empty query parameters.

The system is amnesiac by design. Users will eventually notice recommendations don't adapt — this is an **AI trust collapse point**.

## What Changes

Phase A establishes **minimum viable runtime causality**: feedback actually influences future recommendations.

- **A1 — Fix Scoring Break**: Move ScoringService initialization after emotion+scenario resolution, pass real parameters to `get_success_rate()`
- **A2 — UserBehaviorState**: New cross-session entity tracking behavioral state, momentum, resistance, trajectory per user
- **A3 — Behavioral Aggregation Layer**: Convert InteractionLog events + feedback outcomes into state mutation signals
- **A4 — Pipeline Context Injection**: Load behavioral state before CognitiveResolver, inject trajectory into motivation prompt
- **A5 — State Update After Feedback**: Recompute behavioral state when feedback is submitted

## Capabilities

### New Capabilities
- `behavioral-state`: Cross-session behavioral state entity — tracks user's behavioral state, momentum, resistance, activation capacity, and trajectory history
- `behavior-aggregation`: Log-to-state aggregation — converts InteractionLog events + feedback outcomes into behavioral state mutations
- `state-aware-pipeline`: Pipeline reads cross-session behavioral state — context injection before CognitiveResolver, trajectory-aware motivation prompts

### Modified Capabilities
- `scoring-integration`: ScoringService now initialized with real emotion/scenario parameters post-analysis (fixes broken causality)
- `feedback-lifecycle`: Feedback submission triggers behavioral state recomputation (closes the causal loop)

## Impact

**Backend (4 new files, 5 modified files):**
- New: `models/behavior/user_behavior_state.py`, `services/behavior/behavior_aggregator.py`, `repositories/behavior_state.py`, `services/behavior/state_loader.py`
- Modified: `services/pipeline_adapter.py` (scoring fix + state injection), `spec/runtime/context.py` (+3 fields), `services/feedback_service.py` (+state update), `api/v1/sessions.py` (+user_id propagation), `spec/compiler/prompt_compiler.py` (motivation template extension)

**Database:** 1 Alembic migration (new `user_behavior_state` table)

**API:** No new endpoints. Existing `/analyze` response unchanged (behavioral context is internal). Additive internal state only.

**Dependencies:** No new external dependencies.

## Non-Goals

- Full state machine with complex transitions (Phase B territory)
- Recommendation schema redesign (two-layer model deferred)
- New AI models or LLM calls
- Frontend changes
- Observability dashboard (deferred to separate change)

## Key Invariant

> The system never optimizes for recommendation accuracy. It optimizes for behavioral state transition.

## Success Criteria

- **C1 — Causality**: Negative feedback on archetype A → next session reduces archetype A frequency
- **C2 — Continuity**: Session N motivation output references session N-1 behavioral pattern
- **C3 — Adaptation**: Repeated successful outcomes → lighter interventions over time
