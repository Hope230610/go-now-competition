## ADDED Requirements

### Requirement: Preference signal taxonomy
The system SHALL maintain a closed set of preference signal keys organized into four categories. The taxonomy SHALL be defined at module level and SHALL NOT be extended at runtime.

#### Scenario: Known signal keys are extractable
- **WHEN** the signal extractor processes behavior events for a user
- **THEN** it SHALL only produce signals with keys from the defined taxonomy: `indoor_affinity`, `outdoor_affinity`, `quiet_space_affinity`, `social_space_affinity`, `night_space_affinity`, `nature_affinity`, `exploration_tendency`, `routine_dependence`, `novelty_tolerance`, `choice_overload_sensitivity`, `hesitation_tendency`, `walking_recovery`, `coffee_recovery`, `solitude_recovery`, `ambient_recovery`, `movement_recovery`, `late_night_activity`, `after_work_recovery`, `weekend_escape_pattern`, `short_escape_preference`

#### Scenario: Unknown signal key rejected
- **WHEN** a computation attempts to produce a signal key not in the taxonomy
- **THEN** the system SHALL raise a `ValueError` and NOT persist the signal

### Requirement: Preference signal schema
Each preference signal SHALL be persisted with the following fields: `user_id`, `signal_key`, `value` (0.0-1.0), `confidence` (0.0-1.0), `observation_count` (integer), `last_updated_at` (datetime), `decay_rate` (float, half-life in days), `derived_from` (list of event IDs), `stability_score` (0.0-1.0).

#### Scenario: New signal created
- **WHEN** signal extraction identifies a preference for a user with no prior observations of that signal
- **THEN** a new `PreferenceSignal` row is created with `observation_count: 1`, `confidence` computed from the single observation, and `value` set from the observation

#### Scenario: Existing signal updated
- **WHEN** signal extraction identifies additional evidence for an existing signal
- **THEN** the `value` is updated via exponential moving average, `observation_count` is incremented, `confidence` is recalculated, and `derived_from` is updated

### Requirement: Signal extraction from behavior events
The signal extractor SHALL derive preference signals from `UserBehaviorEvent` records. Extraction SHALL be rule-based with defined mappings from event patterns to signal keys.

#### Scenario: Visit events extract environment affinity
- **WHEN** a user visits places with `activity_type: "indoor"` in the last 30 days
- **THEN** the `indoor_affinity` signal value SHALL increase proportionally to the ratio of indoor visits / total visits, bounded by observation count ramp

#### Scenario: Save events extract stronger signal than visits
- **WHEN** a user saves a place (explicit preference action)
- **THEN** the extraction SHALL apply a 1.5x weight multiplier compared to visit-based extraction for the same signal

#### Scenario: Dismiss events produce negative signal
- **WHEN** a user dismisses a recommendation for a place with known `activity_type`
- **THEN** the corresponding environment affinity signal SHALL decrease, with magnitude proportional to dismissal frequency

### Requirement: Signal aggregation
The signal aggregator SHALL combine multiple extraction events into a single updated signal using exponential moving average (EMA).

#### Scenario: EMA update with existing signal
- **WHEN** a new observation yields value 0.8 and the existing signal has value 0.5 with confidence 0.6
- **THEN** the updated value SHALL be `0.5 + α × (0.8 - 0.5)` where `α = 1 / (1 + observation_count)` capped at 0.4

#### Scenario: Confidence ramp with observation count
- **WHEN** observation_count increases from 1 to 10
- **THEN** confidence SHALL ramp from 0.1 toward 0.9 following `min(0.9, observation_count / 10)`

### Requirement: Signal decay runtime
The system SHALL apply exponential decay to all preference signals. Each signal SHALL have a decay_rate representing half-life in days. Signal confidence SHALL decrease over time when not reinforced by new observations.

#### Scenario: Signal with 14-day half-life after 14 days without observation
- **WHEN** a signal was last updated 14 days ago with confidence 0.8 and decay_rate 14
- **THEN** the current confidence SHALL be approximately 0.4 (halved after one half-life)

#### Scenario: Signal reinforced before decay completes
- **WHEN** a signal with confidence 0.5 (decayed from 0.8) receives a new observation with value 0.9
- **THEN** the value updates via EMA and confidence is restored based on observation_count, not the decayed confidence

#### Scenario: Signal below minimum confidence is excluded
- **WHEN** a signal's decayed confidence falls below 0.1
- **THEN** the signal SHALL NOT be used in scoring or intervention decisions

