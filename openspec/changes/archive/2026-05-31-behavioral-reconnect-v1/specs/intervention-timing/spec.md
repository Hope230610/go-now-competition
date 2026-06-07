## MODIFIED Requirements

### Requirement: Action-phase intervention types
The system SHALL support the following intervention types during action execution: `departure_hesitation`, `abandonment_recovery`, `arrival_reflection`, `next_day_continuation`. Each intervention type SHALL have defined timing, pressure level, and copy tone constraints. Interventions SHALL be evaluated by a background scheduler and delivered on user app resume via the behavioral re-entry engine.

#### Scenario: Departure hesitation intervention
- **WHEN** 10 minutes elapse after `navigation_opened_at` without departure confirmation
- **AND** the user reopens the app
- **THEN** the system SHALL present a low-pressure departure prompt with copy tone: gentle, no urgency

#### Scenario: Abandonment recovery intervention
- **WHEN** 2 hours elapse after `abandoned_at` and the user starts a new session
- **THEN** the system SHALL reference the previous action in a non-guilt-inducing way

#### Scenario: Arrival reflection intervention
- **WHEN** the user confirms arrival or 30 minutes pass after arrival_confirmed_at
- **THEN** the system SHALL prompt for optional reflection with copy tone: warm, curious, no obligation

#### Scenario: Next-day continuation intervention
- **WHEN** the next morning arrives and the user has an unreflected action session from the previous day
- **THEN** the system MAY include a soft contextual reference in the next session's response

#### Scenario: Scheduler-driven intervention generation
- **WHEN** the background intervention scheduler evaluates an active session and timing conditions are met
- **THEN** the scheduler SHALL set `pending_intervention` on the ActionSession record for delivery on next user resume

#### Scenario: On-resume intervention delivery
- **WHEN** the user opens the app and has sessions with pending_intervention set
- **THEN** the re-entry engine SHALL return the pending intervention with its copy text and pressure level

### Requirement: Pressure ceiling enforcement for action interventions
All action-phase interventions SHALL respect the existing governance pressure ceiling. An action intervention SHALL NOT be presented if the user's current pressure level is at or above the ceiling threshold.

#### Scenario: Pressure ceiling blocks departure nudge
- **WHEN** the user's pressure level is at ceiling and a departure_hesitation intervention is pending
- **THEN** the intervention SHALL be suppressed silently

#### Scenario: Low pressure allows intervention
- **WHEN** the user's pressure level is below ceiling and a departure_hesitation intervention is pending
- **THEN** the intervention SHALL be presented

### Requirement: Intervention cooldown between action interventions
The system SHALL enforce a minimum 30-minute cooldown between any two action-phase interventions for the same user. This cooldown is independent of the existing inter-session intervention cooldown.

#### Scenario: Rapid repeated sessions respect cooldown
- **WHEN** a user completes an action, receives an arrival_reflection intervention, and starts a new session within 30 minutes
- **THEN** no new action intervention SHALL be triggered in the new session

#### Scenario: Cooldown expiry allows intervention
- **WHEN** 35 minutes pass since the last action intervention
- **THEN** a new action intervention MAY be triggered if other conditions are met

### Requirement: When to stay silent
The system SHALL NOT intervene in the following scenarios:
- During the first 5 minutes after navigation opens (user is likely orienting)
- If the user has already engaged with the destination (arrival_confirmed exists)
- If the user explicitly dismissed a previous intervention of the same type in this action session
- If the user's behavioral state is `frozen` or `overload`
- If the action session is older than 24 hours
- If the re-entry prompt has been dismissed 3 times for this session

#### Scenario: First 5 minutes are silent
- **WHEN** the user reopens the app within 5 minutes of navigation_opened_at
- **THEN** no departure hesitation intervention SHALL be presented

#### Scenario: Arrival already confirmed stays silent
- **WHEN** the user has already confirmed arrival
- **THEN** no departure-related interventions SHALL be presented

#### Scenario: User dismissal is respected
- **WHEN** the user dismisses a departure hesitation prompt
- **THEN** no further departure-related interventions SHALL appear for this action session

#### Scenario: Frozen state suppresses all interventions
- **WHEN** the user's behavioral runtime state is `frozen`
- **THEN** ALL action-phase interventions SHALL be suppressed

#### Scenario: Stale action session ignored
- **WHEN** an action session is older than 24 hours
- **THEN** no interventions SHALL reference that action session

#### Scenario: Triple dismissal suppresses re-entry
- **WHEN** a re-entry prompt has been dismissed 3 times for the same session
- **THEN** no further interventions SHALL be generated for that session

### Requirement: Intervention context carries action metadata
Each action-phase intervention SHALL include in its context: the place name, activity type, time since last action event, and the intervention type. This context SHALL be available to the recommendation pipeline's motivation step for copy generation.

#### Scenario: Departure nudge includes place context
- **WHEN** a departure_hesitation intervention is triggered
- **THEN** the intervention context includes: `place_name`, `activity_type`, `minutes_since_nav_opened`, `intervention_type: "departure_hesitation"`
