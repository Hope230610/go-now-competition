## ADDED Requirements

### Requirement: BehavioralPhase enum definition
The system SHALL define a `BehavioralPhase` enum with values: EXPLORING, HESITATING, REENTRY, DISENGAGED, RECOVERING. This enum represents the behavioral interpretation overlay on top of the existing ActionState lifecycle.

#### Scenario: All phases defined
- **WHEN** the BehavioralPhase enum is loaded
- **THEN** it SHALL contain exactly 5 values: EXPLORING, HESITATING, REENTRY, DISENGAGED, RECOVERING

### Requirement: Phase stored in ActionSession metadata
The current BehavioralPhase SHALL be stored in `ActionSession.metadata_["behavioral_phase"]`. When no phase has been computed, the field SHALL be absent (not null, not empty string).

#### Scenario: Phase persisted on computation
- **WHEN** the behavioral phase is computed for an ActionSession
- **THEN** `metadata_["behavioral_phase"]` SHALL be set to the phase value as a string

#### Scenario: No phase by default
- **WHEN** a new ActionSession is created
- **THEN** `metadata_` SHALL NOT contain a `behavioral_phase` key

### Requirement: Phase transition rules
Phase transitions SHALL be driven by behavioral signals, not by ActionState changes. The following transitions SHALL be supported:
- Any → HESITATING: when 2+ abandonment signals within 7 days OR scroll_back_detected event
- Any → DISENGAGED: when session timeout (>30min inaction) in non-terminal ActionState
- HESITATING → REENTRY: when user returns after abandonment
- DISENGAGED → REENTRY: when user returns after disengagement
- Any → RECOVERING: when outcome_evaluation shows positive emotion delta after action
- Any → EXPLORING: default phase when no behavioral triggers are active

#### Scenario: Hesitation detected from repeated abandonment
- **WHEN** a user has 2 ABANDONED ActionSessions within 7 days and a new session reaches NAVIGATING
- **THEN** the BehavioralPhase SHALL transition to HESITATING

#### Scenario: Reentry detected after abandonment
- **WHEN** a user with HESITATING phase creates a new ActionSession
- **THEN** the BehavioralPhase SHALL transition to REENTRY

#### Scenario: Recovery detected from positive outcome
- **WHEN** an outcome_evaluation records an emotion delta > +0.2 after ARRIVED
- **THEN** the BehavioralPhase SHALL transition to RECOVERING

### Requirement: Phase transition guard — cooldown
Phase transitions SHALL respect a minimum cooldown of 15 minutes between transitions. Governance override transitions SHALL bypass the cooldown.

#### Scenario: Rapid phase change blocked
- **WHEN** a phase transition occurred 5 minutes ago and another is requested
- **THEN** the second transition SHALL be rejected unless it is a governance override

#### Scenario: Governance override bypasses cooldown
- **WHEN** a governance-triggered phase transition is requested within the cooldown window
- **THEN** the transition SHALL proceed

### Requirement: Phase transition persistence and audit
Every phase transition SHALL be recorded in `ActionSession.metadata_["phase_history"]` as a list of `{from_phase, to_phase, trigger_reason, timestamp}` entries. The history SHALL be append-only.

#### Scenario: Phase history recorded
- **WHEN** BehavioralPhase transitions from EXPLORING to HESITATING
- **THEN** `metadata_["phase_history"]` SHALL contain an entry with from_phase="EXPLORING", to_phase="HESITATING", trigger_reason, and timestamp

#### Scenario: Phase history is append-only
- **WHEN** multiple phase transitions occur on the same ActionSession
- **THEN** `metadata_["phase_history"]` SHALL grow with each transition, never losing prior entries

### Requirement: Phase queryability
The current BehavioralPhase for a user SHALL be queryable by the intervention scheduler and reentry engine without loading the full ActionSession. The kernel SHALL expose `get_current_phase(user_id) -> BehavioralPhase` that reads the most recent non-terminal ActionSession.

#### Scenario: Scheduler queries current phase
- **WHEN** the intervention scheduler needs the user's behavioral phase
- **THEN** it SHALL call `kernel.get_current_phase(user_id)` and receive the phase of the most recent active ActionSession

#### Scenario: No active session returns EXPLORING
- **WHEN** a user has no active (non-terminal) ActionSession
- **THEN** `get_current_phase` SHALL return EXPLORING as the default
