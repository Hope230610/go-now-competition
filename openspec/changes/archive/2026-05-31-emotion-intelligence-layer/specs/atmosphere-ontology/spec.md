## ADDED Requirements

### Requirement: Atmosphere taxonomy hierarchy
The system SHALL define a 2-level atmosphere taxonomy in `openspec/emotion_space/atmosphere_taxonomy.yaml`: Level 1 (5 groups: safety, release, exploration, connection, observation) and Level 2 (20-30 specific atmospheres with spatial-temporal properties).

#### Scenario: Specific atmosphere resolution
- **WHEN** a place is classified with atmosphere group "safety"
- **THEN** Level 2 resolution determines specific atmosphere: "cozy_enclosure" (indoor, warm lighting, low stimulation) vs "natural_shelter" (outdoor but protected, nature sounds)

#### Scenario: Atmosphere group fallback
- **WHEN** a place cannot be classified to Level 2
- **THEN** the Level 1 group is used with a confidence penalty of 0.15

### Requirement: Temporal atmosphere modifiers
Atmosphere classifications SHALL be modified by time_of_day and season. Each atmosphere has temporal behavior defined in the taxonomy YAML.

#### Scenario: Night modification
- **WHEN** a park's base atmosphere is "natural_shelter" (observation group)
- **THEN** at night (22:00-06:00), the atmosphere shifts to "dark_enclosure" with reduced safety_weight and increased isolation_feeling

#### Scenario: Seasonal modification
- **WHEN** a rooftop cafe's base atmosphere is "open_comfort" (safety group)
- **THEN** in winter, the atmosphere shifts to "seasonal_restriction" with reduced valence_affinity (-0.2) and increased physical_demand

### Requirement: Weather atmosphere modifiers
Atmosphere classifications SHALL be modified by current weather conditions. Weather impact profiles are defined per atmosphere type.

#### Scenario: Rain modifier on outdoor space
- **WHEN** an outdoor garden has atmosphere "natural_shelter" and current weather is "rainy"
- **THEN** the atmosphere shifts to "weather_shelter" with increased recovery_alignment and decreased accessibility_confidence

#### Scenario: Extreme heat modifier
- **WHEN** any outdoor space has weather "extreme_heat" (>35°C)
- **THEN** outdoor atmosphere valence_affinity is reduced by 0.3 and the system prefers indoor alternatives

### Requirement: Composite atmosphere for multi-zone places
Large places with multiple zones (shopping malls, university campuses, park complexes) SHALL support composite atmosphere definitions: a primary atmosphere for the overall place and secondary atmospheres for specific zones.

#### Scenario: Mall with composite atmosphere
- **WHEN** a shopping mall is classified
- **THEN** primary atmosphere is "social_buzz" (connection group), but the bookstore zone has secondary "quiet_nook" (safety group) and the food court has secondary "communal_energy" (connection group)

#### Scenario: Zone-level atmosphere used in matching
- **WHEN** a user needs recovery atmosphere and the mall's primary is connection
- **THEN** the system checks secondary atmospheres and can recommend the bookstore zone specifically

### Requirement: Atmosphere confidence model
Each atmosphere classification SHALL carry a confidence score based on: data_source (manual > feedback > inferred > default), observation_count, and classification_agreement (if multiple sources agree).

#### Scenario: High confidence from multiple sources
- **WHEN** a place has atmosphere classified by manual labeling (0.9), user feedback (0.85), and category inference (0.7)
- **THEN** composite confidence = 0.95 (agreement bonus)

#### Scenario: Low confidence from single inference
- **WHEN** a newly added place has only category inference (0.6)
- **THEN** atmosphere confidence = 0.55 (single source, no agreement bonus)
