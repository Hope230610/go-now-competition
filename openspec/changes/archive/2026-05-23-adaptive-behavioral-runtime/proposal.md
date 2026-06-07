## Why

The system currently records behavior events and derives behavioral state (frozen/resistant/activated), but does not extract longitudinal preference signals from those events. The existing `BehaviorAggregator` computes state from feedback outcomes (went_out/satisfaction) — it answers "what happened" but not "what does the user prefer." Without preference understanding, the scoring engine uses fixed weights and the intervention system uses static policy rules. This change introduces a preference learning runtime that lets the system adapt scoring and intervention strategies based on accumulated behavioral evidence, evolving the architecture from a recommendation engine into a behavioral runtime.

## What Changes

- **New `PreferenceSignalRuntime`**: Extracts preference signals (environment affinity, decision style, recovery patterns, behavioral rhythm) from behavior events, with confidence tracking, signal decay, and rolling behavioral windows
- **New `BehavioralInterpretationLayer`**: Derives behavioral meaning from raw events (e.g., repeated cafe saves → low-pressure recovery seeking, high dwell without visit → hesitation state)
- **New `AdaptiveScoringService`**: Extends `ScoringService` with preference-aware dimensions (preference_affinity, behavioral_alignment, recovery_compatibility, decision_friction) while preserving backward compatibility
- **New `AdaptiveInterventionRuntime`**: Upgrades `PolicyEngine` + `InterventionDial` with adaptive pacing, dynamic recommendation count, and emotional timing
- **Signal Governance Boundaries**: OpenSpec governance for what the system may and may not learn from behavior

## Capabilities

### New Capabilities
- `preference-signal-runtime`: Signal extraction, aggregation, decay, and preference profile computation from behavior events
- `behavioral-interpretation`: Behavioral meaning derivation — interpreting raw events as psychological signals (hesitation, recovery seeking, emotional anchoring)
- `adaptive-scoring`: Preference-aware scoring engine with fatigue-aware ranking and novelty elasticity adaptation
- `adaptive-intervention`: Dynamic intervention policies with adaptive pacing, emotional timing, and choice reduction
- `behavioral-governance`: Governance boundaries defining what the system may learn from behavior and explicit prohibitions on psychological profiling

### Modified Capabilities
- `minimal-scoring`: Scoring weights become preference-modulated (not fixed), adding preference_affinity and behavioral_alignment dimensions
- `user-behavior-events`: Behavior events become input to signal extraction pipeline; event_data schema expanded with interpretation metadata

## Impact

- **New services**: `backend/app/services/preferences/`, `backend/app/services/behavioral_interpretation/`, `backend/app/services/intervention/`
- **Modified services**: `ScoringService` gains preference-aware weight modulation; `PolicyEngine` gains adaptive policy selection
- **New models**: Preference signal persistence table (user_id, signal_key, value, confidence, observation_count, decay_rate, stability_score)
- **Modified models**: `BehaviorState` gains preference_signals, recovery_patterns, behavioral_rhythm fields
- **API changes**: None new — preference signals are consumed internally by scoring and intervention; no user-facing endpoints
- **Dependencies**: No new external dependencies
