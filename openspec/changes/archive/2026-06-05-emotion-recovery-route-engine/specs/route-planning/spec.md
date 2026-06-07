## MODIFIED Requirements

### Requirement: Emotion-to-recovery-sequence mapping
The system SHALL maintain a mapping from emotion states to recovery sequences. Each recovery sequence defines an ordered list of stop types that represent an emotional recovery arc. The mapping SHALL cover at least: fatigue, stress, boredom, low_mood, anxiety. The system SHALL additionally resolve a formal `RecoveryGoal` from the emotion tag, providing a typed enum instead of loose string-based needs.

#### Scenario: Fatigue recovery sequence
- **WHEN** the user's primary emotion is "fatigue"
- **THEN** the recovery sequence is ["rest", "light_activity", "restorative_environment"] AND the RecoveryGoal is RESTORE_ENERGY

#### Scenario: Stress recovery sequence
- **WHEN** the user's primary emotion is "stress"
- **THEN** the recovery sequence is ["release", "soothe", "pleasure"] AND the RecoveryGoal is RELEASE_PRESSURE

#### Scenario: Boredom recovery sequence
- **WHEN** the user's primary emotion is "boredom"
- **THEN** the recovery sequence is ["explore", "interact", "immerse"] AND the RecoveryGoal is SEEK_NOVELTY

#### Scenario: Unknown emotion fallback
- **WHEN** the user's primary emotion is not in the predefined mapping
- **THEN** the system SHALL use the fallback sequence ["relax", "walk", "enjoy"] AND the RecoveryGoal SHALL be RESTORE_ENERGY

### Requirement: POI candidate retrieval for route stops
The system SHALL retrieve candidate POIs for each stop in the recovery sequence using ScenePlaceMatcher. For each stop type, the system SHALL map stop_type to scene_ids and query ScenePlaceMatcher with limit=5 to get a candidate pool. The system SHALL additionally retrieve SceneProfile data for each candidate scene to enable profile-based scoring.

#### Scenario: Stop-to-scene mapping
- **WHEN** stop_type is "rest" and the primary emotion is "fatigue"
- **THEN** the system SHALL query ScenePlaceMatcher with scene_ids matching "quiet_recovery" or equivalent, and retrieve SceneProfile for each scene

#### Scenario: Candidate pool size
- **WHEN** a route has 3 stops and each stop queries ScenePlaceMatcher with limit=5
- **THEN** the system SHALL have up to 15 candidate POIs to compose routes from, each enriched with SceneProfile data

#### Scenario: Insufficient candidates for a stop
- **WHEN** ScenePlaceMatcher returns fewer than 2 candidates for a stop type
- **THEN** the system SHALL attempt fallback scene_ids for that stop type, and if still insufficient, skip that stop

## ADDED Requirements

### Requirement: Recovery route generator entry point
The system SHALL provide a `RecoveryRouteGenerator` that wraps the existing `RouteBuilder` and `RouteScorer` with recovery-first logic. The generator SHALL accept a RecoveryGoal and produce routes with recovery narrative, recovery goal context, and recovery-first scoring weights.

#### Scenario: Generator produces recovery-framed routes
- **WHEN** RecoveryRouteGenerator is called with emotion="fatigue", user location, and constraints
- **THEN** it SHALL return routes with: recovery_goal="RESTORE_ENERGY", recovery_narrative (per-step descriptions), and scoring using recovery-first weights

#### Scenario: Generator preserves existing route quality
- **WHEN** RecoveryRouteGenerator produces routes
- **THEN** each route SHALL contain the same RoutePlan structure as the existing planner (stops, legs, scores, risk_notes)

### Requirement: Recovery narrative generation
The system SHALL generate a per-step recovery narrative for each route. Each step description SHALL explain WHY this step contributes to emotional recovery, using warm and supportive language. The narrative SHALL be template-based (no LLM calls).

#### Scenario: Fatigue route narrative
- **WHEN** a RESTORE_ENERGY route has steps: quiet_cafe (30min) → park_bench (40min) → river_walk (25min)
- **THEN** the narrative SHALL contain step descriptions like "先找一个安静的空间，让身心慢下来" / "在自然环境中坐一会儿，感受周围的宁静" / "沿着水边走一走，让身体慢慢恢复活力"

#### Scenario: Anxiety route narrative
- **WHEN** a REDUCE_STIMULATION route has steps: nature_trail (30min) → park_bench (40min)
- **THEN** the narrative SHALL contain step descriptions that emphasize reducing stimulation and finding calm

#### Scenario: Empty narrative fallback
- **WHEN** a route has fewer than 2 stops
- **THEN** the narrative SHALL contain a single general recovery description for the RecoveryGoal
