## Context

The Go Now behavioral layer has accumulated 15 service modules and 66 specs over rapid development. The `behavior-orchestrator` spec defines a CirculationJob 11-stage pipeline and the `event-backbone` spec defines event taxonomy, but the actual code in `action.py` manually chains service calls inline:

```python
# Current: route handler is the orchestrator
signal_vector = await compute_signal_vector(action_session.id, db)
rti = await compute_rti(action_session.user_id, db)
rrs_result = compute_rrs(signal_vector, rti=rti)
await persist_rrs(...)
level = await classify_level(...)
await persist_level(...)
```

The `intervention_scheduler` runs as a detached background task with no coordination. There is no state machine, no event bus, no unified pipeline. Each new behavioral feature requires hand-wiring in route handlers.

**Current ActionSession states**: NAVIGATING → DEPARTED → ARRIVED/ABANDONED → REFLECTED (5 states, defined in `action_session.py` ACTION_STATE_TRANSITIONS).

**Existing relevant specs**: `behavior-orchestrator` (CirculationJob), `event-backbone` (14 event types), `runtime-state-semantics` (6 system states), `governance-async-orchestration` (governance reward stage).

## Goals / Non-Goals

**Goals:**
- Extract orchestration logic from route handlers into a runtime kernel
- Introduce a behavioral overlay state machine on top of existing ActionSession lifecycle
- Create an event dispatch mechanism that triggers pipeline stages automatically
- Provide a single governance injection point for intervention decisions
- Maintain full backward compatibility with existing API endpoints

