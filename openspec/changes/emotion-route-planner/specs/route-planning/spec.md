## ADDED Requirements

### Requirement: Emotion-to-recovery-sequence mapping
The system SHALL maintain a mapping from emotion states to recovery sequences. Each recovery sequence defines an ordered list of stop types that represent an emotional recovery arc. The mapping SHALL cover at least: fatigue, stress, boredom, low_mood, anxiety.

#### Scenario: Fatigue recovery sequence
- **WHEN** the user's primary emotion is "fatigue"
- **THEN** the recovery sequence is ["rest", "light_activity", "restorative_environment"]

#### Scenario: Stress recovery sequence
- **WHEN** the user's primary emotion is "stress"
- **THEN** the recovery sequence is ["release", "soothe", "pleasure"]

#### Scenario: Boredom recovery sequence
- **WHEN** the user's primary emotion is "boredom"
- **THEN** the recovery sequence is ["explore", "interact", "immerse"]

#### Scenario: Unknown emotion fallback
- **WHEN** the user's primary emotion is not in the predefined mapping
- **THEN** the system SHALL use the fallback sequence ["relax", "walk", "enjoy"]

### Requirement: Intent parsing from natural language
The system SHALL parse user natural language input to extract structured intent including: primary_emotion, time_budget_minutes, max_walking_distance_meters, food_preference, queue_tolerance, pace_preference.

#### Scenario: Full constraint extraction
- **WHEN** user input is "周六下午想放空4小时，不想排队，少走路，想吃点好的"
- **THEN** the parsed intent SHALL contain: time_budget_minutes=240, queue_tolerance="none", pace_preference="slow", food_preference="good"

#### Scenario: Partial constraint extraction
- **WHEN** user input is "想出去走走"
- **THEN** the parsed intent SHALL contain default values: time_budget_minutes=120, queue_tolerance="moderate", pace_preference="normal"

#### Scenario: Time budget extraction
- **WHEN** user input mentions "2小时" or "两个小时"
- **THEN** time_budget_minutes SHALL be 120

### Requirement: Constraint parsing and structuring
The system SHALL convert parsed intent into a ConstraintSet object containing: time_budget_minutes (int), max_walking_distance_meters (int), queue_tolerance (enum: none/low/moderate), food_preference (enum: any/good/premium), pace (enum: slow/normal/fast).

#### Scenario: Queue tolerance mapping
- **WHEN** user says "不想排队"
- **THEN** queue_tolerance SHALL be "none"

#### Scenario: Walking distance default
- **WHEN** user says "少走路"
- **THEN** max_walking_distance_meters SHALL be 1000

#### Scenario: Walking distance not specified
- **WHEN** user does not mention walking preference
- **THEN** max_walking_distance_meters SHALL default to 3000

### Requirement: POI candidate retrieval for route stops
The system SHALL retrieve candidate POIs for each stop in the recovery sequence using ScenePlaceMatcher. For each stop type, the system SHALL map stop_type to scene_ids and query ScenePlaceMatcher with limit=5 to get a candidate pool.

#### Scenario: Stop-to-scene mapping
- **WHEN** stop_type is "rest" and the primary emotion is "fatigue"
- **THEN** the system SHALL query ScenePlaceMatcher with scene_ids matching "quiet_recovery" or equivalent

#### Scenario: Candidate pool size
- **WHEN** a route has 3 stops and each stop queries ScenePlaceMatcher with limit=5
- **THEN** the system SHALL have up to 15 candidate POIs to compose routes from

#### Scenario: Insufficient candidates for a stop
- **WHEN** ScenePlaceMatcher returns fewer than 2 candidates for a stop type
- **THEN** the system SHALL attempt fallback scene_ids for that stop type, and if still insufficient, skip that stop

### Requirement: Route composition
The system SHALL compose route candidates by selecting one POI per stop from the candidate pool, ensuring: no duplicate POIs within a route, total walking distance within ConstraintSet.max_walking_distance_meters, total time within ConstraintSet.time_budget_minutes.

#### Scenario: Valid route composition
- **WHEN** recovery sequence has 3 stops and each stop has 3+ candidates
- **THEN** the system SHALL generate at least 2 distinct route candidates

#### Scenario: Duplicate POI prevention
- **WHEN** two stops would select the same POI
- **THEN** the system SHALL select an alternative candidate for the second stop

#### Scenario: Distance constraint enforcement
- **WHEN** the sum of leg distances exceeds max_walking_distance_meters
- **THEN** the route SHALL be rejected and a closer alternative composed

#### Scenario: Time budget enforcement
- **WHEN** estimated total time (travel + dwell) exceeds time_budget_minutes
- **THEN** the system SHALL reduce the number of stops or select closer POIs

### Requirement: Route diversity
The system SHALL generate route candidates with distinct characteristics. When producing 3 routes, each route SHALL differ on at least one of: primary scene focus, total distance, stop count.

#### Scenario: Three distinct routes
- **WHEN** the system generates 3 routes for a fatigue emotion
- **THEN** route 1 prioritizes comfort, route 2 prioritizes variety, route 3 prioritizes shortest distance

#### Scenario: Diversity fallback
- **WHEN** the candidate pool is too small to produce 3 distinct routes
- **THEN** the system SHALL return 2 routes (minimum) with available diversity

### Requirement: Route stop structure
Each RouteStop SHALL contain: place_id, place_name, stop_type, scene_id, coordinates, estimated_arrival_time, estimated_dwell_minutes, stop_reason (why this stop fits the recovery arc).

#### Scenario: Stop with all fields populated
- **WHEN** a route stop is a cafe in the "rest" position
- **THEN** the stop contains: place_id, place_name="xxx咖啡", stop_type="rest", scene_id="quiet_recovery", coordinates, estimated_arrival_time, estimated_dwell_minutes=30, stop_reason="安静环境帮助放松"

#### Scenario: Stop reason reflects recovery arc
- **WHEN** stop_type is "light_activity" in a fatigue recovery route
- **THEN** stop_reason SHALL explain how this activity transitions from rest to gentle engagement
