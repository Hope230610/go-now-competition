## ADDED Requirements

### Requirement: Pseudo-reality signal collection
The system SHALL collect behavioral signals from app-only data sources to infer real-world behavior without GPS or persistent location tracking. Signals SHALL be collected at three trigger points: session creation, session state transition (per `ActionSession` state machine), and session closure (ARRIVED, ABANDONED, or REFLECTED).

#### Scenario: Signal collected at session creation
- **WHEN** a new `ActionSession` is created (NAVIGATING state)
- **THEN** the system SHALL compute and persist an initial signal vector capturing action initiation signals

#### Scenario: Signal updated at state transition
- **WHEN** an `ActionSession` transitions from NAVIGATING to DEPARTED
- **THEN** the system SHALL update the signal vector with departure confidence and timing delta

#### Scenario: Signal finalized at session closure
- **WHEN** an `ActionSession` reaches ARRIVED, ABANDONED, or REFLECTED
- **THEN** the system SHALL compute the complete signal vector with all six categories and persist the final `PseudoRealitySignal` record

### Requirement: Six signal categories
The system SHALL compute six categories of signals. Each category SHALL produce a normalized score between 0.0 and 1.0.

#### Scenario: Activation signals computed
- **WHEN** an action session exists
- **THEN** the system SHALL compute an activation score from: navigation_start (did the user tap "出发"), place_selection_intent (did the user select a specific place or just browse), session_commitment_duration (time from session creation to first meaningful action)

#### Scenario: Abandonment signals computed
- **WHEN** an action session exists
- **THEN** the system SHALL compute an abandonment penalty from: route_exit_before_start (user left map without starting navigation), navigation_cancel (user explicitly cancelled), app_kill_after_route_open (app was terminated within 5 minutes of route opening), no_follow_through_count (historical count of sessions with no state advancement beyond NAVIGATING in the last 10 sessions)

#### Scenario: Reality contact proxy signals computed
- **WHEN** an action session has been in NAVIGATING or DEPARTED state for more than 5 minutes
- **THEN** the system SHALL compute a reality contact score from: app_background_duration (time the app was in background during active navigation — higher is positive), return_latency (time between navigation start and first app backgrounding), session_continuation_without_abort (did the session persist for more than 15 minutes without explicit abandonment)

#### Scenario: Hesitation structure signals computed
- **WHEN** the user has 3 or more action sessions in the last 14 days
- **THEN** the system SHALL compute a hesitation score from: repeated_same_place_selection (count of sessions targeting same place_id or place_type), repeated_dismiss_of_archetype (count of dismissals of same recommendation archetype), high_variance_in_clicks (standard deviation of click-through types), short_session_loop_count (count of sessions lasting under 2 minutes with no state advancement)

#### Scenario: Reflection signals computed
- **WHEN** an action session reaches ARRIVED or REFLECTED
- **THEN** the system SHALL compute a reflection stability score from: reflection_sentiment (sentiment analysis of reflection text if provided), emotional_delta (valence change from `ActionOutcomeRecord.emotion_delta` if available), narrative_coherence (binary — did the user provide a structured reflection vs. a single-word response)

#### Scenario: Trajectory signals computed
- **WHEN** the user has 2 or more completed `PseudoRealitySignal` records
- **THEN** the system SHALL compute a trajectory improvement score from: session_chain_pattern (are recent sessions showing state machine advancement vs. repeated abandonment), revisit_frequency (does the user return to previously visited places), activation_cycles_per_day (rate of session creation per day over last 7 days), recovery_latency_trend (is the time between abandonment and next session decreasing)

### Requirement: Signal confidence weighting
Each raw signal SHALL carry a confidence level (`explicit`, `inferred`, `low`) following the `action-signals` specification. Aggregated category scores SHALL be weighted by component confidence: explicit at 1.0, inferred at 0.5, low at 0.2.

#### Scenario: All-explicit signal produces high category score
- **WHEN** all raw signals in the activation category have `explicit` confidence
- **THEN** the activation category score SHALL use full weight (no confidence discount)

#### Scenario: Mixed confidence produces weighted score
- **WHEN** 2 of 3 raw signals in the activation category have `explicit` confidence and 1 has `inferred`
- **THEN** the activation category score SHALL be weighted: (2×1.0 + 1×0.5) / 3 = 0.83 factor applied to the raw score

#### Scenario: Low-confidence-only produces capped score
- **WHEN** all raw signals in a category have `low` confidence
- **THEN** the category score SHALL not exceed 0.3 regardless of raw computation

### Requirement: Anti-surveillance governance constraint
The system SHALL NOT request, store, or process GPS coordinates, continuous location data, movement speed, or WiFi/cellular location data for pseudo-reality signal computation. All signals SHALL be derivable from: `UserBehaviorEvent` records, `ActionSession` state and timestamps, and `ActionOutcomeRecord` data.

#### Scenario: No location data in signal computation
- **WHEN** the `PseudoRealityCollector` computes a signal vector
- **THEN** the computation SHALL use only event types, timestamps, session states, and event_data fields — never location coordinates or movement traces

#### Scenario: Signal computation is non-blocking
- **WHEN** signal computation fails or times out
- **THEN** the action session SHALL proceed normally and a degraded signal vector SHALL be persisted with confidence < 0.3 for all categories

### Requirement: Low-pressure governance constraint
The system SHALL NOT expose pseudo-reality signals, RRS scores, or behavioral recovery levels to the user in any form — not in UI, not in notifications, not in debug views. These signals SHALL be used exclusively for internal intervention calibration.

#### Scenario: No user-facing signal display
- **WHEN** the system computes RRS or behavioral level
- **THEN** no UI element, notification, or message SHALL contain or reference the RRS value or recovery level

#### Scenario: Internal-only signal usage
- **WHEN** the PolicyEngine or InterventionDial queries RRS
- **THEN** the query SHALL be a backend-only operation with no corresponding API response field

### Requirement: Non-coercion principle
The system SHALL NOT use pseudo-reality signals to increase intervention pressure when a user's behavioral level is declining. Declining signals SHALL only shift interventions toward empathy and reduced activation pressure, never toward stronger action prompts.

#### Scenario: Declining level reduces pressure
- **WHEN** the user's behavioral level decreases from Level 3 to Level 2 between sessions
- **THEN** the intervention strength SHALL shift toward lower action_weight and higher empathy_weight

#### Scenario: Declining level never increases pressure
- **WHEN** the user's behavioral level decreases
- **THEN** the system SHALL NOT increase action_weight, recommendation density, or intervention frequency under any circumstance
