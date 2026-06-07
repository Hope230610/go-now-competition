## Context

The Go Now behavioral runtime has a complete but disconnected architecture. The 11-stage circulation pipeline, longitudinal preference learning, adaptive scoring, and intervention policy engine all exist as tested individual components. However, two broken imports and missing None-safety guards prevent behavioral signals from flowing through the pipeline end-to-end. The result is that every session produces cold-start defaults regardless of user history.

Three specific failure points exist:
1. `stages/interpretation.py` imports `interpret_events` which doesn't exist in `interpreter.py` (the class method is `BehavioralInterpreter().interpret()`)
2. `ai_pipeline.py:618-619` performs arithmetic on `emotion_out.intensity` and `emotion_out.valence` which can be None after emotion fallback
3. `ai_pipeline.py:699-704` passes potentially None values to `intervention_dial.calibrate()` which crashes on comparison

These are the only barriers between a dead system and a functioning closed-loop behavioral runtime.

## Goals / Non-Goals

**Goals:**
- Fix all three runtime failure points so behavioral signals flow end-to-end
- Prove via replay test that recommendation output changes measurably over 7 simulated days of behavior
- Maintain all existing governance boundaries (no new prohibited dimensions, no identity locking)
- Keep all fixes minimal and localized — no architectural changes

**Non-Goals:**
- New recommendation architecture or AI capabilities
- New emotion taxonomy or analysis improvements
- Memory system redesign
- Observability dashboard or metrics wiring (P1 scope)
- Runtime simulator tooling
- Personalized learning expansion beyond existing longitudinal system

## Decisions

### Decision 1: Adapter function pattern for interpretation

**Choice**: Add a module-level `interpret_events()` function to `interpreter.py` that instantiates `BehavioralInterpreter` and delegates to `.interpret()`.

**Alternatives considered**:
- Change the import in `stages/interpretation.py` to use the class directly → Rejected: couples the stage layer to the interpreter's class interface. The stage layer should depend on a function contract, not a class.
- Use a factory pattern → Overkill for current scope. The adapter function is sufficient and can evolve into a factory if needed.

**Rationale**: The adapter establishes a clean runtime boundary. The stage layer imports a function signature, not a class. If the interpreter implementation changes (e.g., becomes async, adds dependencies), only the adapter changes.

### Decision 2: None-safety at call site, not just callee

**Choice**: Add None guards both in `ai_pipeline.py` (at the call sites for `estimate_probability` and `calibrate`) AND in `intervention_dial.py` (at function entry).

**Alternatives considered**:
- Guards only at call site → Rejected: leaves `calibrate()` fragile if called from other paths in the future.
- Guards only in callee → Rejected: the pipeline should not pass None into arithmetic regardless.

**Rationale**: Defense-in-depth. The pipeline normalizes before calling, and the dial function defends itself at entry. Either layer catches the problem.

### Decision 3: Default values for None normalization

**Choice**:
- `intensity`: `(emotion_out.intensity or 5) / 10.0` — neutral midpoint (5/10 = 0.5)
- `valence`: `emotion_out.valence or 0.0` — neutral valence
- `strength`: `policy.strength or 0.5` — moderate default

**Rationale**: All defaults represent the "neutral" state — the system behaves as if no emotional signal was detected, which is the correct degraded behavior. This matches the existing cold-start philosophy where missing data = neutral defaults.

### Decision 4: Replay test approach — deterministic simulation

**Choice**: Build a test that directly invokes pipeline functions with seeded data, simulating 7 days of sessions by calling `estimate_probability`, `select_policy`, `calibrate`, and verifying output drift.

**Alternatives considered**:
- Full integration test with DB + API endpoints → Too slow for unit test suite, fragile to external dependencies.
- Mock-based test → Defeats the purpose — we need to prove the actual computation chain works.

**Rationale**: Direct function invocation tests the exact computation chain without DB overhead. The test seeds behavior state, runs the pipeline's behavior control steps, and asserts output changes. This is fast, deterministic, and proves the system works.

## Risks / Trade-offs

**[Risk] Default values mask real problems** → Mitigation: All None-default paths are logged with `warning` level. The test asserts that defaults are only used when upstream data is genuinely partial, not as a bypass for missing computation.

**[Risk] Replay test may not catch all integration failures** → Mitigation: The test focuses on the behavior control chain (probability → policy → dial → scoring). Full pipeline integration is covered by existing `test_pipeline_integration.py`. The replay test adds the longitudinal dimension.

**[Risk] Adapter function adds indirection** → Mitigation: The function is 5 lines. The indirection buys a clean contract boundary between stage layer and interpreter implementation.

## Migration Plan

1. Apply all 4 fixes (interpreter adapter, two None guards, defense-in-depth)
2. Run existing test suite to confirm no regressions
3. Add replay test and verify it passes
4. No database migration needed — all changes are code-level
5. No API changes — no rollback needed

## Open Questions

None. All implementation decisions are resolved by the existing codebase patterns and the exploration phase analysis.
