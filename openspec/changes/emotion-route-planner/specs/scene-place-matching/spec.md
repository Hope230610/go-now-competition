## ADDED Requirements

### Requirement: Multi-candidate scene matching
The ScenePlaceMatcher SHALL support returning multiple candidates per scene query when called with `limit > 1`. The existing limit parameter SHALL be honored, with a maximum of 10 candidates per query.

#### Scenario: Query with limit=5
- **WHEN** ScenePlaceMatcher is called with scene_id="quiet_recovery" and limit=5
- **THEN** the matcher SHALL return up to 5 scored places, ranked by recommendation_score

#### Scenario: Query with limit=10
- **WHEN** ScenePlaceMatcher is called with scene_id="urban_explore" and limit=10
- **THEN** the matcher SHALL return up to 10 scored places

### Requirement: Stop-type to scene mapping
The system SHALL provide a mapping from stop_type (rest, light_activity, restorative_environment, release, soothe, pleasure, explore, interact, immerse, relax, walk, enjoy) to one or more scene_ids. This mapping SHALL be used by the route planner to retrieve candidates for each stop.

#### Scenario: Rest stop maps to quiet scenes
- **WHEN** stop_type is "rest"
- **THEN** the mapping SHALL return scene_ids including "quiet_recovery", "solo_rest"

#### Scenario: Explore stop maps to discovery scenes
- **WHEN** stop_type is "explore"
- **THEN** the mapping SHALL return scene_ids including "urban_explore", "discovery"

#### Scenario: Walk stop maps to outdoor scenes
- **WHEN** stop_type is "walk"
- **THEN** the mapping SHALL return scene_ids including "nature_walk", "urban_stroll"

### Requirement: Exclude already-selected POIs
The ScenePlaceMatcher SHALL support an `exclude_place_ids` parameter to prevent duplicate POIs within a route. Excluded places SHALL not appear in the results.

#### Scenario: Exclude previous selections
- **WHEN** ScenePlaceMatcher is called with exclude_place_ids=["place_1", "place_2"]
- **THEN** the results SHALL NOT contain places with id "place_1" or "place_2"

#### Scenario: Empty exclude list
- **WHEN** ScenePlaceMatcher is called with exclude_place_ids=[]
- **THEN** the results SHALL include all eligible places
