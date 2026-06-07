## ADDED Requirements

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
