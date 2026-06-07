## 1. Schema & Data Models

- [x] 1.1 Create Alembic migration for `pseudo_reality_signals` table (session FK, six signal category JSONB fields, composite scores, confidence, timestamps). Governance: no new data collection — table stores derived signals only, no raw location or movement data.
- [x] 1.2 Create `PseudoRealitySignal` SQLAlchemy model in `backend/app/models/behavior/` with relationships to `ActionSession`. Governance: model inherits anti-surveillance constraint — no location columns permitted.
- [x] 1.3 Create Alembic migration for `reality_reconnection_scores` table (session FK, RRS float, confidence, component scores JSONB, signal_count, timestamps). Governance: internal-only data, not exposed via API.
- [x] 1.4 Create `RealityReconnectionScore` SQLAlchemy model in `backend/app/models/behavior/` with relationships to `ActionSession`. Governance: table is append-only, scores are immutable after session closure.
- [x] 1.5 Create Alembic migration to add nullable `behavioral_level` (INTEGER 0-5) column to `action_outcome_records`. Governance: backward compatible — existing rows remain NULL, no data migration required.
- [x] 1.6 Update `backend/app/models/behavior/__init__.py` to export new models.

## 2. PseudoRealityCollector

- [x] 2.1 Create `backend/app/services/behavior/pseudo_reality_collector.py` with `PseudoRealityCollector` class. Implement `compute_signal_vector(session_id, db)` — reads `UserBehaviorEvent` and `ActionSession` records, computes six signal categories, returns dict. Governance: computation uses only event types, timestamps, and session states — grep for any location/movement references to verify constraint.
- [x] 2.2 Implement activation signal computation (navigation_start, place_selection_intent, session_commitment_duration). Uses existing `action-signals` event taxonomy. Governance: no new event types required — reuses `navigation_opened`, `departure_started`.
- [x] 2.3 Implement abandonment signal computation (route_exit_before_start, navigation_cancel, app_kill_after_route_open, no_follow_through_count). Governance: abandonment signals are defensive — they reduce system confidence, never increase pressure.
- [x] 2.4 Implement reality contact proxy computation (app_background_duration, return_latency, session_continuation_without_abort). Governance: these are app-lifecycle signals, NOT location or GPS data. Verify no location dependency in implementation.
- [x] 2.5 Implement hesitation structure computation (repeated_same_place_selection, repeated_dismiss_of_archetype, high_variance_in_clicks, short_session_loop_count). Governance: uses only existing `UserBehaviorEvent` records.
- [x] 2.6 Implement reflection signal computation (reflection_sentiment, emotional_delta, narrative_coherence). Integrates with existing `ActionOutcomeRecord.emotion_delta`.
- [x] 2.7 Implement trajectory signal computation (session_chain_pattern, revisit_frequency, activation_cycles_per_day, recovery_latency_trend). Reads from existing `ActionSession` and `PseudoRealitySignal` history.
- [x] 2.8 Implement signal collection triggers: `collect_on_session_creation()`, `collect_on_transition()`, `collect_on_closure()`. Each persists a `PseudoRealitySignal` record. Governance: non-blocking — failures produce degraded signal vector with confidence < 0.3.
- [x] 2.9 Implement confidence weighting per `action-signals` pattern: explicit=1.0, inferred=0.5, low=0.2. Category scores capped at 0.3 when all inputs are low-confidence.

## 3. RRS & RTI Scoring

- [x] 3.1 Create `backend/app/services/behavior/rrs_scorer.py` with `RRSScorer` class. Implement `compute_rrs(signal_vector, context)` as pure function: 0.25×activation + 0.20×reality_contact + 0.20×(1-abandonment) + 0.20×reflection + 0.15×trajectory. Governance: weights are constants, not learned — transparent and auditable.
- [x] 3.2 Implement RRS renormalization for missing signals (active sessions missing reality_contact and reflection; first sessions with no trajectory data).
- [x] 3.3 Implement RRS confidence computation (average of contributing category confidences). Implement degraded-mode handling (confidence 0.1 when signal vector is degraded).
- [x] 3.4 Implement `compute_rti(user_id, db, lookback_days=14)` — Reality Tolerance Index from dwell_stability, rapid_return_frequency, emotional_collapse_signals. Governance: RTI is per-user, never cross-user.
- [x] 3.5 Implement RTI-based weight redistribution: when RTI < 0.3, reduce reality_contact weight from 0.20 to 0.10, increase reflection_stability from 0.20 to 0.30.
- [x] 3.6 Implement `persist_rrs(session_id, rrs_result, db)` — creates `RealityReconnectionScore` record. Idempotent on session closure (updates intermediate score).

## 4. Behavioral Level Classifier

