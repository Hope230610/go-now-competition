## ADDED Requirements

### Requirement: Footprint map view
The Footprint page SHALL include a map view mode displaying the user's visited locations as markers on an AMap (Gaode) map. The map view SHALL be togglable with the existing timeline view.

#### Scenario: Map view displays visited locations
- **WHEN** the user has confirmed arrivals (action_state = ARRIVED)
- **THEN** the map view renders markers at each visited location's coordinates with emotion-colored dots matching the EmotionLegend color scheme

#### Scenario: Map-timeline toggle
- **WHEN** the user is on the Footprint page
- **THEN** a toggle button switches between "地图" and "时间线" views, defaulting to timeline

#### Scenario: Map marker tap
- **WHEN** the user taps a marker on the footprint map
- **THEN** a bottom sheet appears showing place name, visit date, emotion before visit, satisfaction, and a brief summary

#### Scenario: No visited locations
- **WHEN** the user has no confirmed arrivals
- **THEN** the map view shows the user's current location with a message: "还没有去过的地方，出门走走就会有了"

### Requirement: Footprint map data source
The footprint map SHALL use ActionSession records with `action_state: ARRIVED` as its primary data source, joined with EmotionSession data for emotion context.

#### Scenario: Data query
- **WHEN** the footprint map loads
- **THEN** it queries ActionSessions where `action_state = ARRIVED` for the current user, joined with the associated EmotionSession and RecommendationItem for place coordinates and emotion data

#### Scenario: Coordinate fallback
- **WHEN** an ActionSession's associated RecommendationItem has no coordinates
- **THEN** the entry is shown in the timeline view only, not on the map

### Requirement: Recovery index display
The Footprint page SHALL display a "恢复指数" (recovery index) summary card showing the user's recent recovery trajectory derived from `RecoveryCycleProfile`.

#### Scenario: Recovery index with data
- **WHEN** the user has a `RecoveryCycleProfile` (>= 3 sessions)
- **THEN** the card shows `resilience_score` as a percentage, `recovery_velocity` trend (improving/stable/declining), and `stabilization_window` as "连续稳定X次"

#### Scenario: Recovery index cold start
- **WHEN** the user has < 3 sessions
- **THEN** the card shows "还需要更多数据来了解你的恢复模式" with a gentle illustration

### Requirement: Weekly summary generation
The Footprint page SHALL display a weekly summary section showing the user's most-visited place type, average mood change, and a brief narrative.

#### Scenario: Weekly summary with data
- **WHEN** the user has >= 3 outings in the past 7 days
- **THEN** the summary shows: most visited place type, average satisfaction, mood trend, and a one-line narrative like "这周你去了3次咖啡馆，心情在慢慢变好"

#### Scenario: Insufficient weekly data
- **WHEN** the user has < 3 outings in the past 7 days
- **THEN** the weekly summary is not displayed
