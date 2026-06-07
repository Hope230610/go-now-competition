# Behavior Runtime Kernel

Orchestration layer for ActionSession lifecycle processing.

## Architecture

```
Route Handler (action.py)
  └─→ RuntimeAdapter
        ├─→ [kernel active] BehaviorRuntimeKernel.on_state_change()
        │     ├─→ SignalCollectionStage
        │     ├─→ RrsScoringStage
        │     ├─→ BehavioralClassificationStage
        │     └─→ OutcomeEvaluationStage
        └─→ [kernel inactive] inline fallback (existing code)
```

## Files

| File | Purpose |
|------|---------|
| `kernel.py` | `BehaviorRuntimeKernel` — stage registry, transition dispatch, event dispatch |
| `adapter.py` | `RuntimeAdapter` — bridge between route handlers and kernel |
| `behavioral_phase.py` | `BehavioralPhase` enum, `PhaseEngine` — overlay state machine |
| `events.py` | `RuntimeEvent` Pydantic model — typed event schema |
| `governance_gate.py` | `InterventionGate` — governance checkpoint for interventions |
| `stages/` | Pipeline stage adapters wrapping existing service modules |

## Stage Pipeline

Transitions map to ordered stage lists:

```
NAVIGATING → DEPARTED     : [signal_collection]
DEPARTED   → ARRIVED      : [signal_collection]
DEPARTED   → ABANDONED    : [signal_collection, rrs_scoring, behavioral_classification]
ARRIVED    → REFLECTED    : [signal_collection, rrs_scoring, behavioral_classification]
ARRIVED    → ABANDONED    : [signal_collection, rrs_scoring, behavioral_classification]
```

## BehavioralPhase

Overlay on ActionState (stored in `ActionSession.metadata_["behavioral_phase"]`):

```
EXPLORING → HESITATING    (2+ abandons in 7 days)
         → DISENGAGED    (30min timeout)
         → RECOVERING    (positive emotion delta after arrival)
HESITATING → REENTRY     (user returns)
DISENGAGED → REENTRY     (user returns)
```

Cooldown: 15 minutes between transitions (governance override bypasses).

## Feature Flag

Set `USE_RUNTIME_KERNEL=true` to enable kernel-driven orchestration.
Without it, `RuntimeAdapter` falls through to the existing inline pipeline.

## Integration Points

- `action.py` delegates to `RuntimeAdapter.handle_transition()`
- `GovernanceV2Enforcer` validates interventions via `InterventionGate`
- All existing service modules are unchanged — wrapped as stage adapters
