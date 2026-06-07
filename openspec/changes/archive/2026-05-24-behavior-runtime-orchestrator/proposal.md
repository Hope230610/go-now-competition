## Why

The system has built 12+ behavioral subsystems (interpretation, preference signals, recovery cycle, temporal intelligence, outcome learning, reality alignment, governance, observatory, adaptive scoring, adaptive intervention), but none are orchestrated into a continuous feedback loop. Behavior data is collected but not reliably propagated back into runtime adaptation. Each subsystem was designed as an independent service — there is no central coordination that sequences interpretation → signal extraction → longitudinal update → recovery modeling → temporal update → outcome evaluation → governance validation → adaptive refresh. The result: newly built modules sit dormant in the pipeline path without being invoked, and the runtime cannot close the behavioral feedback loop.

## What Changes

- Add a **Behavior Runtime Orchestrator** that owns the full behavioral circulation lifecycle: intake → interpretation → signal extraction → longitudinal memory update → recovery/temporal modeling → outcome evaluation → governance validation → adaptive refresh.
- Define **two execution tiers**: synchronous (pre-pipeline context loading) and asynchronous (post-event background circulation).
- Define **behavioral runtime state machine** with typed states (exploration, recovery, hesitation, overload, repetition risk, emotional drift, validation needed, intervention cooldown), transition rules, damping logic, and temporal decay.
- Integrate orchestration with the **async job architecture** — queue contract, idempotency, retry semantics, failure recovery, and eventual consistency guarantees.
- Wire **governance validation** as a mandatory orchestration stage with enforcement hooks, audit trail generation, and prohibited signal routing.
- Add **orchestration-level observability**: health metrics, loop detection, learning instability detection, contradiction tracking, runtime explainability via structlog trace IDs.
- Make the orchestrator the **single owner** of when and how behavioral subsystems are called, eliminating the current pattern where each spec independently says "enqueue async job" without a unified consumer.

## Capabilities

### New Capabilities
- `behavior-orchestrator`: Central behavioral circulation kernel — orchestration flow, execution lifecycle, state machine, async job architecture, refresh strategy, failure recovery
- `orchestration-observability`: Runtime health metrics, behavioral loop detection, learning instability detection, contradiction tracking, runtime explainability, structlog trace integration

### Modified Capabilities
- `preference-signal-runtime`: Extraction pipeline consumer is now owned by the orchestrator (previously orphaned "async job" references become concrete orchestrator contracts)
- `runtime-observatory`: Extends from read-only detection to include automated remediation triggers dispatched by the orchestrator
- `runtime-session`: Session lifecycle gains pre/post orchestration hooks for behavioral state loading and background circulation dispatch

## Impact

- **New services**: `backend/app/services/orchestration/` directory with orchestrator kernel, state machine, job scheduler, and refresh coordinator
- **Modified services**: `pipeline_adapter.py` gains orchestration hooks; `behavior_event_service.py` routes events through orchestrator intake; `longitudinal_integration.py` becomes an orchestrator-called subsystem rather than a standalone entry point
- **Modified specs**: 3 existing specs gain new requirements (see above)
- **New specs**: 2 new spec directories
- **Governance**: Orchestrator enforces prohibited dimension checks at signal extraction and adaptive refresh stages; all mutations are audit-logged with trace IDs
- **Dependencies**: No new external dependencies — pure Python orchestration over existing subsystems
- **API impact**: No new user-facing endpoints; `/runtime/health` and observability endpoints may surface new fields
