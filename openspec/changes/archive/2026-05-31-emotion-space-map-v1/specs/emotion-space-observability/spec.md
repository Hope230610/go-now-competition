## ADDED Requirements

### Requirement: Emotion space heatmap visualization schema
The system SHALL provide a `HeatmapResponse` schema containing: `city_id`, `grid_resolution_km` (float), `cells` (array of {lat, lng, emotion_density: float, dominant_emotion: string, place_count: int, avg_atmosphere_group: string}). The heatmap SHALL aggregate place-level emotion and atmosphere data into a spatial grid for debugging.

#### Scenario: Heatmap for Shanghai
- **WHEN** `GET /api/v1/emotion-space/debug/heatmap?city_id=shanghai&resolution=0.5` is called
- **THEN** the response contains grid cells at 0.5km resolution with emotion density and dominant emotion per cell

#### Scenario: Heatmap with emotion filter
- **WHEN** `GET /api/v1/emotion-space/debug/heatmap?city_id=shanghai&emotion=疲劳` is called
- **THEN** only cells containing places mapped to "疲劳" emotion are included, with density reflecting the sum of place_emotion weights

### Requirement: Cluster graph visualization schema
The system SHALL provide a `ClusterGraphResponse` schema containing: `nodes` (array of {id, type: place/atmosphere/scene, label, group}), `edges` (array of {source, target, weight, edge_type}). The graph SHALL represent the Emotion Space Map structure for a given city or scene.

#### Scenario: Cluster graph for a scene
- **WHEN** `GET /api/v1/emotion-space/debug/cluster?scene_id=quiet_recovery` is called
- **THEN** the response contains nodes for the scene, its linked atmospheres, linked emotions, and all associated places with edges showing weights

#### Scenario: Full city graph
- **WHEN** `GET /api/v1/emotion-space/debug/cluster?city_id=shanghai` is called
- **THEN** the response contains all places, atmospheres, and scenes in the city with their edge connections

### Requirement: Need distribution view schema
The system SHALL provide a `NeedDistributionResponse` schema containing: `city_id`, `needs` (object with keys recovery/exploration/connection/release, each containing {total_places: int, avg_score: float, top_places: array of {place_id, name, score}}), `coverage_pct` (float, percentage of places with non-null need_scores).

#### Scenario: Need distribution for city
- **WHEN** `GET /api/v1/emotion-space/debug/needs?city_id=shanghai` is called
- **THEN** the response shows how many places serve each need type with average scores and top contributors

#### Scenario: Coverage check
- **WHEN** need distribution is computed
- **THEN** coverage_pct reflects the percentage of active places with computed need_scores

### Requirement: Atmosphere distribution view schema
The system SHALL provide an `AtmosphereDistributionResponse` schema containing: `city_id`, `groups` (object with keys safety/release/exploration/connection/observation, each containing {total_places: int, sub_atmospheres: array of {atmosphere_id, name_zh, place_count}}), `unclassified_count` (int).

#### Scenario: Atmosphere distribution for city
- **WHEN** `GET /api/v1/emotion-space/debug/atmospheres?city_id=shanghai` is called
- **THEN** the response shows how many places are classified under each atmosphere group with sub-atmosphere breakdown

#### Scenario: Unclassified places identified
- **WHEN** atmosphere distribution is computed
- **THEN** unclassified_count shows the number of places with atmosphere_id=null

### Requirement: User affinity overlay schema
The system SHALL provide an `AffinityOverlayResponse` schema containing: `user_id`, `places` (array of {place_id, name, affinity_score, scene_match, atmosphere_match, need_match, preference_signal_strength}), `summary` (object with {top_atmosphere_group, top_need_type, diversity_entropy: float}).

#### Scenario: Affinity overlay for user
- **WHEN** `GET /api/v1/emotion-space/debug/affinity?user_id=<uuid>` is called
- **THEN** the response shows the user's affinity scores per place with component breakdown

#### Scenario: Diversity entropy
- **WHEN** affinity overlay is computed
- **THEN** diversity_entropy (Shannon entropy of atmosphere group distribution) indicates how diverse the user's affinity pattern is

### Requirement: Debug endpoint access control
All `/api/v1/emotion-space/debug/*` endpoints SHALL be gated behind the `GO_NOW_DEBUG_MODE` environment variable. When disabled, endpoints SHALL return 404. When enabled, endpoints SHALL require admin authentication.

#### Scenario: Debug mode disabled
- **WHEN** GO_NOW_DEBUG_MODE is not set or set to "false"
- **THEN** all debug endpoints return 404

#### Scenario: Debug mode enabled without auth
- **WHEN** GO_NOW_DEBUG_MODE is "true" but no admin auth is provided
- **THEN** debug endpoints return 401

### Requirement: Daily data update workflow
The system SHALL execute a daily job (configurable cron, default 03:00 local time) that: (1) refreshes user preference profiles from the last 24h of behavior events, (2) recalculates affinity scores for all places with new feedback since last run, (3) updates need_scores for places with new emotion label data. The job SHALL be idempotent and resumable.

#### Scenario: Daily preference refresh
- **WHEN** the daily job runs and a user has 5 new behavior events in the last 24h
- **THEN** the user's preference profile is updated with new signal contributions

#### Scenario: Idempotent re-run
- **WHEN** the daily job is re-run on the same day
- **THEN** no duplicate updates occur (upsert semantics)

### Requirement: Weekly calibration workflow
The system SHALL execute a weekly job (default Sunday 04:00) that: (1) validates atmosphere classifications against aggregate behavior data (places with mismatched atmosphere/outcome get flagged), (2) recalibrates graph edge weights from the last 7 days of feedback, (3) detects and logs recommendation loop patterns (same place recommended ≥ 5 times to same user in 7 days).

#### Scenario: Atmosphere mismatch detection
- **WHEN** a place classified as "safety" has a 7-day visit pattern dominated by "exploration" behavior events
- **THEN** the place is flagged for atmosphere reclassification review

#### Scenario: Loop detection
- **WHEN** user X has received recommendations for place Y 5+ times in 7 days
- **THEN** a recommendation_loop event is logged with user_id, place_id, and count

### Requirement: Monthly graph optimization workflow
The system SHALL execute a monthly job (default 1st of month, 05:00) that: (1) identifies edges with weight < 0.05 for potential removal, (2) detects drift in scene-archetype bridge coverage scores, (3) compiles a graph health report with coverage, connectivity, and drift metrics.

#### Scenario: Low-weight edge identification
- **WHEN** a place_atmosphere edge has weight < 0.05 after 30 days
- **THEN** the edge is flagged for review (not auto-deleted) with reason "low weight after 30 days"

#### Scenario: Graph health report
- **WHEN** the monthly job completes
- **THEN** a health report is generated with: total_places, classified_pct, avg_graph_connectivity, top_unclassified_categories, drift_alerts