- [x] 4.1 Create `backend/app/services/behavior/behavioral_level_classifier.py` with `BehavioralLevelClassifier` class. Implement `classify_level(user_id, session_id, rrs, db)` — returns integer 0-5 based on the six-level hierarchy.
- [x] 4.2 Implement Level 0 detection (no sessions in 14 days or all abandoned without advancement). Implement Level 1 detection (app interaction but no ActionSession in 7 days). Implement Level 2 detection (NAVIGATING but no DEPARTURE within 30 min).
- [x] 4.3 Implement Level 3 detection (DEPARTED/ARRIVED or RRS≥0.4 with reality_contact>0). Implement Level 4 detection (2+ consecutive Level 3+ sessions, RRS≥0.5, dwell_stability≥0.5). Implement Level 5 detection (3+ consecutive Level 4+ over 7+ days with positive emotional_delta trend).
- [x] 4.4 Implement hysteresis logic: upgrade requires 2 consecutive sessions at target level; downgrade is immediate. Query recent session chain from `ActionOutcomeRecord.behavioral_level`.
- [x] 4.5 Implement `persist_level(session_id, level, db)` — writes `ActionOutcomeRecord.behavioral_level`. Legacy sessions remain NULL.

## 5. Pipeline Integration

- [x] 5.1 Integrate signal collection into `ActionIntervention` or action session state transition handler: call `PseudoRealityCollector.collect_on_transition()` when `ActionSession` state changes. Governance: collection must be non-blocking — use async fire-and-forget pattern.
- [x] 5.2 Integrate RRS computation into session closure path: after `OutcomeEvaluator.create_outcome_record()`, call `RRSScorer.compute_rrs()` and `persist_rrs()`.
- [x] 5.3 Integrate behavioral level into `OutcomeEvaluator.create_outcome_record()`: call `BehavioralLevelClassifier.classify_level()` and set `behavioral_level` on the record.
- [x] 5.4 Modify `InterventionDial.calibrate()` to accept optional `rrs: float, rrs_confidence: float` parameters. When RRS ≥ 0.7 and confidence ≥ 0.5: increase action_weight by up to 0.1. When RRS ≤ 0.3 and confidence ≥ 0.5: increase empathy_weight by up to 0.15. When confidence < 0.3: ignore RRS. Governance: RRS modulates strength only, never policy selection.
- [x] 5.5 Modify `PolicyEngine.select_policy()` to read `behavioral_level` from context. Override to first_contact/empathy_only when level is 0. Trigger milestone_acknowledge on level 4→5 transition. Levels 1-4 use standard rules.
- [x] 5.6 Modify `RealityCalibrator.compute_weekly_scores()` to incorporate avg_rrs from `RealityReconnectionScore` records in the calibration window. Store in `BehavioralCalibrationRecord.metadata_`. Implement RRS-trend-based early divergence detection (current week < previous week - 0.15 while comfort_score rising).

## 6. Governance Enforcement

- [x] 6.1 Add pseudo-reality signal dimensions to `GovernanceV2Enforcer.PERMITTED_DIMENSIONS`: reality_contact, hesitation_structure, trajectory_direction, reflection_stability. Governance: these dimensions are added to the closed permitted set — any unprefixed dimension is automatically prohibited.
- [x] 6.2 Verify anti-surveillance constraint: audit `PseudoRealityCollector` and `RRSScorer` for any reference to GPS, location, coordinates, movement, or WiFi. Document audit result in code comment.
- [x] 6.3 Verify low-pressure constraint: audit all consumer paths (InterventionDial, PolicyEngine, API responses) for any path that exposes RRS or behavioral_level to the user. Confirm all paths are backend-only.

## 7. Tests

- [x] 7.1 Unit tests for `PseudoRealityCollector`: test each of the six signal category computations with mock `UserBehaviorEvent` and `ActionSession` records. Test degraded-mode fallback. Test confidence weighting.
- [x] 7.2 Unit tests for `RRSScorer`: test RRS computation with known signal vectors. Test renormalization for missing signals. Test RTI computation. Test RTI weight redistribution. Test low-confidence RRS.
- [x] 7.3 Unit tests for `BehavioralLevelClassifier`: test all six level detections. Test hysteresis (upgrade needs 2 sessions, downgrade is immediate). Test Level 0 override in PolicyEngine. Test Level 5 milestone trigger.
- [x] 7.4 Integration test: full session lifecycle — create ActionSession → transition through states → verify signal collection → verify RRS computation → verify behavioral level → verify InterventionDial receives RRS.
- [x] 7.5 Governance constraint tests: verify no location data in signal computation output. Verify no RRS/level in API responses. Verify declining level never increases action_weight.
