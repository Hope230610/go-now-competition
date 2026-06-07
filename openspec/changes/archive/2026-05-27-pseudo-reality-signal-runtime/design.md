## Context

The Go Now behavioral runtime has three mature layers: Emotion Runtime (emotion recognition + scenario reasoning), Recommendation Engine (place matching + policy-gated output), and Policy Engine (9 policies with state-based selection + intervention dial calibration). A fourth layer — Reality Inference — exists as weekly aggregate calibration (`RealityCalibrator`) but operates too coarsely (30-session minimum, 7-day windows) to inform per-session decisions.

The core gap: the system knows what users do *inside the app* (clicks, saves, dismissals, reflections) but cannot infer whether users are *reconnecting with reality*. `ActionSession` tracks state transitions (NAVIGATING → DEPARTED → ARRIVED → REFLECTED) but treats the outcome as binary. `BehavioralCalibrationRecord` computes weekly comfort vs. activation scores but requires 30+ sessions. Between these two ends, there is no per-session mechanism to assess "is this person actually recovering?"

The user's design establishes a Pseudo-Reality Signal Layer: app-only behavioral signals that serve as proxies for real-world behavior, aggregated into a Reality Reconnection Score (RRS) that feeds back into intervention calibration.

## Goals / Non-Goals

**Goals:**
- Collect six categories of pseudo-reality signals from existing `UserBehaviorEvent` and `ActionSession` data
- Compute a per-session Reality Reconnection Score (RRS) as a weighted composite
- Define a 6-level behavioral recovery hierarchy that replaces binary outcome tracking
- Integrate RRS into the existing PolicyEngine → InterventionDial pipeline for per-session strength calibration
- Feed RRS into the weekly RealityCalibrationRecord as a per-session input signal
- Enforce governance constraints: no GPS, no surveillance feeling, RRS used only for intervention strength

**Non-Goals:**
- GPS-based location tracking or continuous movement monitoring (Phase B/C territory)
- Replacing the existing BehaviorAggregator or ProbabilityEstimator
- Changing the 9 existing intervention policies (RRS modulates *strength*, not policy selection)
- Building a user-facing "recovery score" display (RRS is internal only)
- Machine learning model for RRS weights (heuristic weights in Phase A, tunable later)
- Real-time streaming signal processing (batch computation at session lifecycle events)

## Decisions

### D1: Signal collection at session lifecycle boundaries, not continuous

**Decision**: Collect pseudo-reality signals at three trigger points — session creation, session state transition, and session closure (ARRIVED/ABANDONED/REFLECTED).

**Rationale**: Continuous signal collection would require frontend heartbeat or background timers, increasing complexity and battery drain. Session lifecycle events already produce `UserBehaviorEvent` records. By computing signal vectors at these natural boundaries, we get sufficient signal density without new frontend instrumentation beyond what `action-signals` already defines.

**Alternatives considered**:
- Frontend heartbeat every 30s during active sessions: rejected — too heavy for Phase A, adds battery cost, creates "monitoring" perception
- Periodic cron job (every 5 min): rejected — introduces latency between action and signal, complicates "real-time" inference claims

### D2: New `PseudoRealitySignal` table for raw signal vectors, separate from `UserBehaviorEvent`

**Decision**: Create a new `pseudo_reality_signals` table storing computed signal vectors per action session, with categories (activation, abandonment, reality_contact, hesitation, reflection, trajectory) and composite scores.

**Rationale**: `UserBehaviorEvent` stores atomic events (one row per event). Pseudo-reality signals are *derived* — they require aggregation across multiple events within a session window. Storing them separately preserves the atomic event log while providing a queryable signal layer. The table is append-only with session FK, enabling both per-session scoring and longitudinal aggregation.

**Alternatives considered**:
- Add columns to `ActionSession`: rejected — mixes raw session state with derived inference, violates single-responsibility
- Compute on-the-fly without persistence: rejected — RRS needs historical signal vectors for trajectory computation; re-computing from raw events is expensive

### D3: RRS as pure function with configurable weights

**Decision**: `RRSScorer` is a pure computation service — takes a `PseudoRealitySignal` vector + context, returns `RealityReconnectionScore`. Weights are constants in Phase A (0.25/0.20/0.20/0.20/0.15), designed to be replaced by learned weights later.

**Rationale**: Pure function enables unit testing without DB, matches existing pattern (BehaviorAggregator, ProbabilityEstimator are pure computation). Configurable weights allow tuning without code changes. The interface is designed so that when ML models are ready, they replace the weight computation internals without changing the caller.

