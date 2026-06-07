## ADDED Requirements

### Requirement: Scene lifecycle management
Each scene SHALL have a lifecycle state: draft → validated → active → evolving → deprecated → removed. State transitions are governed by usage metrics and outcome quality.

#### Scenario: Scene promoted from draft to active
- **WHEN** a new scene candidate has been validated against taxonomy_rules (TAX-001 through TAX-006) and has ≥50 selections in shadow mode with outcome quality ≥ baseline
- **THEN** the scene transitions from draft to active and becomes available for recommendations

#### Scenario: Scene deprecated from low usage
- **WHEN** an active scene has <10 selections in 90 days and outcome quality < baseline - 0.1
- **THEN** the scene transitions to deprecated with a 30-day grace period before removal

#### Scenario: Scene evolving from outcome data
- **WHEN** an active scene's outcome quality improves by ≥0.15 after graph weight adjustments
- **THEN** the scene transitions to evolving, triggering a review of its archetype mappings and atmosphere requirements

### Requirement: Data-driven scene discovery
The system SHALL analyze place clustering patterns to discover potential new scene types. When a cluster of ≥20 places shares common emotional outcomes but does not match any existing scene above 0.6 affinity, a candidate scene is proposed.

#### Scenario: New scene discovered from clustering
- **WHEN** 25 places in a city share: moderate stimulation + solo_friendly social + neutral recovery + creative activity tags, and none match existing scenes above 0.6
- **THEN** candidate scene "creative_solitude" is proposed with draft status and enters shadow observation

#### Scenario: False positive cluster rejected
- **WHEN** a cluster of 15 places has inconsistent outcome quality (standard deviation > 0.3)
- **THEN** no scene candidate is proposed; the cluster is logged for future monitoring

### Requirement: Cross-city scene adaptation
Scenes SHALL have a universal core definition and city-local adaptations. City-local adaptations are learned from city-specific behavioral data.

#### Scenario: Universal scene with local adaptation
- **WHEN** scene "quiet_cafe" exists universally with stimulation=calm
- **THEN** in Chengdu, the local adaptation adds "tea_house" as a high-affinity place type and adjusts atmosphere to include "communal_quiet" (unique to Chengdu tea culture)

#### Scenario: City-specific scene
- **WHEN** a city has ≥30 places matching a pattern that doesn't exist in other cities
- **THEN** a city-local scene is proposed (e.g., "night_market_wandering" in Taipei) with city scope restricted to that city

### Requirement: Seasonal scene variants
Scenes SHALL support seasonal modifiers that adjust their parameters based on season/weather patterns.

#### Scenario: Summer outdoor scene adjustment
- **WHEN** scene "active_outdoor" is matched in summer with temperature > 33°C
- **THEN** the seasonal variant reduces physical_demand tolerance and adds water_proximity as a positive scoring factor

#### Scenario: Winter indoor bias
- **WHEN** scene "slow_walk" is matched in winter with temperature < 5°C
- **THEN** the seasonal variant increases indoor_affinity and shortens max_duration constraint

### Requirement: Scene evolution feedback loop
Scene parameters SHALL evolve based on aggregate outcome data. The evolution loop runs monthly and adjusts: atmosphere_requirements weights, need_dimensions scores, and archetype bridge coverage values.

#### Scenario: Monthly scene evolution
- **WHEN** monthly analysis shows that scene "cultural_exploration" has 20% higher outcomes when the place has atmosphere "intellectual_stimulation" vs "visual_beauty"
- **THEN** atmosphere_requirements weight for "intellectual_stimulation" increases by delta ≤ 0.05 and "visual_beauty" decreases by delta ≤ 0.05

#### Scenario: Evolution bounded by governance
- **WHEN** a scene evolution would change the dominant atmosphere group (from exploration to connection)
- **THEN** the change is blocked and flagged for human review — scene identity must not drift beyond its orientation
