## ADDED Requirements

### Requirement: Replay Event Sequence Schema

The system SHALL define a `ReplayScenario` schema:
- `scenario_id`: unique identifier (string)
- `user_profile_initial`: initial `UserPreferenceProfile` state (dict with `scene_preferences`, `tag_preferences`, `constraint_tendencies`)
- `event_sequence`: ordered list of 30 events, each with `event_type` (from: `route_view`, `route_select`, `route_start`, `poi_arrive`, `route_complete`, `route_abort`) and `scene_type` (string)
- `expected_convergence`: object with `target_scene_type` (the scene type that should dominate after replay) and `min_preference_weight` (float, minimum expected weight for that scene type)

#### Scenario: Valid replay scenario structure
- **WHEN** a replay scenario JSON is loaded
- **THEN** it SHALL pass Pydantic validation against `ReplayScenario` model

### Requirement: Replay Engine

The `PreferenceReplayEngine` SHALL simulate `PreferenceLearningService.update_from_event()` calls using in-memory state (no database writes) and record the full trajectory of `scene_preferences` after each event.

#### Scenario: 30-event replay produces trajectory
- **WHEN** a `ReplayScenario` with 30 events is executed
- **THEN** the engine SHALL output a `ReplayResult` with 30 intermediate profile snapshots (one per event)

#### Scenario: EMA convergence
- **WHEN** a user consistently selects one scene type (e.g., `cafe`) for 25 out of 30 events
- **THEN** the final preference weight for `cafe` SHALL be >= 0.60

### Requirement: Preference Drift Curve

The replay engine SHALL output a `PreferenceDriftCurve` — a time series of per-scene-type preference weights across all 30 events, suitable for plotting.

#### Scenario: Drift curve data structure
- **WHEN** replay completes for a scenario with 5 distinct scene types
- **THEN** the drift curve SHALL contain 5 series (one per scene type), each with 30 data points

### Requirement: Convergence Validation

The system SHALL validate convergence against `expected_convergence`:
- Check that `target_scene_type` preference weight meets `min_preference_weight`
- Check that the standard deviation of the last 5 snapshots is < 0.05 (indicating stabilization)

#### Scenario: Convergence passes
- **WHEN** a replay scenario's target scene type reaches weight 0.70 and stabilizes
- **THEN** convergence validation SHALL return `passed: true`

#### Scenario: Convergence fails
- **WHEN** a replay scenario's target scene type only reaches weight 0.30
- **THEN** convergence validation SHALL return `passed: false` with the actual weight reported

### Requirement: Replay Batch Execution

The engine SHALL support running all replay scenarios and producing an aggregated `ReplayReport` with:
- Per-scenario convergence pass/fail
- Overall convergence rate (% of scenarios that converged)
- Average events to convergence
- Per-scene-type convergence speed comparison

#### Scenario: Batch replay report
- **WHEN** 10 replay scenarios are executed
- **THEN** the report SHALL include per-scenario results and aggregate statistics
