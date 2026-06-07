## ADDED Requirements

### Requirement: Three-level emotion hierarchy
The system SHALL define a three-level emotion ontology: Level 1 (base emotions, 7 canonical), Level 2 (sub-emotions, 20-30), Level 3 (compound emotions, data-discovered). All levels are defined in `openspec/emotion/emotion_ontology.yaml`.

#### Scenario: Sub-emotion resolution
- **WHEN** the AI analysis identifies primary_emotion "fatigue" with sub_emotion "social_fatigue"
- **THEN** the system loads the cognitive profile from Level 2, which inherits from Level 1 "fatigue" but overrides social_tolerance to "none" (stricter than base "minimal")

#### Scenario: Compound emotion expression
- **WHEN** the AI analysis identifies a state with fatigue (0.7) + loneliness (0.5) as co-occurring
- **THEN** the system matches compound emotion "drained_connection" and loads its blended cognitive profile (recovery_weight: 0.6, connection_weight: 0.4)

#### Scenario: Graceful degradation to base
- **WHEN** the AI identifies an unrecognized sub-emotion label
- **THEN** the system falls back to the Level 1 base emotion's cognitive profile with a confidence penalty of 0.2

### Requirement: Sub-emotion cognitive profile inheritance with overrides
Each Level 2 sub-emotion SHALL inherit all 7 cognitive dimensions from its Level 1 parent and MAY override specific dimensions. Overrides are defined per sub-emotion in the ontology YAML.

#### Scenario: Override enforcement
- **WHEN** sub_emotion "mental_fatigue" defines energy_level override to "depleted" (parent "fatigue" is "low")
- **THEN** the cognitive resolution pipeline uses "depleted" for energy_level and "low" (inherited) for all other dimensions

#### Scenario: No overrides
- **WHEN** sub_emotion "physical_fatigue" defines no overrides
- **THEN** all 7 cognitive dimensions are identical to parent "fatigue"

### Requirement: Compound emotion discovery from co-occurrence
The system SHALL track emotion co-occurrence patterns across sessions. When two Level 1 emotions co-occur above threshold (N≥100 sessions, co-occurrence rate ≥ 0.15), the system SHALL propose a candidate compound emotion.

#### Scenario: Candidate compound proposed
- **WHEN** "stress" and "excitement" co-occur in 180 sessions out of 1000 total (rate 0.18)
- **THEN** the system proposes compound emotion "anxious_anticipation" with blended cognitive profile and enters it into shadow observation period

#### Scenario: Below threshold
- **WHEN** "sadness" and "excitement" co-occur in 30 sessions out of 1000 (rate 0.03)
- **THEN** no compound emotion is proposed; co-occurrence is logged for future monitoring

### Requirement: 4-tier continuous intensity modulation
Emotion intensity SHALL be modulated on a continuous 4-tier scale replacing the current 2-tier system. Tiers: mild (1-3), moderate (4-5), significant (6-7), severe (8-10). Within each tier, modulation is linearly interpolated.

#### Scenario: Mild intensity
- **WHEN** intensity = 2 for emotion "stress"
- **THEN** cognitive profile shifts: energy_level increases by 0.2 (normalized), decision_tolerance increases by 0.15, recovery_need decreases by 0.1

#### Scenario: Severe intensity
- **WHEN** intensity = 9 for emotion "sadness"
- **THEN** cognitive profile shifts: energy_level decreases by 0.4 (two levels), recovery_need becomes "critical", decision_tolerance becomes "minimal"

#### Scenario: Continuous interpolation within tier
- **WHEN** intensity changes from 6 to 7 (both "significant" tier)
- **THEN** the modulation factor interpolates linearly from 0.6 to 0.8 within the tier range

### Requirement: Temporal emotion variants
The system SHALL recognize that the same base emotion manifests differently at different times of day. Temporal variants modify cognitive profiles based on time_of_day context.

#### Scenario: Night fatigue
- **WHEN** emotion "fatigue" is identified at 23:00
- **THEN** the temporal variant "night_fatigue" activates, further reducing stimulation_tolerance to "minimal" and increasing recovery_need weight by 0.2

#### Scenario: Morning fatigue
- **WHEN** emotion "fatigue" is identified at 08:00
- **THEN** the temporal variant "morning_fatigue" activates, which has mild exploration_affinity (caffeine-driven) not present in generic fatigue
