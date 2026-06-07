## 1. Runtime Kernel Foundation

- [x] 1.1 Create `backend/app/services/behavior/runtime/__init__.py` and `kernel.py` with `BehaviorRuntimeKernel` class skeleton — stage registry, `on_state_change()` entry point, structlog integration. Governance impact: introduces new system boundary per runtime_boundary.md; no governance rules violated.

- [x] 1.2 Implement `RuntimeStage` protocol and `StageContext` Pydantic model — stage callable interface, context dict with typed keys (`action_session_id`, `user_id`, `signal_vector`, `rrs_result`, `behavioral_level`). Governance impact: none — pure data contract.

- [x] 1.3 Implement stage resolution logic — map `(old_state, new_state)` tuples to ordered stage lists. Pre-register existing stages: signal_collection, rrs_scoring, behavioral_classification. Governance impact: none — routing logic only.

- [x] 1.4 Write unit tests for kernel initialization, stage resolution, and context passing. Governance impact: tests verify no LLM calls are made by kernel stages (spec requirement).

## 2. Stage Adapters

- [x] 2.1 Create `runtime/stages/signal_collection.py` — adapter wrapping `pseudo_reality_collector.collect_on_transition()` and `compute_signal_vector()` into a RuntimeStage. Writes `signal_vector` to context. Governance impact: preserves existing signal collection behavior, no new governance surface.

- [x] 2.2 Create `runtime/stages/rrs_scoring.py` — adapter wrapping `rrs_scorer.compute_rti()`, `compute_rrs()`, `persist_rrs()` into a RuntimeStage. Reads `signal_vector` from context, writes `rrs_result`. Governance impact: none.

- [x] 2.3 Create `runtime/stages/behavioral_classification.py` — adapter wrapping `behavioral_level_classifier.classify_level()`, `persist_level()` into a RuntimeStage. Reads `rrs_result` from context. Governance impact: none.

- [x] 2.4 Create `runtime/stages/outcome_evaluation.py` — adapter wrapping `outcome_evaluator` functions into a RuntimeStage. Governance impact: outcome evaluation feeds governance reward pipeline; ensure audit records are written.

- [x] 2.5 Write integration tests: simulate ActionSession transitions through kernel and verify all stages execute in order with correct context passing. Governance impact: tests verify governance gate is not bypassed.

## 3. BehavioralPhase State Machine

- [x] 3.1 Create `runtime/behavioral_phase.py` — `BehavioralPhase` enum (EXPLORING, HESITATING, REENTRY, DISENGAGED, RECOVERING), `PhaseTransitionRule` dataclass with trigger conditions and guard functions. Governance impact: none — enum and rule definitions only.

- [x] 3.2 Implement phase transition engine — `PhaseEngine.evaluate(session, user_history)` that checks transition rules against session metadata and recent ActionSession history. Returns target phase or None. Governance impact: phase transitions may trigger interventions; governance gate applies at intervention time, not at phase evaluation.

- [x] 3.3 Implement cooldown guard — 15-minute minimum between phase transitions, with governance override bypass. Store `last_phase_transition_at` in `metadata_`. Governance impact: governance override bypass must be audited.

- [x] 3.4 Implement phase history persistence — append `{from_phase, to_phase, trigger_reason, timestamp}` to `metadata_["phase_history"]` on every transition. Governance impact: phase history is part of the audit trail.

- [x] 3.5 Implement `get_current_phase(user_id)` query — reads most recent non-terminal ActionSession metadata. Returns EXPLORING if no active session. Governance impact: none — read-only query.

- [x] 3.6 Write unit tests for all phase transition rules, cooldown enforcement, governance override bypass, and history persistence. Governance impact: tests verify cooldown and audit requirements.

## 4. Runtime Event System

- [x] 4.1 Create `runtime/events.py` — `RuntimeEvent` Pydantic model with event_type, user_id, action_session_id, emotion_session_id, payload, timestamp, source. Governance impact: event schema is part of observability governance.

- [x] 4.2 Implement `kernel.dispatch(event: RuntimeEvent)` — resolve handler by event_type, execute via `asyncio.create_task()` for non-blocking dispatch. Log unhandled events. Governance impact: event dispatch failures must be logged per observability governance.

- [x] 4.3 Register default event handlers — `hesitation_detected` (update BehavioralPhase), `reentry_prompted` (log + update phase), `disengagement_signal` (update phase), `recovery_signal` (update phase). Governance impact: handlers that trigger interventions must pass through governance gate.

- [x] 4.4 Write unit tests for event dispatch, non-blocking behavior, handler resolution, and unhandled event logging. Governance impact: tests verify observability requirements.

## 5. Governance Integration

- [x] 5.1 Create `runtime/governance_gate.py` — `InterventionGate` class with `check(intervention_type, session, context)` that calls `GovernanceV2Enforcer.validate_creation()` before any intervention dispatch. Governance impact: this IS the governance integration point — all interventions must pass through this gate.

- [x] 5.2 Wire `InterventionGate` into kernel — kernel SHALL call the gate before dispatching any intervention (reentry prompt, scheduler notification). If gate rejects, intervention is suppressed and logged. Governance impact: ensures no ungoverned interventions reach users.

- [x] 5.3 Write tests verifying governance gate blocks prohibited interventions and allows permitted ones. Governance impact: tests are the governance compliance verification.

## 6. Kernel Integration with Existing Code

- [x] 6.1 Create `runtime/adapter.py` — `RuntimeAdapter` that wraps the kernel and provides `handle_transition(session, target_state, db)` for use by route handlers. Falls through to existing inline logic if kernel is not initialized. Governance impact: adapter preserves existing behavior as fallback.

- [x] 6.2 Wire `RuntimeAdapter` into `action.py` `update_action_state()` — after `action_repo.transition_state()`, call `adapter.handle_transition()`. Keep existing inline signal pipeline as fallback behind a feature flag (`USE_RUNTIME_KERNEL`). Governance impact: feature flag must not disable governance checks.

- [x] 6.3 Wire `RuntimeAdapter` into `action.py` `submit_reflection()` — same pattern as 6.2. Governance impact: same as 6.2.

- [x] 6.4 Write integration tests: run full action lifecycle (create → depart → arrive → reflect) through the adapter with kernel enabled, verify identical behavior to inline pipeline. Governance impact: tests verify governance parity between old and new code paths.

## 7. Observability and Documentation

- [x] 7.1 Add structlog events for all kernel lifecycle points: `kernel.initialized`, `kernel.transition.dispatched`, `kernel.stage.executed`, `kernel.stage.failed`, `kernel.phase.changed`, `kernel.event.dispatched`, `kernel.gate.checked`. Governance impact: observability per observability_governance.md.

- [x] 7.2 Create `backend/app/services/behavior/runtime/README.md` documenting the kernel architecture, stage registration, event system, and integration points. Governance impact: documents the new system boundary for runtime_boundary.md compliance.