### Requirement: Rolling behavioral windows
Signal extraction SHALL operate on configurable rolling windows: short (7 days), medium (30 days), long (90 days). Different signal categories use different default windows.

#### Scenario: Environment preference uses medium window
- **WHEN** extracting `outdoor_affinity`
- **THEN** the system SHALL consider behavior events from the last 30 days

#### Scenario: Behavioral rhythm uses long window
- **WHEN** extracting `late_night_activity`
- **THEN** the system SHALL consider behavior events from the last 90 days

#### Scenario: Recovery pattern uses short window
- **WHEN** extracting `walking_recovery`
- **THEN** the system SHALL consider behavior events from the last 7 days

### Requirement: Preference profile generation
The signal aggregator SHALL produce a `PreferenceProfile` that summarizes all active signals for a user. The profile SHALL be used as input to adaptive scoring. Profile composition SHALL use weighted timescale contribution: session (0.1), short (0.3), medium (0.35), long (0.25), weighted by each timescale's confidence. The orchestrator SHALL be responsible for triggering profile recomputation after signal extraction completes.

#### Scenario: Profile includes all above-threshold signals
- **WHEN** a user has 8 signals with confidence >= 0.1
- **THEN** the `PreferenceProfile` SHALL contain all 8 signals with their current value and confidence

#### Scenario: Empty profile for new user
- **WHEN** a user has no behavior events
- **THEN** the `PreferenceProfile` SHALL be empty (no signals) and scoring SHALL use fixed weights

#### Scenario: Multi-timescale profile composition
- **WHEN** a user has `outdoor_affinity` with session=0.8/conf=0.0, short=0.7/conf=0.6, medium=0.6/conf=0.7, long=0.5/conf=0.8
- **THEN** composed value SHALL incorporate all timescales weighted by their contribution factors and confidence

#### Scenario: Profile recomputed after orchestration
- **WHEN** the orchestrator completes the signal_extraction and longitudinal_update stages
- **THEN** the PreferenceProfile SHALL be recomposed from the updated LongitudinalPreferenceState and persisted for next-session use

### Requirement: Signal computation is async
Signal extraction and aggregation SHALL run as a post-session job, not inline with the recommendation pipeline. This SHALL extend to longitudinal state updates — they SHALL be computed asynchronously after session completion. The BehaviorRuntimeOrchestrator SHALL be the sole consumer of signal extraction jobs. When the orchestrator dispatches a CirculationJob, the signal_extraction stage SHALL invoke the signal extractor directly. The orphaned "enqueue async job" pattern without a defined consumer is replaced by explicit orchestrator-owned stage execution.

#### Scenario: Signal extraction does not block pipeline
- **WHEN** the recommendation pipeline executes
- **THEN** it SHALL NOT wait for signal extraction; it uses the last-computed PreferenceProfile

#### Scenario: Orchestrator owns signal extraction
- **WHEN** a CirculationJob enters the signal_extraction stage
- **THEN** the orchestrator SHALL invoke the signal extractor with the event envelope and return updated PreferenceSignals

#### Scenario: Signal extraction triggered after feedback
- **WHEN** a user submits recommendation feedback
- **THEN** the orchestrator SHALL dispatch a CirculationJob with the signal_extraction stage

#### Scenario: Longitudinal state update async
- **WHEN** a session completes
- **THEN** the orchestrator SHALL process longitudinal preference state updates, recovery cycle analysis, and temporal profile updates as sequential stages within the CirculationJob

#### Scenario: Stale profile available on extraction failure
- **WHEN** signal extraction fails and the stage is marked degraded
- **THEN** the pipeline SHALL use the last successfully computed PreferenceProfile with a staleness flag

---

## MODIFIED Requirements

### Requirement: Multi-timescale preference state
The system SHALL maintain separate `LongitudinalPreferenceState` records per user per signal key per timescale. Four timescales SHALL be supported: `session` (current session only), `short` (7-day rolling window), `medium` (30-day rolling window), `long` (90-day rolling window). Each timescale SHALL have independent value, confidence, observation_count, and decay_rate. The existing single-timescale `PreferenceSignal` model SHALL be extended to support these four timescales.

#### Scenario: Four timescales maintained independently
- **WHEN** the system processes preference evidence for signal `outdoor_affinity`
- **THEN** it SHALL update four separate states: session, short, medium, long — each with its own value and confidence

#### Scenario: Session state resets each session
- **WHEN** a new emotion session begins for a user
- **THEN** the session-timescale states SHALL be reset to baseline (value 0.5, confidence 0.0)

