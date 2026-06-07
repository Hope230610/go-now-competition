## MODIFIED Requirements

### Requirement: Post-event full circulation
The BehaviorRuntimeOrchestrator SHALL own the complete behavioral circulation loop, including action lifecycle events. When a user completes an action event (navigation_opened, departure_started, arrival_confirmed, action_abandoned, return_after_action, delayed_reflection), the orchestrator SHALL dispatch a CirculationJob that progresses through all applicable stages, with action signal extraction and outcome evaluation included. In v1, the BehaviorRuntimeKernel SHALL handle the action-lifecycle subset of this pipeline (signal_collection → rrs_scoring → behavioral_classification) while the full 11-stage CirculationJob remains a future expansion target.

#### Scenario: Post-action full circulation
- **WHEN** a user completes an action lifecycle event (e.g., arrival_confirmed)
- **THEN** the BehaviorRuntimeKernel SHALL execute its registered stage pipeline for that transition (signal_collection → rrs_scoring → behavioral_classification). The full CirculationJob 11-stage pipeline SHALL be implemented in a future change.

#### Scenario: Action events produce action confidence signals
- **WHEN** the signal_extraction stage processes an action event with confidence level `explicit`
- **THEN** the extracted signal SHALL be weighted at 1.0 and contribute to the user's action activation profile

### Requirement: Behavioral runtime state machine
The orchestrator SHALL maintain a BehavioralRuntimeState per user with typed states. Action-phase state transitions SHALL be incorporated: `action_completed` SHALL contribute to recovery/positive state transitions, and `action_abandoned` SHALL be evaluated as a potential signal for hesitation or overload states. The BehavioralPhase overlay (EXPLORING/HESITATING/REENTRY/DISENGAGED/RECOVERING) SHALL serve as the v1 implementation of this state machine, stored in ActionSession.metadata_.

#### Scenario: Action completion contributes to positive state
- **WHEN** the outcome_evaluation stage processes an `arrival_confirmed` or `delayed_reflection` event
- **THEN** the behavioral runtime state MAY transition toward RECOVERING, subject to existing transition rules and cooldown

#### Scenario: Repeated abandonment triggers hesitation evaluation
- **WHEN** the outcome_evaluation stage processes the 2nd `action_abandoned` event within 7 days
- **THEN** the state machine SHALL evaluate whether the user should transition to HESITATING phase

#### Scenario: State transitions are recorded
- **WHEN** the BehavioralPhase transitions from one phase to another
- **THEN** the transition SHALL be recorded in `ActionSession.metadata_["phase_history"]` with previous_phase, new_phase, trigger_reason, and timestamp

#### Scenario: Transition frequency limit enforced
- **WHEN** a transition is requested but the last transition occurred less than 15 minutes ago
- **THEN** the transition SHALL be deferred unless it is a governance override
