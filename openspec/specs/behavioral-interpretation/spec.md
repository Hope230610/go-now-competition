## ADDED Requirements

### Requirement: Behavioral interpretation layer
The system SHALL interpret raw behavior events as higher-level behavioral signals. Interpretation SHALL be rule-based with defined mapping from event patterns to psychological interpretations.

#### Scenario: Interpretation produces typed signals
- **WHEN** the interpretation layer processes behavior events
- **THEN** it SHALL produce `BehavioralInterpretation` objects with fields: `interpretation_key`, `evidence_events` (list of event IDs), `confidence` (0.0-1.0), `valence` (-1.0 to 1.0)

#### Scenario: Interpretation is deterministic
- **WHEN** the same input events are processed twice
- **THEN** the output interpretations SHALL be identical (no stochastic elements)

### Requirement: Hesitation detection
The system SHALL detect hesitation behavior from high dwell time without follow-through actions (visit, save).

#### Scenario: High dwell without action signals hesitation
- **WHEN** a user has 3+ dwell events on recommendations with dwell_seconds > 15 AND fewer than 1 visit or save from those recommendations
- **THEN** the system SHALL produce interpretation `hesitation_state` with confidence proportional to dwell-to-action ratio, capped at 0.8

#### Scenario: Dwell followed by action is not hesitation
- **WHEN** a user dwells on a recommendation and then saves or visits it within 24 hours
- **THEN** the system SHALL NOT produce a `hesitation_state` interpretation for that event

### Requirement: Recovery seeking detection
The system SHALL detect recovery-seeking behavior from patterns of saves and visits to low-stimulation environments.

#### Scenario: Repeated cafe saves signal recovery seeking
- **WHEN** a user saves 3+ cafe or quiet-space places within 7 days while in a negative emotion state (valence < -0.3)
- **THEN** the system SHALL produce interpretation `low_pressure_recovery_seeking` with confidence 0.6-0.9 based on frequency

#### Scenario: Recovery seeking during positive state is lower confidence
- **WHEN** the same pattern occurs during a positive emotion state (valence > 0.3)
- **THEN** the confidence SHALL be reduced by 0.3 (the user may simply like cafes, not be seeking recovery)

### Requirement: Emotional anchoring detection
The system SHALL detect emotional anchoring from repeated revisits to the same place or place type.

#### Scenario: Repeated visit to same place signals anchoring
- **WHEN** a user visits the same `place_id` 3+ times across different sessions
- **THEN** the system SHALL produce interpretation `emotional_anchor` with the `place_id` and confidence proportional to visit count

#### Scenario: Same-type visits signal category anchoring
- **WHEN** a user visits 5+ places of the same `activity_type` across 30 days
- **THEN** the system SHALL produce interpretation `category_anchor` with the activity_type and moderate confidence (0.4-0.7)

### Requirement: Stimulation resistance detection
The system SHALL detect stimulation resistance from dismissal patterns.

#### Scenario: Consistent dismissal of high-stimulation places
- **WHEN** a user dismisses 3+ recommendations for places with tags indicating high-stimulation (social, crowded, loud) within 14 days
- **THEN** the system SHALL produce interpretation `stimulation_resistance` with confidence proportional to dismissal ratio

#### Scenario: Selective dismissal is not resistance
- **WHEN** a user dismisses 1-2 high-stimulation places but engages with others
- **THEN** the system SHALL NOT produce a `stimulation_resistance` interpretation

### Requirement: Interpretation feeds preference signals
Behavioral interpretations SHALL be consumed by the preference signal extractor as evidence. Each interpretation contributes to one or more preference signals with defined weight.

#### Scenario: Recovery seeking boosts solitude_recovery signal
- **WHEN** `low_pressure_recovery_seeking` interpretation has confidence 0.7
- **THEN** the `solitude_recovery` preference signal SHALL receive evidence weight 0.7 × 0.3 (interpretation-specific weight)

#### Scenario: Hesitation boosts hesitation_tendency signal
- **WHEN** `hesitation_state` interpretation has confidence 0.5
- **THEN** the `hesitation_tendency` preference signal SHALL receive evidence weight 0.5 × 0.4

### Requirement: Interpretation confidence increases with evidence
Interpretation confidence SHALL ramp with observation count, starting low and increasing as patterns repeat.

#### Scenario: First observation low confidence
- **WHEN** an interpretation pattern is detected for the first time
- **THEN** confidence SHALL be capped at 0.3 regardless of signal strength

#### Scenario: Repeated pattern increases confidence
- **WHEN** the same interpretation pattern has been detected 5+ times across sessions
- **THEN** confidence SHALL ramp toward 0.8 based on consistency of the pattern

### Requirement: Interpretation adapter function
The system SHALL expose a module-level `interpret_events()` function in the behavioral interpretation module that accepts behavior events and emotion valence, instantiates the internal interpreter, and returns interpretation results. The orchestration stage layer SHALL depend on this function signature, not on interpreter class internals.

#### Scenario: Stage imports function successfully
- **WHEN** `stages/interpretation.py` imports `interpret_events` from the interpreter module
- **THEN** the import SHALL resolve without error and the function SHALL be callable

#### Scenario: Adapter delegates to interpreter
- **WHEN** `interpret_events(events, emotion_valence=0.5)` is called with a list of behavior events
- **THEN** it SHALL return a list of `BehavioralInterpretation` objects identical to calling `BehavioralInterpreter().interpret(events, 0.5)`

#### Scenario: Adapter with empty events returns empty list
- **WHEN** `interpret_events([])` is called with no events
- **THEN** it SHALL return an empty list without raising exceptions