### Requirement: Timescale-specific decay rates
Each timescale SHALL have its own decay half-life: session = 0 days (resets), short = 7 days, medium = 30 days, long = 90 days. Decay applies to confidence, not value. The existing `decay_rate` field on `PreferenceSignal` SHALL be supplemented with per-timescale decay rates.

#### Scenario: Short-term confidence decays after inactivity
- **WHEN** short-term confidence is 0.8 and no observations occur for 7 days
- **THEN** short-term confidence SHALL decay to approximately 0.4

#### Scenario: Long-term confidence persists through inactivity
- **WHEN** long-term confidence is 0.8 and no observations occur for 7 days
- **THEN** long-term confidence SHALL decay to approximately 0.72 (minimal decay due to 90d half-life)

### Requirement: Cross-timescale consistency check
The system SHALL detect contradictions between timescales. A contradiction occurs when short-term and long-term values diverge by more than 0.4. When detected, the system SHALL log the contradiction and apply a dampening factor (0.7) to both timescales' confidence until convergence.

#### Scenario: Contradiction detected between short and long term
- **WHEN** short-term `outdoor_affinity` is 0.2 and long-term is 0.8
- **THEN** a contradiction SHALL be logged and both timescales' confidence SHALL be multiplied by 0.7

#### Scenario: No contradiction when timescales align
- **WHEN** short-term `outdoor_affinity` is 0.6 and long-term is 0.7
- **THEN** no contradiction SHALL be detected (divergence 0.1 < 0.4 threshold)

### Requirement: Preference profile generation
The signal aggregator SHALL produce a `PreferenceProfile` that summarizes all active signals for a user. The profile SHALL be used as input to adaptive scoring. Profile composition SHALL use weighted timescale contribution: session (0.1), short (0.3), medium (0.35), long (0.25), weighted by each timescale's confidence. The orchestrator SHALL be responsible for triggering profile recomputation after signal extraction completes.

#### Scenario: Profile includes all above-threshold signals
- **WHEN** a user has 8 signals with confidence >= 0.1
- **THEN** the `PreferenceProfile` SHALL contain all 8 signals with their current value and confidence

#### Scenario: Empty profile for new user
- **WHEN** a user has no behavior events
- **THEN** the `PreferenceProfile` SHALL be empty (no signals) and scoring SHALL use fixed weights

#### Scenario: Multi-timescale profile composition
- **WHEN** a user has `outdoor_affinity` with session=0.8/conf=0.0, short=0.7/conf=0.6, medium=0.6/conf=0.7, long=0.5/conf=0.8
- **THEN** composed value SHALL incorporate all timescales weighted by their contribution factors and confidence

#### Scenario: Profile recomputed after orchestration
- **WHEN** the orchestrator completes the signal_extraction and longitudinal_update stages
- **THEN** the PreferenceProfile SHALL be recomposed from the updated LongitudinalPreferenceState and persisted for next-session use

### Requirement: Signal computation is async
Signal extraction and aggregation SHALL run as a post-session job, not inline with the recommendation pipeline. This SHALL extend to longitudinal state updates — they SHALL be computed asynchronously after session completion. The BehaviorRuntimeOrchestrator SHALL be the sole consumer of signal extraction jobs. When the orchestrator dispatches a CirculationJob, the signal_extraction stage SHALL invoke the signal extractor directly. The orphaned "enqueue async job" pattern without a defined consumer is replaced by explicit orchestrator-owned stage execution.

#### Scenario: Signal extraction does not block pipeline
- **WHEN** the recommendation pipeline executes
- **THEN** it SHALL NOT wait for signal extraction; it uses the last-computed PreferenceProfile

#### Scenario: Orchestrator owns signal extraction
- **WHEN** a CirculationJob enters the signal_extraction stage
- **THEN** the orchestrator SHALL invoke the signal extractor with the event envelope and return updated PreferenceSignals

#### Scenario: Signal extraction triggered after feedback
- **WHEN** a user submits recommendation feedback
- **THEN** the orchestrator SHALL dispatch a CirculationJob with the signal_extraction stage

#### Scenario: Longitudinal state update async
- **WHEN** a session completes
- **THEN** the orchestrator SHALL process longitudinal preference state updates, recovery cycle analysis, and temporal profile updates as sequential stages within the CirculationJob

#### Scenario: Stale profile available on extraction failure
- **WHEN** signal extraction fails and the stage is marked degraded
- **THEN** the pipeline SHALL use the last successfully computed PreferenceProfile with a staleness flag
