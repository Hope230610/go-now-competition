## ADDED Requirements

### Requirement: Adaptive intervention policy selection
The adaptive intervention runtime SHALL extend `PolicyEngine.select_policy()` to incorporate preference signals and behavioral interpretations when selecting intervention policies.

#### Scenario: Preference-informed policy selection
- **WHEN** a user has high `hesitation_tendency` (confidence > 0.5) AND high `choice_overload_sensitivity` (confidence > 0.5)
- **THEN** the policy engine SHALL prefer `reduce_density` over `neutral_suggestion` when probability allows

#### Scenario: Recovery-informed policy selection
- **WHEN** a user has high `solitude_recovery` (confidence > 0.4) AND behavioral state is "frozen"
- **THEN** the policy engine SHALL prefer `empathy_only` or `gentle_push` with lower strength

### Requirement: Adaptive pacing engine
The system SHALL implement a pacing engine that determines how frequently interventions should be offered based on behavioral rhythm and intervention sensitivity.

#### Scenario: Frequent user gets paced interventions
- **WHEN** a user has high `short_escape_preference` (value > 0.6) AND `after_work_recovery` (value > 0.5)
- **THEN** the pacing engine SHALL recommend higher intervention frequency (every session)

#### Scenario: Infrequent user gets reduced pacing
- **WHEN** a user has low session frequency (1-2 per week) AND no clear rhythm signals
- **THEN** the pacing engine SHALL recommend reduced intervention frequency (every other session)

### Requirement: Dynamic recommendation count
The system SHALL dynamically adjust the number of recommendations shown based on preference signals and behavioral state.

#### Scenario: Choice-overload-sensitive user gets fewer recommendations
- **WHEN** a user has high `choice_overload_sensitivity` (value > 0.6, confidence > 0.4)
- **THEN** the system SHALL reduce `info_density` to 1-2 recommendations maximum

#### Scenario: Explorer gets more recommendations
- **WHEN** a user has high `exploration_tendency` (value > 0.6, confidence > 0.4) AND state is "activated" or "exploratory"
- **THEN** the system SHALL allow `info_density` up to 4 recommendations

#### Scenario: Default recommendation count preserved
- **WHEN** no adaptive count signals are above threshold
- **THEN** the system SHALL use the policy-defined default `info_density`

### Requirement: Emotional timing
The system SHALL consider the user's emotional trajectory and behavioral rhythm when calibrating intervention timing.

#### Scenario: Post-recovery user gets gentler intervention
- **WHEN** a user's trajectory shows a recovery pattern (improving momentum) AND `recovery_compatibility` signals are active
- **THEN** the intervention strength SHALL be reduced by 0.1-0.2 to avoid disrupting recovery momentum

#### Scenario: High-momentum user gets stronger intervention
- **WHEN** a user has positive momentum (> 0.3) AND `exploration_tendency` signal is above threshold
- **THEN** the intervention strength SHALL be increased by 0.1 to capitalize on activation

### Requirement: Choice reduction for hesitant users
The adaptive intervention SHALL implement choice reduction by defaulting to top-1 recommendation for users with high hesitation tendency and choice overload sensitivity.

#### Scenario: Maximum choice reduction
- **WHEN** a user has `hesitation_tendency` > 0.7 AND `choice_overload_sensitivity` > 0.7 AND confidence > 0.5
- **THEN** the system SHALL set `info_density` to 1 and increase empathy_weight by 0.1

#### Scenario: Partial choice reduction
- **WHEN** only one of `hesitation_tendency` or `choice_overload_sensitivity` is above threshold
- **THEN** the system SHALL reduce `info_density` by 1 from the policy default (minimum 1)

### Requirement: Adaptive intervention wraps existing dial
`AdaptiveInterventionDial` SHALL extend the existing `InterventionDial.calibrate()` function. When no preference data is available, it SHALL produce identical output to the base dial.

#### Scenario: Cold start identical to base dial
- **WHEN** the user has no preference signals above threshold
- **THEN** the adaptive dial output SHALL be identical to `InterventionDial.calibrate()`

#### Scenario: Warm user gets adjusted calibration
- **WHEN** the user has 3+ preference signals above confidence 0.3
- **THEN** the adaptive dial SHALL adjust strength, info_density, and empathy/action weights based on preference signals

### Requirement: Intervention fatigue protection
The adaptive intervention SHALL include a fatigue protection mechanism that reduces intervention frequency when the user consistently ignores recommendations.

#### Scenario: Repeated dismissal triggers cooldown
- **WHEN** a user has dismissed 3+ consecutive recommendations across sessions
- **THEN** the system SHALL reduce intervention strength by 0.2 and set a minimum cooldown of 1 session before next intervention

#### Scenario: Cooldown resets on positive engagement
- **WHEN** a user engages positively with a recommendation (visit, save, dwell > 10s)
- **THEN** the dismissal counter SHALL reset and cooldown SHALL be cleared

### Requirement: Adaptive intervention wraps existing dial
`AdaptiveInterventionDial.calibrate()` SHALL receive the intent-modified PolicyDecision (post `apply_intent_modifier()`), ensuring intent-aware policy adjustments propagate to the intervention profile.

#### Scenario: Intent-modified policy flows to adaptive dial
- **WHEN** apply_intent_modifier() downgrades policy from direct_suggestion to neutral_suggestion due to STAY intent
- **THEN** AdaptiveInterventionDial.calibrate() SHALL receive the downgraded neutral_suggestion policy and calibrate accordingly (info_density=2, balanced empathy/action)

#### Scenario: Cold start with intent modifier identical to base
- **WHEN** the user has no preference signals above threshold AND intent is UNKNOWN
- **THEN** the adaptive dial output SHALL be identical to the base dial (no regression)

### Requirement: Intent modifier runs before adaptive dial
The pipeline SHALL execute apply_intent_modifier() BEFORE calibrate() is called, ensuring the adaptive dial receives the final policy decision.

#### Scenario: Execution order guarantee
- **WHEN** the pipeline executes behavior control steps
- **THEN** execution order SHALL be: select_policy() → apply_intent_modifier() → calibrate()

#### Scenario: Adaptive dial sees intent-adjusted policy
- **WHEN** intent modifier changes the policy
- **THEN** calibrate() SHALL receive the modified PolicyDecision, not the original
