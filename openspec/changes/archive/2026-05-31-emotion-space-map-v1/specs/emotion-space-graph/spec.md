## ADDED Requirements

### Requirement: Emotion Space Map graph schema
The system SHALL maintain a directed graph connecting five entity types: Place, Atmosphere, Emotion, Need, and Scene. The graph SHALL be represented as explicit junction/edge tables in PostgreSQL with weighted edges and explainability metadata.

#### Scenario: Full graph path exists
- **WHEN** a Place is fully classified
- **THEN** the graph contains edges: Place→Atmosphere, Atmosphere→Emotion, Emotion→Need, Need→Scene, and Place→Scene (direct via place_scenes)

#### Scenario: Partial graph path
- **WHEN** a newly ingested POI has only category-based emotion labels
- **THEN** the graph contains Place→Emotion and Emotion→Need edges, with Atmosphere and Scene edges pending classification

### Requirement: Scene-archetype bridge table
The system SHALL maintain a `scene_archetype_bridge` table mapping scene_ids (from scenes table) to archetype_ids (from space_archetypes.yaml) with fields: `scene_id` (string), `archetype_id` (string), `coverage` (float, 0.0-1.0, conceptual overlap), `mapping_type` (enum: direct/partial/inferred), `created_at`. The table SHALL have a unique constraint on (scene_id, archetype_id).

#### Scenario: Direct mapping between scene and archetype
- **WHEN** scene "quiet_recovery" is mapped to archetype "quiet_cafe" with coverage 0.9 and mapping_type "direct"
- **THEN** queries for either ID can find the other with high confidence

#### Scenario: Partial mapping
- **WHEN** scene "gentle_walk" maps to both archetype "slow_walk" (coverage 0.85) and archetype "cultural_exploration" (coverage 0.4)
- **THEN** both mappings are persisted and the higher-coverage mapping is preferred in scoring

#### Scenario: No bridge mapping exists
- **WHEN** a scene_id has no entries in the bridge table
- **THEN** the scene operates independently via SceneResolutionService only, with no archetype-based scoring contribution

### Requirement: Graph edge definitions
The system SHALL define the following edge types with weight and explainability metadata:

1. `place_atmosphere_edges`: place_id → atmosphere_id, weight (0.0-1.0), source (seed/inferred/feedback), explainability_template (Chinese string)
2. `atmosphere_emotion_edges`: atmosphere_id → emotion_tag, weight (0.0-1.0), direction (soothes/amplifies/neutral)
3. `emotion_need_edges`: emotion_tag → need_type (recovery/exploration/connection/release), weight (0.0-1.0)
4. `need_scene_edges`: need_type → scene_id, weight (0.0-1.0)

#### Scenario: Place-atmosphere edge with explanation
- **WHEN** a quiet cafe is linked to atmosphere "safety" with weight 0.9
- **THEN** the edge contains explainability_template "这里很安静，适合{emotion_context}" with the variable to be filled at query time

#### Scenario: Atmosphere-emotion edge direction
- **WHEN** atmosphere "release" is linked to emotion "焦虑" with direction "soothes" and weight 0.8
- **THEN** this edge indicates that the "release" atmosphere helps soothe anxiety

#### Scenario: Emotion-need edge
- **WHEN** emotion "疲劳" maps to need "recovery" with weight 0.9 and need "exploration" with weight 0.3
- **THEN** fatigue primarily drives recovery need but has minor exploration component

### Requirement: Graph weight strategy
Edge weights SHALL be initialized from seed data and updated through three mechanisms: (1) explicit feedback (place confirmed/visited → weight increase, dismissed → weight decrease), (2) implicit signals (dwell time, navigation completion), (3) periodic calibration from aggregate behavior data. Weight changes SHALL be bounded: per-update delta ≤ 0.1, absolute range [0.0, 1.0].

#### Scenario: Feedback-driven weight update
- **WHEN** a user confirms a recommended place with atmosphere "safety"
- **THEN** the place_atmosphere edge weight increases by min(0.05, delta) and the atmosphere_emotion edge weight is recalibrated from aggregate data

#### Scenario: Weight bounds enforced
- **WHEN** a weight update would push a value above 1.0 or below 0.0
- **THEN** the weight is clamped to [0.0, 1.0] and the clamping is logged

### Requirement: Graph traversal for recommendation scoring
The system SHALL support graph traversal from a user's current EmotionAnalysis through the graph to candidate Places. Traversal SHALL follow the highest-weight path: Emotion→Need (top 2 needs) → Need→Scene (top 3 scenes per need) → Scene→Place (via place_scenes). Each traversal step SHALL record the edge weight and explainability template for downstream explainability assembly.

#### Scenario: Traversal from fatigue emotion
- **WHEN** EmotionAnalysis has primary_emotion "疲劳" with intensity 0.8
- **THEN** traversal selects need "recovery" (weight 0.9) → scenes ["quiet_recovery", "comfort_food"] → top places with place_scenes affinity ≥ 0.3

#### Scenario: Traversal with multiple needs
- **WHEN** EmotionAnalysis has primary_emotion "无聊" with intensity 0.6
- **THEN** traversal selects needs "exploration" (0.7) and "connection" (0.4) → scenes from both needs are merged and deduplicated before place matching

### Requirement: Graph extensibility
The graph SHALL support adding new atmosphere types, emotion tags, need types, and scenes without code changes. New entities SHALL be added via seed data or admin API and take effect after registry refresh.

#### Scenario: New need type added
- **WHEN** a new need type "creativity" is added to the need_type enum and corresponding emotion_need edges are created
- **THEN** the graph traversal includes "creativity" in need resolution without code changes
