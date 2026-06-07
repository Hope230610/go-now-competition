## 1. Signal Taxonomy & Data Model

- [x] 1.1 Define signal taxonomy constants in `backend/app/services/preferences/signal_registry.py` — all 20 signal keys across 4 categories (Environment Preference, Decision Style, Recovery Pattern, Behavioral Rhythm). Governance: taxonomy is the binding constraint on what the system may learn.
- [x] 1.2 Create `PreferenceSignal` SQLAlchemy model in `backend/app/models/preferences/` with fields: user_id, signal_key, value (Float 0.0-1.0), confidence (Float 0.0-1.0), observation_count (Integer), last_updated_at (DateTime), decay_rate (Float), derived_from (JSONB list of event IDs), stability_score (Float). Governance: signal schema enforces bounded, auditable signal representation.
- [x] 1.3 Create Pydantic schemas in `backend/app/services/preferences/schemas.py` — `PreferenceSignalRead`, `PreferenceSignalWrite`, `PreferenceProfile`. Governance: schemas enforce value bounds (0.0-1.0) at validation layer.
- [x] 1.4 Create Alembic migration `011_preference_signals.py` for the `preference_signals` table. Governance: migration is additive, no destructive changes to existing tables.

## 2. Signal Extraction Engine

- [x] 2.1 Implement `SignalExtractor` in `backend/app/services/preferences/signal_extractor.py` — rule-based extraction from `UserBehaviorEvent` records. Maps event patterns to signal keys with defined weights (save = 1.5x vs visit). Governance: extraction is deterministic, only produces signals from the closed taxonomy.
- [x] 2.2 Implement environment affinity extraction — derives `indoor_affinity`, `outdoor_affinity`, `quiet_space_affinity`, `social_space_affinity`, `night_space_affinity`, `nature_affinity` from visit/save/dismiss events with place_type mapping. Governance: these are behavioral observations, not personality labels.
- [x] 2.3 Implement decision style extraction — derives `exploration_tendency`, `routine_dependence`, `novelty_tolerance`, `choice_overload_sensitivity`, `hesitation_tendency` from visit diversity, revisit patterns, dwell-vs-action ratios. Governance: these measure behavioral tendencies, not cognitive traits.
- [x] 2.4 Implement recovery pattern extraction — derives `walking_recovery`, `coffee_recovery`, `solitude_recovery`, `ambient_recovery`, `movement_recovery` from save/visit patterns correlated with emotion states. Governance: recovery patterns are contextual behavioral observations, not mental health indicators.
- [x] 2.5 Implement behavioral rhythm extraction — derives `late_night_activity`, `after_work_recovery`, `weekend_escape_pattern`, `short_escape_preference` from event timestamps and session timing. Governance: rhythm signals measure when users act, not who they are.

## 3. Signal Aggregation & Decay

- [x] 3.1 Implement `SignalAggregator` in `backend/app/services/preferences/signal_aggregator.py` — exponential moving average update with α = 1/(1+observation_count) capped at 0.4. Governance: aggregation is deterministic, no ML.
- [x] 3.2 Implement confidence ramp in aggregator — confidence = min(0.9, observation_count / 10). Governance: confidence bounds prevent single-observation over-weighting.
- [x] 3.3 Implement `SignalDecay` in `backend/app/services/preferences/signal_decay.py` — exponential half-life decay: confidence × 2^(-days_since_update / decay_rate). Default half-lives: 14d environment, 21d rhythm, 30d decision style. Governance: decay ensures preferences evolve, preventing permanent behavioral labels.
- [x] 3.4 Implement minimum confidence threshold — signals below confidence 0.1 are excluded from all downstream usage (scoring, intervention). Governance: threshold prevents low-evidence signals from influencing decisions.

## 4. Preference Profile & Async Pipeline

- [x] 4.1 Implement `PreferenceProfileBuilder` in `backend/app/services/preferences/preference_profile.py` — generates `PreferenceProfile` from all active (confidence >= 0.1) signals for a user. Governance: profile is a snapshot, not a permanent label.
- [x] 4.2 Implement async signal extraction job — triggered after behavior event persistence or feedback submission. Runs post-session, not inline with pipeline. Governance: async execution prevents user-facing latency from learning overhead.
- [x] 4.3 Add signal extraction endpoint metadata to behavior event response — frontend receives confirmation that signal extraction was enqueued (non-blocking). Governance: transparency in what happens after event submission.
- [x] 4.4 Implement preference signal query endpoint — `GET /api/v1/users/{user_id}/preferences` returns current `PreferenceProfile` for debugging/audit. Governance: auditability requirement — operators can inspect what the system has learned.

## 5. Behavioral Interpretation Layer

- [x] 5.1 Implement `BehavioralInterpreter` in `backend/app/services/behavioral_interpretation/interpreter.py` — rule-based interpretation engine mapping event patterns to `BehavioralInterpretation` objects. Governance: all interpretations are deterministic and auditable.
- [x] 5.2 Implement hesitation detection — high dwell (>15s) with <1 follow-through action across 3+ events → `hesitation_state` interpretation. Governance: interprets behavior (hesitation), not diagnosis (anxiety).
- [x] 5.3 Implement recovery seeking detection — 3+ saves of cafe/quiet places within 7 days during negative valence → `low_pressure_recovery_seeking`. Governance: "recovery seeking" is a behavioral pattern, not a clinical state.
- [x] 5.4 Implement emotional anchoring detection — 3+ visits to same place_id → `emotional_anchor`; 5+ visits to same activity_type → `category_anchor`. Governance: "anchor" describes behavioral consistency, not psychological attachment.
- [x] 5.5 Implement stimulation resistance detection — 3+ dismissals of high-stimulation places within 14 days → `stimulation_resistance`. Governance: resistance is a preference signal, not a sensitivity label.
- [x] 5.6 Wire interpretations to signal extractor — each interpretation contributes evidence weight to corresponding preference signals (e.g., `low_pressure_recovery_seeking` → `solitude_recovery` × 0.3). Governance: interpretations feed signals, not direct decisions.

