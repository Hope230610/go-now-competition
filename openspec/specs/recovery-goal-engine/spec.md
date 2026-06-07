## ADDED Requirements

### Requirement: RecoveryGoal enum definition
The system SHALL define a `RecoveryGoal` enum with exactly 5 values: `RESTORE_ENERGY`, `REDUCE_STIMULATION`, `LIGHT_SOCIAL`, `RELEASE_PRESSURE`, `SEEK_NOVELTY`. Each goal SHALL have a Chinese display label and a description of the recovery intent.

#### Scenario: RecoveryGoal enum completeness
- **WHEN** the RecoveryGoal enum is imported
- **THEN** it SHALL contain exactly 5 members with string values: "restore_energy", "reduce_stimulation", "light_social", "release_pressure", "seek_novelty"

#### Scenario: RecoveryGoal display labels
- **WHEN** a RecoveryGoal is rendered for UI display
- **THEN** each goal SHALL have a Chinese label: RESTORE_ENERGY→"恢复能量", REDUCE_STIMULATION→"降低刺激", LIGHT_SOCIAL→"轻度社交", RELEASE_PRESSURE→"释放压力", SEEK_NOVELTY→"寻找新鲜"

### Requirement: Emotion-to-RecoveryGoal mapping
The system SHALL map emotion tags to RecoveryGoal values. The mapping SHALL cover at least the 7 base emotions from the emotion taxonomy: fatigue, stress, boredom, sadness, excitement, loneliness, restlessness.

#### Scenario: Fatigue maps to RESTORE_ENERGY
- **WHEN** the primary emotion is "fatigue" (or "tired", "exhausted")
- **THEN** the RecoveryGoal SHALL be RESTORE_ENERGY

#### Scenario: Anxiety maps to REDUCE_STIMULATION
- **WHEN** the primary emotion is "anxiety" (or "overwhelmed", "overstimulated")
- **THEN** the RecoveryGoal SHALL be REDUCE_STIMULATION

#### Scenario: Boredom maps to SEEK_NOVELTY
- **WHEN** the primary emotion is "boredom" (or "bored", "restless")
- **THEN** the RecoveryGoal SHALL be SEEK_NOVELTY

#### Scenario: Stress maps to RELEASE_PRESSURE
- **WHEN** the primary emotion is "stress" (or "pressure", "tense")
- **THEN** the RecoveryGoal SHALL be RELEASE_PRESSURE

#### Scenario: Loneliness maps to LIGHT_SOCIAL
- **WHEN** the primary emotion is "loneliness" (or "lonely", "isolated")
- **THEN** the RecoveryGoal SHALL be LIGHT_SOCIAL

#### Scenario: Sadness maps to RESTORE_ENERGY
- **WHEN** the primary emotion is "sadness" (or "low_mood", "down")
- **THEN** the RecoveryGoal SHALL be RESTORE_ENERGY

#### Scenario: Unknown emotion fallback
- **WHEN** the emotion tag is not in the predefined mapping
- **THEN** the RecoveryGoal SHALL default to RESTORE_ENERGY

### Requirement: RecoveryGoal-to-scene-type affinity
The system SHALL define an affinity matrix mapping each RecoveryGoal to a ranked list of compatible scene types with affinity scores (0.0–1.0). The affinity score SHALL reflect how well a scene type supports the recovery goal.

#### Scenario: RESTORE_ENERGY scene affinity
- **WHEN** the RecoveryGoal is RESTORE_ENERGY
- **THEN** the top scene types SHALL be: quiet_cafe (0.9), park_bench (0.85), bookstore (0.8), river_walk (0.75)

#### Scenario: SEEK_NOVELTY scene affinity
- **WHEN** the RecoveryGoal is SEEK_NOVELTY
- **THEN** the top scene types SHALL be: art_space (0.9), market (0.85), indie_shop (0.8), viewpoint (0.75)

#### Scenario: Scene type not in affinity matrix
- **WHEN** a scene type is not listed for a given RecoveryGoal
- **THEN** the affinity score SHALL default to 0.3

### Requirement: RecoveryGoal resolution from EmotionNeedResult
The system SHALL resolve a RecoveryGoal from an existing `EmotionNeedResult` by mapping the `need` field to the corresponding goal. This ensures backward compatibility with the existing emotion→need→sequence pipeline.

#### Scenario: Resolution from existing need field
- **WHEN** EmotionNeedResult has need="recover"
- **THEN** the resolved RecoveryGoal SHALL be RESTORE_ENERGY

#### Scenario: Resolution from release need
- **WHEN** EmotionNeedResult has need="release"
- **THEN** the resolved RecoveryGoal SHALL be RELEASE_PRESSURE

#### Scenario: Resolution from stimulate need
- **WHEN** EmotionNeedResult has need="stimulate"
- **THEN** the resolved RecoveryGoal SHALL be SEEK_NOVELTY