**Alternatives considered**:
- Rule-based threshold scoring (if-then-else): rejected — doesn't produce continuous 0-1 scores needed for InterventionDial
- LLM-based inference: rejected — violates the no-LLM-call constraint on orchestration logic, too slow for per-session scoring

### D4: Behavioral levels derived from RRS + trajectory, not standalone

**Decision**: The 6-level recovery hierarchy (Frozen → Cognitive Release → Action Triggered → Reality Exposure → Stable Contact → Recovered) is classified by combining current RRS with trajectory direction. Level transitions are tracked in `PseudoRealitySignal.metadata_` with timestamp.

**Rationale**: A single RRS snapshot cannot determine recovery level — a user at RRS 0.3 could be declining from 0.5 (Level 4 → 3) or improving from 0.1 (Level 1 → 2). Trajectory direction resolves this ambiguity. Storing level in signal metadata avoids a new table while making level available for policy queries.

**Alternatives considered**:
- Separate `BehavioralRecoveryLevel` table: considered but deferred — adds a table for a derived value; if query patterns demand it in Phase B, extract then
- Level from RRS thresholds alone: rejected — ignores trajectory, misclassifies declining users as stable

### D5: Modify existing models minimally — extend, don't replace

**Decision**: Add `behavioral_level` (nullable integer 0-5) to `ActionOutcomeRecord`. Add RRS as a field in the weekly `BehavioralCalibrationRecord.metadata_`. Do NOT modify `ActionSession` state machine or `UserBehaviorState` columns.

**Rationale**: `ActionOutcomeRecord` is the natural home for behavioral level — it already tracks completion_level per session. `BehavioralCalibrationRecord` already computes weekly scores; RRS as a metadata input enriches without changing schema. Modifying `ActionSession` or `UserBehaviorState` would cascade changes across the orchestrator, aggregator, and reentry engine — disproportionate impact for Phase A.

**Alternatives considered**:
- Add behavioral_level to `UserBehaviorState`: rejected — that table is cross-session aggregate; behavioral level is per-session
- Replace completion_level with behavioral_level: rejected — completion_level is binary事实 (did they arrive?), behavioral_level is inference (are they recovering?)

### D6: RRS feeds into InterventionDial strength, NOT PolicyEngine policy selection

**Decision**: RRS modulates the *strength* of the selected intervention (via InterventionDial), not the *choice* of which policy to apply (PolicyEngine). Higher RRS → slightly stronger action prompts. Lower RRS → shift toward empathy.

**Rationale**: Policy selection is already well-calibrated via behavior state + probability. Injecting RRS into policy selection would create double-counting (RRS correlates with momentum which already influences policy). Strength modulation is a cleaner integration point — it adjusts intensity without changing the fundamental intervention approach.

**Alternatives considered**:
- RRS as a new input to PolicyEngine: rejected — risk of over-correction, PolicyEngine already has 4 priority layers
- RRS as override for experiment system: rejected — RRS is signal, not experiment variable

## Risks / Trade-offs

**[Risk] Signal quality degradation from proxy inference** → App-level signals are inherently noisy. "App background duration during navigation" could mean the user is navigating, or could mean they switched to another app. **Mitigation**: Confidence levels on raw signals (explicit/inferred/low, matching action-signals pattern). RRS confidence field reflects signal quality. PolicyEngine ignores RRS when confidence < 0.3.

**[Risk] Over-indexing on app engagement as reality proxy** → Users who are anxious about the app itself (checking notifications, worrying about the system) might show high engagement without real-world action. **Mitigation**: Abandonment penalty component (0.20 weight) specifically penalizes high-engagement-no-follow-through patterns. Reality contact proxy uses *absence* signals (app backgrounding) as positive indicators.

**[Risk] Behavioral level misclassification** → A user at Level 4 (Stable Contact) who has one bad day might be downgraded to Level 2, causing the system to become overly cautious. **Mitigation**: Level transitions require 2+ consecutive sessions at the new level. Downgrade is slower than upgrade (asymmetric hysteresis).

**[Trade-off] New tables vs. computation-on-demand** → We chose persistence (new tables) over re-computing from raw events. This adds schema complexity but ensures query performance and historical availability for trajectory analysis.

**[Trade-off] Heuristic weights vs. learned weights** → Phase A uses hand-tuned weights (0.25/0.20/0.20/0.20/0.15). These will be suboptimal but observable. Phase B can replace with logistic regression once sufficient outcome data exists. The pure-function interface makes this swap transparent.