**Non-Goals:**
- Implementing the full 11-stage CirculationJob pipeline (that's a future change)
- Refactoring existing service module internals (they work fine as pure functions)
- Adding new AI/LLM capabilities
- Multi-user or multi-tenant runtime isolation
- Real-time WebSocket event streaming

## Decisions

### D1: Runtime as a thin orchestration layer, not a framework

**Decision**: The kernel is a single `BehaviorRuntimeKernel` class that owns stage sequencing and event dispatch. It does NOT define a DSL, plugin system, or abstract stage interface.

**Rationale**: The existing modules are already well-factored pure functions. The problem is sequencing, not abstraction. A framework would add complexity without solving the actual gap.

**Alternative considered**: Abstract stage interface with plugin registration. Rejected — over-engineering for 15 modules that already have clean boundaries.

### D2: Two-layer state model

**Decision**: Keep existing `ActionState` enum (NAVIGATING/DEPARTED/ARRIVED/ABANDONED/REFLECTED) unchanged. Add a parallel `BehavioralPhase` overlay (EXPLORING/HESITATING/REENTRY/DISENGAGED/RECOVERING) stored in `ActionSession.metadata_` initially, migrated to a dedicated column later.

```
ActionState (lifecycle):     NAVIGATING → DEPARTED → ARRIVED → REFLECTED
                              ↓                       ↓
                           ABANDONED              ABANDONED

BehavioralPhase (overlay):   EXPLORING → HESITATING → DISENGAGED
                              ↓              ↓
                           REENTRY       RECOVERING
```

**Rationale**: `ActionState` is already used in production endpoints and has valid transitions defined. Changing it would be a breaking change. The overlay captures behavioral semantics (is the user hesitating? disengaging?) without touching the lifecycle model.

**Alternative considered**: Extending ActionState enum with behavioral states. Rejected — conflates lifecycle events with behavioral interpretation, violates existing transition guards.

### D3: Event dispatch via post-transition hooks, not a message bus

**Decision**: Use synchronous post-transition hooks on `ActionSession` state changes. The kernel registers a `on_state_change(session, old_state, new_state)` callback that triggers the appropriate pipeline stages.

```python
class BehaviorRuntimeKernel:
    async def on_state_change(self, session, old_state, new_state, db):
        stages = self._resolve_stages(old_state, new_state)
        for stage in stages:
            await stage.execute(session, db)
```

**Rationale**: In-process synchronous hooks are simpler, debuggable, and sufficient for the current scale. A message bus (Redis Streams, etc.) adds operational complexity for no current benefit.

**Alternative considered**: Redis Streams event bus. Rejected — premature for a single-process FastAPI app. Can be introduced later if needed.

### D4: Governance injection at intervention decision only

**Decision**: Governance checks run at exactly one point: before any intervention (notification, reentry prompt, scheduler action) is dispatched to the user. NOT at signal collection, scoring, or classification stages.

```
Signal Collection → Scoring → Classification → [GOVERNANCE GATE] → Intervention Dispatch
```

**Rationale**: Governance exists to prevent harmful interventions. Signals and scores are internal computations — governing them adds latency and complexity with no safety benefit. The existing `governance_v2_enforcer.validate_creation()` is already designed for this pattern.

**Alternative considered**: Governance at every pipeline stage. Rejected — the `behavior-orchestrator` spec's 11-stage pipeline has governance as stage 10 (second-to-last), which confirms this design.

### D5: Incremental migration via adapter pattern

**Decision**: Create a `RuntimeAdapter` that wraps the existing route handler logic. The adapter calls the kernel for new code paths while falling through to existing inline logic for un-migrated paths.

```python
# Phase 1: adapter wraps existing logic
class RuntimeAdapter:
    async def handle_transition(self, session, target_state, db):
        # New: kernel-driven
        await self.kernel.transition(session, target_state, db)
        # Existing inline logic moves into kernel stage functions

# Phase 2: route handler becomes thin
@router.patch("/action/{id}")
async def update_action_state(...):
    await adapter.handle_transition(action_session, target_state, db)
    return _to_response(action_session)
```

**Rationale**: The system is live. Big-bang rewrites create integration risk. The adapter lets us migrate one transition at a time while keeping the API contract unchanged.

### D6: Module classification for runtime integration

| Module | Role in Runtime | Integration Method |
|--------|----------------|-------------------|
| `pseudo_reality_collector` | Pipeline stage (signal extraction) | Called by kernel on transition |
| `rrs_scorer` | Pipeline stage (scoring) | Called by kernel at session closure |
| `behavioral_level_classifier` | Pipeline stage (classification) | Called by kernel at session closure |
| `outcome_evaluator` | Pipeline stage (evaluation) | Called by kernel at session closure |
| `reality_calibrator` | Background runtime worker | Scheduled independently, reads kernel state |
| `intervention_scheduler` | Background runtime worker | Coordinated by kernel via shared session state |
| `reentry_engine` | Query service | Called by API routes, reads kernel state |
| `policy_engine` | Decision support | Called at intervention decision time |
| `intervention_dial` | Decision support | Called at intervention decision time |
| `governance_v2_enforcer` | Governance gate | Called at intervention decision checkpoint |
| `behavior_aggregator` | Scoring component | Called by kernel for state computation |
| `state_loader` | Context provider | Called by kernel before pipeline execution |
| `probability_estimator` | Scoring component | Called by kernel at classification time |
| `action_intervention` | Decision support | Called by intervention_scheduler |
| `policy_registry` | Static data | Referenced by policy_engine, intervention_dial |

## Risks / Trade-offs

**[Risk] Migration churn in action.py** → Mitigate with adapter pattern (D5). Each migration is a single transition handler, testable in isolation. Existing tests cover the current behavior.

**[Risk] BehavioralPhase overlay adds cognitive complexity** → Mitigate by keeping the overlay optional and metadata-backed initially. If it proves unnecessary, removing it is a no-op (no schema change needed).

**[Risk] Kernel becomes a god object** → Mitigate by keeping the kernel thin: it resolves stages and dispatches. Computation stays in existing modules. The kernel has no business logic of its own.

**[Risk] Synchronous hooks block the API response** → Mitigate by marking signal collection and scoring as non-blocking (fire-and-forget with exception swallowing, matching the current pattern in action.py). Only state transition and outcome evaluation are synchronous.

**[Risk] Architecture freeze violation** → The runtime kernel is an internal refactor, not a new capability. It does not change the AI pipeline, recommendation behavior, or user-facing output. It restructures how existing modules are called. Governance impact is limited to adding one enforcement checkpoint.

## Migration Plan

**Phase 1 — Kernel skeleton** (this change):
1. Create `backend/app/services/behavior/runtime/` module
2. Implement `BehaviorRuntimeKernel` with stage resolution
3. Implement `BehavioralPhase` overlay state machine
4. Implement post-transition hook dispatch
5. Add governance checkpoint at intervention decision
6. Write tests for kernel lifecycle

**Phase 2 — Route migration** (future change):
1. Wrap `action.py` handlers with `RuntimeAdapter`
2. Move inline signal pipeline into kernel stages
3. Slim route handlers to pure HTTP concerns

**Phase 3 — Scheduler coordination** (future change):
1. `intervention_scheduler` reads `BehavioralPhase` for smarter timing
2. Kernel coordinates scheduler start/stop based on session state

**Rollback**: Phase 1 adds new code without modifying existing files. Rollback = delete the `runtime/` directory.

## Open Questions

1. Should `BehavioralPhase` live in `metadata_` initially or go straight to a dedicated column? (Leaning toward metadata_ for zero-migration, then promoted in Phase 2)
2. Should the kernel own the `intervention_scheduler` lifecycle, or should they remain loosely coupled via shared session state?
3. How should the kernel handle concurrent transitions on the same ActionSession? (Optimistic locking via version column? Last-write-wins?)
