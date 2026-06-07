## ADDED Requirements

### Requirement: SceneProfile data model
The system SHALL define a `SceneProfile` frozen dataclass with exactly 5 float dimensions, each normalized to 0.0–1.0: `quiet_score`, `recovery_score`, `social_score`, `novelty_score`, `energy_score`.

#### Scenario: SceneProfile fields
- **WHEN** a SceneProfile is constructed for scene type "quiet_cafe"
- **THEN** it SHALL contain: quiet_score (float 0.0-1.0), recovery_score (float 0.0-1.0), social_score (float 0.0-1.0), novelty_score (float 0.0-1.0), energy_score (float 0.0-1.0)

#### Scenario: Frozen dataclass immutability
- **WHEN** a SceneProfile instance is created
- **THEN** all fields SHALL be immutable (frozen dataclass)

### Requirement: Scene profile registry
The system SHALL maintain a static registry mapping scene type strings to SceneProfile instances. The registry SHALL cover at least 12 core scene types: quiet_cafe, park_bench, bookstore, river_walk, viewpoint, art_space, indie_shop, market, nature_trail, spa, community_space, open_square.

#### Scenario: Registry lookup for known scene
- **WHEN** the registry is queried for "quiet_cafe"
- **THEN** it SHALL return a SceneProfile with quiet_score >= 0.8 and social_score <= 0.3

#### Scenario: Registry lookup for unknown scene
- **WHEN** the registry is queried for an unknown scene type
- **THEN** it SHALL return a default SceneProfile with all dimensions at 0.5

#### Scenario: Park bench profile
- **WHEN** the registry is queried for "park_bench"
- **THEN** the SceneProfile SHALL have quiet_score >= 0.7, recovery_score >= 0.7, energy_score <= 0.3

#### Scenario: Art space profile
- **WHEN** the registry is queried for "art_space"
- **THEN** the SceneProfile SHALL have novelty_score >= 0.8, energy_score >= 0.5

### Requirement: Scene-to-RecoveryGoal affinity scoring
The system SHALL compute an affinity score between a SceneProfile and a RecoveryGoal by weighting the scene's dimensions according to the goal's requirements. The score SHALL be normalized to 0.0–1.0.

#### Scenario: High affinity match
- **WHEN** a quiet_cafe profile (quiet=0.9, recovery=0.8, social=0.2, novelty=0.3, energy=0.2) is scored against RESTORE_ENERGY
- **THEN** the affinity score SHALL be >= 0.7

#### Scenario: Low affinity mismatch
- **WHEN** a market profile (quiet=0.1, recovery=0.2, social=0.8, novelty=0.9, energy=0.7) is scored against REDUCE_STIMULATION
- **THEN** the affinity score SHALL be <= 0.3

#### Scenario: Goal dimension weights
- **WHEN** scoring against RESTORE_ENERGY
- **THEN** the dimension weights SHALL prioritize: quiet_score (0.3), recovery_score (0.3), energy_score (0.2, inverted), social_score (0.1, inverted), novelty_score (0.1)

### Requirement: SceneProfile integration with stop_scene_mapping
The system SHALL enrich the existing `STOP_SCENE_MAP` with SceneProfile lookups. When a stop type maps to scene_ids, the system SHALL retrieve the SceneProfile for each scene_id to enable profile-based scoring.

#### Scenario: Stop type with profile enrichment
- **WHEN** stop_type "rest" maps to scene_ids ["quiet_recovery", "solo_rest", "cafe_ambient"]
- **THEN** each scene_id SHALL have its SceneProfile retrieved from the registry for scoring

#### Scenario: Scene ID without profile
- **WHEN** a scene_id from STOP_SCENE_MAP is not in the SceneProfile registry
- **THEN** the system SHALL use the default profile (all dimensions 0.5) and log a warning
