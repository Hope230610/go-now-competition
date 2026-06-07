## ADDED Requirements

### Requirement: Background intervention scheduler
The system SHALL run a background asyncio task that evaluates all active ActionSessions every 60 seconds against the intervention timing rules defined in `intervention-timing`. The scheduler SHALL update `pending_intervention` and `resume_priority` fields on ActionSession records when timing conditions are met.

#### Scenario: Scheduler detects departure hesitation
- **WHEN** 10 minutes elapse since `navigation_opened_at` for a session in NAVIGATING state
- **AND** no departure_hesitation intervention has been dismissed for this session
- **THEN** the scheduler SHALL set `pending_intervention` = "departure_hesitation" and `resume_priority` = P1

#### Scenario: Scheduler detects abandonment recovery window
- **WHEN** 2 hours elapse since `abandoned_at` for a session in ABANDONED state
- **AND** the session is within 24 hours of creation
- **THEN** the scheduler SHALL set `pending_intervention` = "abandonment_recovery" and `resume_priority` = P2

#### Scenario: Scheduler detects arrival reflection window
- **WHEN** 30 minutes elapse since `arrival_confirmed_at` for a session in ARRIVED state without reflection
- **THEN** the scheduler SHALL set `pending_intervention` = "arrival_reflection" and `resume_priority` = P0

### Requirement: Scheduler respects silence conditions
The scheduler SHALL NOT set pending_intervention when any silence condition from the intervention-timing spec is active: first 5 minutes after navigation, arrival already confirmed, user dismissed same-type intervention, behavioral state is frozen or overload, or session is older than 24 hours.

#### Scenario: Frozen state suppresses scheduler
- **WHEN** the user's behavioral state is "frozen"
- **AND** a session meets timing conditions for departure_hesitation
- **THEN** the scheduler SHALL NOT set pending_intervention for that session

#### Scenario: Dismissed intervention not re-triggered
- **WHEN** the user previously dismissed a departure_hesitation intervention for session X
- **AND** timing conditions are met again
- **THEN** the scheduler SHALL NOT set pending_intervention for session X

### Requirement: Scheduler is idempotent
Multiple scheduler ticks SHALL NOT create duplicate pending interventions. If `pending_intervention` is already set for a session, the scheduler SHALL NOT overwrite it unless the previous intervention was delivered (consumed by re-entry) or expired.

#### Scenario: Duplicate tick does not overwrite
- **WHEN** session X already has pending_intervention = "departure_hesitation"
- **AND** the scheduler ticks again
- **THEN** pending_intervention SHALL remain "departure_hesitation" (no change)

### Requirement: Intervention copy generation
The scheduler SHALL generate intervention copy text based on the intervention type, place context, and time elapsed. Copy SHALL follow the tone constraints from intervention-timing: gentle/no-urgency for departure, non-guilt-inducing for abandonment, warm/curious for reflection, soft-contextual for next-day.

#### Scenario: Departure hesitation copy
- **WHEN** a departure_hesitation intervention is generated for a session with place_name = "街角咖啡馆"
- **THEN** the copy text SHALL be a gentle, non-urgent prompt referencing the destination

#### Scenario: Abandonment recovery copy
- **WHEN** an abandonment_recovery intervention is generated for a session with place_name = "滨江步道"
- **THEN** the copy text SHALL reference the previous action without guilt or obligation

### Requirement: Scheduler integrates with CirculationJobQueue
The intervention scheduler task SHALL be registered as a recurring job in the existing `CirculationJobQueue` infrastructure. The scheduler task SHALL NOT block or delay other circulation jobs (event processing, behavior event dispatch).

#### Scenario: Scheduler runs alongside event processing
- **WHEN** the scheduler is evaluating active sessions
- **AND** a new behavior event arrives for processing
- **THEN** the event SHALL be processed without delay from the scheduler
