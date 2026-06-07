## Context

The Go Now backend currently implements a behavioral runtime with:

- **BehaviorAggregator** (`services/behavior/`): Computes behavioral state (frozen/resistant/activated), momentum, resistance, fatigue from feedback outcomes
- **PolicyEngine**: Selects intervention policy via rule-based mapping (state + p_go_out → policy)
- **InterventionDial**: Calibrates intervention strength into execution parameters (empathy/action weights, recommendation count)
- **ScoringService**: Fixed-weight scoring (emotion_match 0.25, scenario_fit 0.20, behavioral_freshness 0.15, diversity_recovery 0.15, novelty_elasticity 0.10, context_relevance 0.10)
- **Behavior events**: visit, save, unsave, click_through, dwell, dismiss — persisted in `user_behavior_events`
- **Recommendation feedback**: Explicit/implicit feedback with aggregation (success rates, place_type_success)

What's missing: the system records behavior but doesn't extract longitudinal preference signals from it. The scoring weights are fixed. The intervention policies are static rules. The behavioral interpretation is limited to "went out / didn't go out."

**Constraints**: Architecture is frozen until Ignition (L4). This change extends existing services rather than restructuring them. No new external dependencies. No user-facing API changes.

## Goals / Non-Goals

**Goals:**
- Extract preference signals (environment affinity, decision style, recovery patterns, behavioral rhythm) from accumulated behavior events
- Implement signal decay so user preferences evolve rather than being permanent labels
- Interpret behavioral events as psychological signals (hesitation, recovery seeking, emotional anchoring)
- Make scoring weights preference-modulated (adaptive) while preserving backward compatibility
- Upgrade intervention selection to use preference signals for pacing and emotional timing
- Define governance boundaries for what the system may and may not learn

**Non-Goals:**
- Real-time ML model training (signals are computed deterministically from event history)
- User-facing preference profiles or settings (preferences are internal scoring signals only)
- Cross-user preference aggregation or collaborative filtering
- Personality type inference or psychological diagnosis
- Recommendation addiction detection (separate future concern)
- A/B testing infrastructure for preference features (experiment layer already exists)

## Decisions

### D1: Signal taxonomy is domain-fixed, not user-extensible

**Choice**: Define a closed set of ~22 signal keys across 4 categories (Environment Preference, Decision Style, Recovery Pattern, Behavioral Rhythm).

**Rationale**: Prevents runtime drift where the system starts tracking signals that weren't explicitly designed. A closed taxonomy is auditable and governable. Each signal key maps to a specific computation function — no free-form signal generation.

**Alternatives considered**:
- Open taxonomy with auto-discovered signals: rejected — too hard to govern, risks tracking unintended dimensions
- LLM-generated signal extraction: rejected — non-deterministic, not auditable at scale

### D2: Signal values are continuous (0.0-1.0), not categorical

**Choice**: All preference signals are normalized to 0.0-1.0 with confidence (0.0-1.0) and observation_count.

**Rationale**: Continuous values enable smooth scoring modulation. Categorical labels (e.g., "outdoor person") would lose nuance and create brittle thresholds. The value + confidence + observation_count triple gives the scoring engine enough information to weight signals appropriately.

### D3: Decay uses exponential half-life, not fixed TTL

**Choice**: Each signal has a configurable `decay_rate` (half-life in days). Default: 14 days for environment preferences, 21 days for behavioral rhythm, 30 days for decision style.

**Rationale**: Fixed TTL creates cliff effects (signal suddenly vanishes). Exponential decay smoothly reduces confidence over time, allowing signals to persist if reinforced. Decision style changes slowly (longer half-life); environment preferences shift faster (shorter).

**Alternatives considered**:
- Linear decay: rejected — less natural, creates harder cutoffs
- No decay (only count-based): rejected — stale signals from months ago would dominate

### D4: Behavioral interpretation is rule-based, not LLM

**Choice**: Interpretation maps are defined rules (e.g., "3+ saves of same place_type in 7 days → affinity signal +0.15").

**Rationale**: Deterministic, auditable, fast. LLM interpretation would be expensive at scale and non-deterministic for governance purposes. Rule maps can be versioned and tested.

### D5: Adaptive scoring extends ScoringService, does not replace it

**Choice**: Create `AdaptiveScoringService` that wraps `ScoringService`, adding preference_modulated weights. Falls back to fixed weights when insufficient preference data.

**Rationale**: Preserves backward compatibility. New users get fixed weights (current behavior). As preference signals accumulate, weights gradually shift. No sudden behavioral change on first preference extraction.

### D6: Signal extraction runs async, not inline with pipeline

**Choice**: Signal extraction runs as a post-session job (after feedback), not during the recommendation pipeline.

**Rationale**: Pipeline latency budget is tight. Signal extraction queries behavior history (potentially large). Running async avoids blocking the user-facing response. Signals are consumed by scoring on the next session, which is acceptable staleness (minutes to hours).

## Risks / Trade-offs

**[Risk] Cold-start preference drift** → With few observations, signals have low confidence. Mitigation: Scoring engine ignores signals below confidence threshold 0.3. Fixed weights used until confidence accumulates.

**[Risk] Over-personalization (filter bubble)** → Strong preferences may suppress diversity. Mitigation: diversity_recovery component in scoring is preserved and cannot be zeroed by preference modulation. Novelty elasticity gets a floor.

**[Risk] Signal staleness with infrequent users** → Users who open the app monthly may have heavily decayed signals. Mitigation: Recency-weighted observation count; signals below minimum observation_count (3) are not used for scoring modulation.

**[Risk] Interpretation misclassification** → Rule-based interpretation may misread behavior (e.g., saving a cafe for a friend looks like personal preference). Mitigation: Confidence increases slowly with observation count; single events have negligible weight.

**[Risk] Governance boundary violations** → Risk of signals drifting into personality inference territory. Mitigation: Signal taxonomy is closed; governance spec explicitly prohibits personality labels; signals are behavioral (what user does) not dispositional (what user is).
