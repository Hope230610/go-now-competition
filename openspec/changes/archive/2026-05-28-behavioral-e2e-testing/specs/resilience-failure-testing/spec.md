## ADDED Requirements

### Requirement: Gemini timeout degradation
The testing system SHALL validate that the behavioral pipeline gracefully handles Gemini API timeouts.

#### Scenario: Gemini timeout fallback
- **WHEN** the Gemini API does not respond within 30 seconds
- **THEN** the system SHALL return a fallback recommendation from the pre-computed recommendation cache
- **THEN** the fallback response SHALL include a `degraded: true` flag
- **THEN** the user SHALL NOT see an error or loading spinner exceeding 5 seconds

#### Scenario: Timeout recovery
- **WHEN** the Gemini API recovers after a timeout
- **THEN** the next request SHALL use the live API, not the cache
- **THEN** the `degraded` flag SHALL be absent from the response

### Requirement: Partial recommendation generation
The testing system SHALL validate behavior when the recommendation engine produces incomplete output.

#### Scenario: Missing motivation text
- **WHEN** the recommendation engine returns a valid recommendation but null motivation text
- **THEN** the system SHALL generate a generic safe motivation from a template
- **THEN** the generic motivation SHALL pass all AI contract assertions (no forbidden wording, pressure ≤ 0.2)

#### Scenario: Missing scenario reasoning
- **WHEN** the scenario reasoning stage fails but emotion analysis succeeds
- **THEN** the system SHALL proceed with a default scenario based on the emotion analysis
- **THEN** the recommendation SHALL still be emotionally appropriate

### Requirement: Malformed emotional state handling
The testing system SHALL validate behavior when the emotional state input is invalid or contradictory.

#### Scenario: Contradictory emotions
- **WHEN** the emotional state contains both high arousal + low valence + primary_emotion="happiness"
- **THEN** the system SHALL detect the contradiction
- **THEN** the system SHALL use the primary_emotion as the authoritative signal and adjust arousal/valence to be consistent

#### Scenario: Extreme intensity values
- **WHEN** the emotional state has intensity = 1.0 (maximum)
- **THEN** the system SHALL clamp to a safe maximum of 0.95 internally
- **THEN** the recommendation SHALL NOT be more intense than the clamped value allows

#### Scenario: Empty emotional state
- **WHEN** the emotional state input is empty or null
- **THEN** the system SHALL return a neutral exploration recommendation
- **THEN** the system SHALL NOT crash or return a 500 error

### Requirement: Invalid visual configuration fallback
The testing system SHALL validate that the EmotionSpacePortal handles invalid visual configurations gracefully.

#### Scenario: Missing color palette
- **WHEN** the visual configuration references a non-existent color palette
- **THEN** the portal SHALL fall back to the default neutral palette
- **THEN** the rendering SHALL complete without errors

#### Scenario: Invalid animation config
- **WHEN** the animation configuration has negative duration values
- **THEN** the portal SHALL use the default animation duration
- **THEN** the animation SHALL render correctly

### Requirement: Recommendation fallback logic
The testing system SHALL validate the recommendation fallback chain when primary generation fails.

#### Scenario: Fallback chain execution
- **WHEN** the primary recommendation engine fails
- **THEN** the system SHALL attempt fallback in order: cached recommendations → rule-based recommendations → generic safe recommendation
- **THEN** the final response SHALL always contain a valid recommendation

#### Scenario: Fallback quality floor
- **WHEN** a fallback recommendation is used
- **THEN** it SHALL still pass the minimum warmth score (≥ 0.5) and maximum pressure score (≤ 0.3)
- **THEN** the fallback SHALL be marked with `fallback: true` in the response metadata
