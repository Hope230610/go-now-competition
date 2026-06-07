## Why

Go Now has built a complete behavioral runtime — longitudinal memory, adaptive scoring, intervention policy engine, anti-loop freshness, and an 11-stage circulation pipeline. But the runtime is dead on arrival. Two broken imports and missing None guards prevent behavior signals from reaching the recommendation engine. Every session produces identical cold-start recommendations regardless of user history. The system must prove it can adapt across sessions before any further feature work.

## What Changes

- **FIX 1**: Add `interpret_events()` adapter function to `behavioral_interpretation/interpreter.py` — the orchestration stage imports a function that doesn't exist, causing the interpretation stage to always degrade
- **FIX 2**: Add None-safety guards in `ai_pipeline.py` before `emotion_out.intensity` and `emotion_out.valence` arithmetic — partial emotion analysis causes `behavior_probability` to crash
- **FIX 3**: Add None-safety guards in `ai_pipeline.py` before calling `intervention_dial.calibrate()` — same root cause crashes the intervention calibration
- **FIX 4**: Add defense-in-depth defaults in `intervention_dial.py` — safe parameter defaults at function entry so upstream failures don't propagate
- **Replay Test**: New integration test simulating 7 days of user behavior to prove recommendation adaptation is real

## Capabilities

### Modified Capabilities
- `behavioral-interpretation`: Add module-level adapter function so orchestration stages can import without knowing interpreter class internals
- `runtime-session`: Add None-safety to behavior control steps (probability estimation + intervention dial) so pipeline survives partial emotion inference
- `longitudinal-learning`: Add replay validation proving the closed-loop produces measurable recommendation drift over multi-session interaction

### New Capabilities
- `runtime-activation-validation`: End-to-end replay test that seeds a user through 7 simulated days and asserts behavioral adaptation in policy, scoring, and recommendation output

## Impact

**Files modified**: `backend/app/services/behavioral_interpretation/interpreter.py`, `backend/app/spec/runtime/ai_pipeline.py`, `backend/app/services/behavior/intervention_dial.py`

**Files added**: `backend/tests/test_runtime_activation_replay.py`

**APIs**: No changes. All fixes are internal to the pipeline execution path.

**Governance**: No governance boundary changes. All fixes maintain existing permitted/prohibited dimension enforcement. The interpretation adapter stays within the existing behavioral interpretation governance scope (pattern description, not clinical diagnosis).
