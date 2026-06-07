## MODIFIED Requirements

### Requirement: Adaptive intervention wraps existing dial
`AdaptiveInterventionDial.calibrate()` SHALL receive the intent-modified PolicyDecision (post `apply_intent_modifier()`), ensuring intent-aware policy adjustments propagate to the intervention profile.

#### Scenario: Intent-modified policy flows to adaptive dial
- **WHEN** apply_intent_modifier() downgrades policy from direct_suggestion to neutral_suggestion due to STAY intent
- **THEN** AdaptiveInterventionDial.calibrate() SHALL receive the downgraded neutral_suggestion policy and calibrate accordingly (info_density=2, balanced empathy/action)

#### Scenario: Cold start with intent modifier identical to base
- **WHEN** the user has no preference signals above threshold AND intent is UNKNOWN
- **THEN** the adaptive dial output SHALL be identical to the base dial (no regression)

## ADDED Requirements

### Requirement: Intent modifier runs before adaptive dial
The pipeline SHALL execute apply_intent_modifier() BEFORE calibrate() is called, ensuring the adaptive dial receives the final policy decision.

#### Scenario: Execution order guarantee
- **WHEN** the pipeline executes behavior control steps
- **THEN** execution order SHALL be: select_policy() → apply_intent_modifier() → calibrate()

#### Scenario: Adaptive dial sees intent-adjusted policy
- **WHEN** intent modifier changes the policy
- **THEN** calibrate() SHALL receive the modified PolicyDecision, not the original
