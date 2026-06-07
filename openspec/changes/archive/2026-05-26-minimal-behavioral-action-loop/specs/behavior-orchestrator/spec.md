## MODIFIED Requirements

### Requirement: Post-event full circulation
The BehaviorRuntimeOrchestrator SHALL own the complete behavioral circulation loop, including action lifecycle events. When a user completes an action event (navigation_opened, departure_started, arrival_confirmed, action_abandoned, return_after_action, delayed_reflection), the orchestrator SHALL dispatch a CirculationJob that progresses through all applicable stages, with action signal extraction and outcome evaluation included.

#### Scenario: Post-action full circulation
- **WHEN** a user completes an action lifecycle event (e.g., arrival_confirmed)
- **THEN** the orchestrator SHALL dispatch a CirculationJob that processes the action event through interpretation → signal_extraction (including action confidence weighting) → longitudinal_update → outcome_evaluation (including action completion detection) → governance_validation → adaptive_refresh → observability

#### Scenario: Action events produce action confidence signals
- **WHEN** the signal_extraction stage processes an action event with confidence level `explicit`
- **THEN** the extracted signal SHALL be weighted at 1.0 and contribute to the user's action activation profile

### Requirement: Behavioral runtime state machine
The orchestrator SHALL maintain a BehavioralRuntimeState per user with typed states. Action-phase state transitions SHALL be incorporated: `action_completed` SHALL contribute to recovery/positive state transitions, and `action_abandoned` SHALL be evaluated as a potential signal for hesitation or overload states.

#### Scenario: Action completion contributes to positive state
- **WHEN** the outcome_evaluation stage processes an `arrival_confirmed` or `delayed_reflection` event
- **THEN** the behavioral runtime state MAY transition toward exploration or positive states, subject to existing transition rules and cooldown

#### Scenario: Repeated abandonment triggers hesitation evaluation
- **WHEN** the outcome_evaluation stage processes the 3rd `action_abandoned` event within 7 days
- **THEN** the state machine SHALL evaluate whether the user should transition to `hesitation` state

### Requirement: Stage execution order
The orchestrator SHALL execute circulation stages in the following mandatory order: intake → interpretation → signal_extraction → longitudinal_update → recovery_update → temporal_update → outcome_evaluation → reality_alignment → governance_validation → adaptive_refresh → observability. Action events SHALL flow through the same stage pipeline without special routing.

#### Scenario: Action events use standard pipeline
- **WHEN** a `departure_started` event triggers circulation
- **THEN** the event progresses through all 11 stages in standard order; the signal_extraction stage extracts action confidence, and outcome_evaluation checks action completion
