## MODIFIED Requirements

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
