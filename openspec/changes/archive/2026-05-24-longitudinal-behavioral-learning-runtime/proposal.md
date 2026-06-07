## Why

The current runtime learns short-term preferences (what the user likes right now) but cannot model long-term emotional recovery patterns, behavioral rhythms, or whether recommendations actually improve outcomes over weeks/months. Without longitudinal intelligence, the system cannot answer: "What environments consistently help this user recover?" or "When should I back off?" This blocks the transition from adaptive recommendation engine to genuine behavioral assistance.

## What Changes

- **Recovery Cycle Engine**: Model emotional recovery duration, relapse intervals, recovery velocity, and stabilization windows across sessions. Track emotional trajectories, not just current state.
- **Multi-Timescale Preference Memory**: Separate session-level, short-term (7d), medium-term (30d), and long-term (90d+) preference signals. Each timescale decays independently. User identity remains mutable — no locking.
- **Temporal Intelligence Layer**: Learn time-of-day effects, weekday/weekend patterns, fatigue cycles, and seasonal behavioral shifts. Apply temporal weighting to all recommendation decisions.
- **Behavioral Outcome Runtime**: Evaluate "Did the recommendation help?" using emotional relief, recovery probability, reduced hesitation, and stabilization signals — not clicks. Support delayed outcome evaluation with uncertainty handling.
- **Governance v2**: Extended boundaries for longitudinal learning. Explicit prohibition list: no mental illness classification, no depression prediction, no vulnerability exploitation, no addictive optimization. Audit logging, explainability, deletion/decay guarantees.
- **Reality Alignment Layer**: Prevent self-reinforcing hallucinated learning through user correction signals, uncertainty scoring, confidence decay, and behavioral verification loops.

## Capabilities

### New Capabilities
- `recovery-cycle-runtime`: Emotional recovery cycle modeling — duration, velocity, relapse patterns, stabilization windows
- `longitudinal-learning`: Multi-timescale preference memory — session / short / medium / long-term signal evolution
- `temporal-intelligence`: Time-based behavioral pattern modeling — daily, weekly, seasonal rhythms
- `behavioral-outcome-learning`: Longitudinal outcome evaluation — emotional relief, recovery probability, sparse feedback
- `runtime-reality-alignment`: Reality calibration and hallucination prevention — correction signals, uncertainty, verification loops

### Modified Capabilities
- `behavioral-governance`: Extend governance boundaries for longitudinal learning scope — new prohibited dimensions, audit requirements, decay guarantees
- `preference-signal-runtime`: Multi-timescale signal support — separate decay rates per timescale, temporal weighting, contradiction handling

## Impact

- **New DB tables**: recovery_cycle_profiles, longitudinal_preference_states, temporal_behavior_profiles, outcome_evaluation_records, governance_audit_log (extended), reality_calibration_records
- **New services**: `recovery_cycle_engine/`, `longitudinal_preference_memory/`, `temporal_intelligence/`, `outcome_learning/`, `reality_alignment/`
- **Modified services**: `behavioral_governance/` (v2 boundaries), `preference_signal_runtime/` (multi-timescale), `adaptive_scoring/` (temporal weighting input), `adaptive_intervention/` (recovery-aware cooldown)
- **Governance**: Extended prohibited-signal list, mandatory audit trail for all longitudinal inferences, user-triggered decay/deletion guarantees, explainability requirements for temporal learning
- **APIs**: New observability endpoints for longitudinal profile inspection (admin), user-facing preference transparency (future)
- **Dependencies**: No new external dependencies — all learning is rule-based/EMA, no ML model serving
