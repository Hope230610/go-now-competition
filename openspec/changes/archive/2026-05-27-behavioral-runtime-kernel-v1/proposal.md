## Why

The behavioral layer has grown to 15+ service modules and 66 specs, but orchestration remains route-handler scripting. `action.py` manually chains signal collection → RRS scoring → classification inline, with no runtime continuity, no event bus, and no state machine. The `behavior-orchestrator` spec defines a CirculationJob 11-stage pipeline, but zero runtime code implements it. The gap between spec ambition and code reality is the system's biggest risk: more modules won't help until there's a kernel that ties them together.

## What Changes

- Introduce `BehaviorRuntimeKernel` — a stateful runtime layer centered on `ActionSession` lifecycle, replacing route-script orchestration
- Implement `ActionSession` FSM with explicit states (NAVIGATING → DEPARTED → ARRIVED/ABANDONED → REFLECTED) plus behavioral overlay states (HESITATION, REENTRY, DISENGAGED)
- Create a unified event dispatch system that routes behavioral events through the signal pipeline without manual chaining in route handlers
- Inject governance enforcement at the InterventionDecision stage (not at every step)
- Migrate `action.py` signal pipeline logic into runtime-owned stage execution
- Integrate `intervention_scheduler` as a coordinated background runtime worker instead of a detached asyncio task

## Capabilities

### New Capabilities
- `behavioral-runtime-kernel`: Core runtime orchestration — state machine, event dispatch, stage pipeline execution, governance injection point
- `action-session-state-machine`: Extended FSM for ActionSession with behavioral overlay states, transition guards, cooldown semantics
- `runtime-event-dispatch`: Unified event schema and dispatch model replacing manual service chaining in route handlers

### Modified Capabilities
- `behavior-orchestrator`: Delta spec to align the existing CirculationJob design with the actual kernel implementation scope (v1 focuses on action lifecycle subset of the full 11-stage pipeline)
- `event-backbone`: Delta spec to extend event taxonomy with behavioral overlay events (hesitation_detected, reentry_prompted, disengagement_signal)

## Impact

- **Code**: `backend/app/api/v1/action.py` (route handler slimmed), new `backend/app/services/behavior/runtime/` module
- **Models**: `ActionSession` model gains `runtime_state` overlay field (additive migration, non-breaking)
- **Existing services**: All 15 behavioral service modules remain unchanged — they become pipeline stage callables, not refactored internals
- **Governance**: `governance_v2_enforcer` gets a single integration point at intervention decision time
- **API**: No breaking changes — existing endpoints continue to work, runtime is an internal refactor

### Governance Impact Analysis

The runtime kernel introduces a new enforcement surface: the InterventionDecision checkpoint. This checkpoint gates all intervention actions through `GovernanceV2Enforcer.validate_creation()` before any user-facing intervention is dispatched. Existing governance invariants (no LLM in orchestration, bounded adaptive state, audit trail) are preserved. The `runtime_boundary.md` governance doc may need a delta to acknowledge the runtime module as a new system boundary.
