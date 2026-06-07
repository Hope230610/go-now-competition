## ADDED Requirements

### Requirement: Anonymized cross-user behavioral pattern aggregation
The system SHALL aggregate behavioral patterns across users with full anonymization. Individual user identifiers are stripped; only pattern signatures (emotion→need→scene→outcome flows) are retained. Aggregation requires minimum cohort size of 50 users.

#### Scenario: Population pattern extracted
- **WHEN** 200 users in a city show pattern: "fatigue" (intensity 6+) → "recovery" need → "quiet_cafe" scene → positive outcome (68% rate)
- **THEN** this pattern is stored as a population archetype with confidence 0.68, cohort_size 200, and city scope

#### Scenario: Below cohort threshold
- **WHEN** 30 users show a distinct pattern
- **THEN** the pattern is logged but not promoted to a population archetype; it awaits additional data to reach 50-user threshold

#### Scenario: Individual behavior never exposed
- **WHEN** aggregation processes raw behavior events
- **THEN** all user_id fields are replaced with anonymous cohort_ids; no individual trajectory is reconstructable from aggregated data

### Requirement: Population-level need distribution by context
The system SHALL compute population need distributions for each (city, time_of_day, day_of_week, emotion) context tuple. These distributions inform cold-start recommendations and city-level intelligence.

#### Scenario: Morning CBD distribution
- **WHEN** context is (Beijing, 08:00, weekday, stress) with 500+ data points
- **THEN** the distribution is: recovery=0.55, exploration=0.15, connection=0.10, release=0.20 — this becomes the cold-start default for new users in this context

#### Scenario: Weekend evening distribution
- **WHEN** context is (Shanghai, 20:00, Saturday, excitement) with 300+ data points
- **THEN** the distribution is: exploration=0.40, connection=0.35, release=0.20, recovery=0.05 — very different from weekday morning

### Requirement: Behavioral archetype discovery
The system SHALL discover behavioral archetypes by clustering users' emotion→action patterns over time. Archetypes represent recurring behavioral strategies (e.g., "stress walkers" who always choose outdoor walks when stressed).

#### Scenario: Archetype discovered from clustering
- **WHEN** analysis of 500+ users reveals a cluster of users who: (1) choose outdoor spaces 80% of the time when stressed, (2) have above-average physical_demand tolerance, (3) show positive outcomes from movement
- **THEN** archetype "stress_walker" is proposed with archetype signature and outcome statistics

#### Scenario: Archetype used for recommendations
- **WHEN** a returning user's history matches "stress_walker" archetype at 0.7 affinity
- **THEN** the recommendation pipeline boosts outdoor walk scene scores by the affinity factor

#### Scenario: Archetype privacy
- **WHEN** archetypes are published
- **THEN** they contain only aggregated pattern signatures, no individual user data, no identifying information

### Requirement: Population outcome benchmarking
The system SHALL compute population-level outcome benchmarks per (emotion, scene, city) tuple. These benchmarks enable "people feeling like you usually enjoy this" explanations.

#### Scenario: Outcome benchmark for explanation
- **WHEN** recommending a quiet cafe to a fatigued user in Beijing
- **THEN** the explainability layer can cite: "在北京，和你一样感到疲惫的人去安静咖啡馆后，78%的情绪有所改善" (from population benchmark: 78% positive outcome rate)

#### Scenario: Below-sample benchmark
- **WHEN** a (emotion, scene, city) tuple has <30 outcome data points
- **THEN** no benchmark citation is generated; the system falls back to generic explanation
