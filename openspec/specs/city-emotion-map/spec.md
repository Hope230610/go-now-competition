## ADDED Requirements

### Requirement: City → Zone → Place geographic hierarchy
The City Emotion Map SHALL organize emotional intelligence at three geographic levels: City (top-level administrative boundary), Zone (neighborhood/district with shared atmosphere character, 500m-3km radius), and Place (individual POI, existing). Each level carries aggregate emotional statistics.

#### Scenario: Zone defined by atmosphere clustering
- **WHEN** a set of places within 1km share the same dominant atmosphere group (≥60% of places) with high inter-place atmosphere similarity (≥0.7)
- **THEN** these places form a Zone with that atmosphere as its zone_character

#### Scenario: Zone boundary refinement
- **WHEN** a zone's atmosphere homogeneity drops below 0.5 (too many diverse places)
- **THEN** the zone is split into sub-zones based on spatial clustering of atmosphere types

#### Scenario: Place inherits zone context
- **WHEN** a new place is added within an existing zone
- **THEN** it inherits the zone's default atmosphere as a starting classification with confidence 0.4 (low, awaiting individual classification)

### Requirement: Aggregate emotion-need-scene-outcome flows
At city and zone levels, the system SHALL maintain aggregate flow statistics: for each (time_of_day, emotion, need) tuple, track which scenes are selected and what outcomes result. Flows are computed from ≥50 anonymized sessions.

#### Scenario: Zone flow computed
- **WHEN** zone "Sanlitun" has 200 sessions between 18:00-22:00 on Fridays
- **THEN** the flow captures: excitement→exploration→social_hub (45%), excitement→release→active_outdoor (30%), stress→recovery→quiet_cafe (25%), with average outcome scores per path

#### Scenario: Flow used for discovery
- **WHEN** a user in Sanlitun on Friday evening expresses excitement
- **THEN** the system can reference the zone flow: "这个区域的人在周五晚上兴奋时，最常选择社交空间，而且85%都表示满意"

#### Scenario: Below threshold flow
- **WHEN** a zone has <50 sessions for a time-emotion combination
- **THEN** no flow is computed; the system falls back to city-level flow data

### Requirement: City-level emotional rhythm
Each city SHALL have an emotional rhythm model capturing how collective emotional patterns shift across: time of day (24h cycle), day of week (7-day cycle), and season (12-month cycle). Rhythms are computed from ≥30 days of aggregated data.

#### Scenario: Weekday morning stress pattern
- **WHEN** Beijing's emotional rhythm shows 40% of morning sessions (07:00-09:00) on weekdays are stress-dominant
- **THEN** the city rhythm model marks this time slot as "high_stress_period" with dominant need recovery=0.5

#### Scenario: Weekend evening exploration pattern
- **WHEN** Shanghai's emotional rhythm shows 35% of evening sessions (19:00-22:00) on weekends are excitement-dominant
- **THEN** the city rhythm model marks this time slot as "high_exploration_period" with dominant need exploration=0.4

#### Scenario: Seasonal shift detected
- **WHEN** winter months show 25% increase in indoor-scene selection vs summer across all cities
- **THEN** the seasonal modifier is applied to all city rhythms, reducing outdoor scene weights by 0.15 in winter

### Requirement: Zone atmosphere signature
Each zone SHALL maintain an atmosphere signature — a weighted distribution of atmosphere types within its boundary. The signature evolves from place classifications and user behavior data.

#### Scenario: Zone signature computed
- **WHEN** zone "Nanluoguxiang" has 40 places: 15 classified as "creative_buzz" (exploration), 10 as "heritage_quiet" (safety), 8 as "artisan_social" (connection), 7 as "tourist_energy" (release)
- **THEN** the zone signature is: exploration=0.375, safety=0.25, connection=0.20, release=0.175

#### Scenario: Signature drift detection
- **WHEN** a zone's atmosphere signature shifts by >0.2 in any dimension over 3 months
- **THEN** a drift alert is logged; the zone may need boundary re-evaluation or new place classifications

### Requirement: Privacy-preserving aggregation
All City Emotion Map data SHALL be aggregated with privacy guarantees: minimum aggregation threshold (50 sessions per cell), temporal smoothing (7-day rolling window), and no individual session data exposed at any geographic level.

#### Scenario: Small zone protection
- **WHEN** a zone has only 30 sessions in the aggregation window
- **THEN** no zone-level statistics are published; the zone's data rolls up to the city level only

#### Scenario: Temporal smoothing prevents spikes
- **WHEN** a single day has an unusual emotional spike (e.g., holiday effect)
- **THEN** the 7-day rolling window smooths the spike, preventing the zone signature from lurching
