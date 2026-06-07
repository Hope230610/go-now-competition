## ADDED Requirements

### Requirement: Adaptive scoring wraps base scoring
The system SHALL provide `AdaptiveScoringService` that wraps the existing `ScoringService`. When preference data is insufficient, `AdaptiveScoringService` SHALL delegate to the base scoring with fixed weights.

#### Scenario: Cold start uses fixed weights
- **WHEN** the user has a `PreferenceProfile` with zero signals above confidence threshold 0.3
- **THEN** the adaptive scoring SHALL produce identical results to the base `ScoringService`

#### Scenario: Warm user gets preference-modulated weights
- **WHEN** the user has 5+ signals above confidence threshold 0.3
- **THEN** the adaptive scoring SHALL adjust scoring component weights based on preference signals

### Requirement: Preference affinity dimension
The adaptive scoring SHALL add a `preference_affinity` dimension that measures how well a candidate archetype aligns with the user's preference profile.

#### Scenario: High affinity candidate
- **WHEN** a candidate archetype's activity_type matches the user's highest-affinity environment signal (confidence > 0.5)
- **THEN** `preference_affinity` SHALL be 0.7-1.0 based on signal strength

#### Scenario: Low affinity candidate
- **WHEN** a candidate archetype's activity_type contradicts the user's preference signals
- **THEN** `preference_affinity` SHALL be 0.1-0.3

#### Scenario: No preference data defaults to neutral
- **WHEN** the user has no environment preference signals
- **THEN** `preference_affinity` SHALL default to 0.5

### Requirement: Behavioral alignment dimension
The adaptive scoring SHALL add a `behavioral_alignment` dimension that measures whether the candidate archetype aligns with the user's decision style and recovery patterns.

#### Scenario: Exploration-aligned candidate for explorer
- **WHEN** a user has high `exploration_tendency` (value > 0.6, confidence > 0.4) and the candidate is a novel/archetype not recently visited
- **THEN** `behavioral_alignment` SHALL receive a +0.15 boost

#### Scenario: Routine-aligned candidate for routine-seeker
- **WHEN** a user has high `routine_dependence` (value > 0.6) and the candidate matches the user's most-visited archetype
- **THEN** `behavioral_alignment` SHALL receive a +0.15 boost

### Requirement: Recovery compatibility dimension
The adaptive scoring SHALL add a `recovery_compatibility` dimension that scores candidates based on alignment with the user's detected recovery patterns.

#### Scenario: Recovery candidate matches user pattern
- **WHEN** a user has high `solitude_recovery` signal AND current behavioral state is "frozen" or "resistant"
- **THEN** candidates matching low-stimulation profiles SHALL receive `recovery_compatibility` of 0.7-0.9

#### Scenario: Non-recovery state ignores recovery dimension
- **WHEN** the user's behavioral state is "activated" or "exploratory"
- **THEN** `recovery_compatibility` SHALL default to 0.5 regardless of recovery signals

### Requirement: Decision friction dimension
The adaptive scoring SHALL add a `decision_friction` dimension that penalizes candidates likely to increase decision paralysis for users with high hesitation tendency.

#### Scenario: High hesitation with multiple candidates
- **WHEN** a user has high `hesitation_tendency` (value > 0.6) and the scoring is considering 3+ candidates
- **THEN** `decision_friction` SHALL penalize each candidate by -0.05 per additional candidate beyond 2

#### Scenario: Low hesitation不受friction影响
- **WHEN** a user has low `hesitation_tendency` (value < 0.3)
- **THEN** `decision_friction` SHALL be 0.0 for all candidates

### Requirement: Weight modulation is bounded
The adaptive scoring SHALL apply preference-modulated weight adjustments within bounded ranges to prevent extreme behavior.

#### Scenario: Weight adjustment caps
- **WHEN** preference signals suggest increasing emotion_match weight
- **THEN** the adjusted weight SHALL NOT exceed the original weight × 1.5 or drop below original weight × 0.5

#### Scenario: Total weight normalization
- **WHEN** weights are adjusted by preference modulation
- **THEN** all weights SHALL be renormalized to sum to 1.0 (excluding penalty terms)

### Requirement: Confidence-gated modulation
Weight modulation SHALL be gated by preference signal confidence. Low-confidence signals SHALL have minimal impact.

#### Scenario: Below-threshold signal ignored
- **WHEN** a preference signal has confidence < 0.3
- **THEN** that signal SHALL NOT influence any scoring weight

#### Scenario: Gradual modulation with confidence
- **WHEN** a preference signal has confidence between 0.3 and 0.7
- **THEN** the modulation factor SHALL be scaled linearly by `(confidence - 0.3) / 0.4`

### Requirement: Backward compatibility
Adaptive scoring SHALL be opt-in via constructor parameter. Existing callers of `ScoringService` SHALL continue to work without modification.

#### Scenario: Default behavior unchanged
- **WHEN** `AdaptiveScoringService` is instantiated without a `PreferenceProfile`
- **THEN** it SHALL produce results identical to `ScoringService`
