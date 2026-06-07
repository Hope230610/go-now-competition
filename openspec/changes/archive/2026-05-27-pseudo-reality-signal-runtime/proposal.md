## Why

The behavioral runtime can track app-internal events (navigation clicks, dismissals, reflections) and compute aggregate states (momentum, resistance, fatigue), but it cannot infer whether the user is genuinely reconnecting with reality or merely performing app-level engagement. This gap means the system operates as a sophisticated recommendation engine rather than a true behavior-change intelligence layer. Reality Calibration exists but relies on weekly aggregate scoring with a 30-session minimum — too coarse and too slow to drive per-session intervention decisions. We need a per-session, app-only signal layer that answers: "Is this user moving from emotional stagnation toward real-world recovery?"

## What Changes

- **New**: Pseudo-Reality Signal Layer — collects six categories of app-only behavioral signals (action initiation, abandonment, reality contact proxy, hesitation structure, reflection quality, behavioral trajectory) without GPS or persistent location tracking
- **New**: Reality Reconnection Score (RRS) — a weighted composite score (Activation 0.25, Reality Contact 0.20, Abandonment Penalty 0.20, Reflection Stability 0.20, Trajectory 0.15) computed per action session
- **New**: Behavioral Recovery Level model — replaces binary went_out/did_not_go with 6 levels (Frozen → Cognitive Release → Action Triggered → Reality Exposure → Stable Contact → Recovered)
- **New**: Reality Tolerance Index (RTI) — measures user's capacity to sustain reality contact without emotional collapse
- **Modified**: Reality Calibration weekly pipeline gains RRS as a per-session input signal, enabling faster divergence detection
- **Modified**: Outcome Evaluation incorporates behavioral level transitions as a first-class outcome dimension alongside emotion delta

## Capabilities

### New Capabilities
- `pseudo-reality-signals`: Defines the six signal categories collected from app-only behavioral events, their aggregation rules, and the governance constraints (anti-surveillance, low-pressure, non-coercion)
- `reality-reconnection-scoring`: Defines RRS and RTI computation, scoring weights, confidence thresholds, and integration with intervention strength calibration
- `behavioral-recovery-levels`: Defines the 6-level recovery hierarchy, level transition rules, and how level state feeds into policy engine decisions

### Modified Capabilities
- `runtime-reality-alignment`: RRS becomes a per-session input to weekly calibration, replacing pure outcome-based divergence detection
- `behavioral-outcome-learning`: Behavioral level transitions added as outcome dimension; completion_level expanded from 0-3 to incorporate pseudo-reality signals

## Impact

- **Models**: New `PseudoRealitySignal` event table for raw signal collection; new `RealityReconnectionScore` table for per-session scoring; `ActionOutcomeRecord.completion_level` enum extended
- **Services**: New `PseudoRealityCollector`, `RRSScorer`, `BehavioralLevelClassifier` services
- **Pipeline**: RRS integrated into `InterventionDial` strength calibration and `PolicyEngine` state classification
- **Governance**: New governance dimensions for pseudo-reality signals; `GovernanceV2Enforcer` permitted dimensions updated
- **No external dependencies**: All signals derived from existing `UserBehaviorEvent` and `ActionSession` data — zero GPS, zero new device permissions