## 6. Adaptive Scoring Engine

- [x] 6.1 Create `AdaptiveScoringService` in `backend/app/services/scoring_service.py` (extend existing) — wraps `ScoringService`, adds preference_modulated weight adjustment. Falls back to fixed weights when PreferenceProfile is empty. Governance: backward compatibility — cold start is identical to current behavior.
- [x] 6.2 Implement preference_affinity scoring dimension — measures candidate activity_type alignment with user's environment preference signals. Governance: affinity is behavioral alignment, not "the system knows you."
- [x] 6.3 Implement behavioral_alignment scoring dimension — measures candidate alignment with decision style and recovery patterns. Governance: alignment is measured, not inferred.
- [x] 6.4 Implement recovery_compatibility scoring dimension — scores candidates against recovery patterns when state is frozen/resistant. Ignored when state is activated/exploratory. Governance: recovery compatibility is state-dependent, not a fixed label.
- [x] 6.5 Implement decision_friction scoring dimension — penalizes candidates when hesitation_tendency is high and multiple candidates are presented. Governance: friction reduction serves the user's demonstrated preference, not the system's agenda.
- [x] 6.6 Implement weight bounds and normalization — adjusted weights capped at ±50% of original, renormalized to sum to 1.0. Governance: bounds prevent extreme personalization.
- [x] 6.7 Implement confidence gating — signals below confidence 0.3 do not influence scoring; signals 0.3-0.7 have linearly scaled impact. Governance: gating prevents low-evidence over-fitting.
- [x] 6.8 Persist adaptive weight metadata in `RecommendationItem.metadata_["adaptive_weights"]` — full audit trail of weight adjustments. Governance: every scoring modification is traceable.

## 7. Adaptive Intervention Runtime

- [x] 7.1 Create `AdaptivePolicyEngine` in `backend/app/services/behavior/policy_engine.py` (extend existing) — augments `select_policy()` with preference signal inputs. Falls back to base rules when no signals available. Governance: cold start preserves current intervention behavior.
- [x] 7.2 Implement adaptive policy selection — hesitation_tendency + choice_overload_sensitivity → prefer reduce_density; solitude_recovery + frozen → prefer empathy_only. Governance: policy adjustments are preference-informed, not manipulative.
- [x] 7.3 Implement `AdaptiveInterventionDial` in `backend/app/services/behavior/intervention_dial.py` (extend existing) — adjusts strength, info_density, empathy/action weights based on preference signals. Governance: dial adjustments are bounded and transparent.
- [x] 7.4 Implement dynamic recommendation count — choice_overload_sensitivity > 0.6 → max 2 recommendations; exploration_tendency > 0.6 → up to 4. Governance: count adjustment serves demonstrated user need.
- [x] 7.5 Implement emotional timing — positive momentum + exploration → strength +0.1; recovery trajectory → strength -0.1 to -0.2. Governance: timing respects user's current trajectory.
- [x] 7.6 Implement intervention fatigue protection — 3+ consecutive dismissals → strength -0.2, minimum 1-session cooldown; positive engagement resets counter. Governance: fatigue protection prevents recommendation bombardment.

## 8. Behavioral State Graph Extension

- [x] 8.1 Extend `BehaviorState` model to include `preference_signals` (JSONB), `recovery_patterns` (JSONB), `behavioral_rhythm` (JSONB), `intervention_sensitivity` (Float). Governance: new fields are optional, backward compatible.
- [x] 8.2 Update `BehaviorAggregator.compute()` to populate new fields from `PreferenceProfile`. Governance: state enrichment uses only permitted signal categories.

## 9. Integration & End-to-End Wiring

- [x] 9.1 Wire `AdaptiveScoringService` into `pipeline_adapter.py` scoring step — inject PreferenceProfile from BehaviorState when available. Governance: integration point is optional, does not break existing pipeline.
- [x] 9.2 Wire `AdaptivePolicyEngine` into session flow — pass preference signals to policy selection. Governance: policy augmentation is additive.
- [x] 9.3 Add Alembic migration `012_behavior_state_preferences.py` for BehaviorState schema extension. Governance: migration is additive.
- [x] 9.4 Write integration tests for preference signal lifecycle: event → extraction → aggregation → decay → profile → scoring modulation → intervention adjustment. Governance: test coverage validates governance boundaries are respected.

## 10. Governance Validation

- [x] 10.1 Write governance boundary tests — verify no signals outside taxonomy are produced, no personality labels exist, no cross-user inference occurs. Governance: automated enforcement of learning boundaries.
- [x] 10.2 Write audit trail tests — verify all scoring metadata includes adaptive weight breakdown, all PolicyDecision.reasoning includes signal references. Governance: transparency requirements validated.
- [x] 10.3 Write signal deletion test — verify user preference deletion reverts to cold-start behavior within 1 request cycle. Governance: user control over learned data validated.
