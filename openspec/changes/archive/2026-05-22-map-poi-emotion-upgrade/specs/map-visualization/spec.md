## ADDED Requirements

### Requirement: Map component renders on Discover page
The Discover page SHALL display an interactive Mapbox GL map centered on the user's city default coordinates. The map SHALL support zoom, pan, and marker rendering.

#### Scenario: Map loads with default city view
- **WHEN** a user without location permission visits /discover
- **THEN** the map renders centered on Shanghai default coordinates (31.23, 121.47) at zoom level 13

#### Scenario: Map loads with user location
- **WHEN** a user with granted location permission visits /discover
- **THEN** the map centers on the user's current coordinates with a "you are here" indicator

### Requirement: Emotion-colored POI markers
The map SHALL render POI markers with colors mapped to primary emotion: 安慰 (warm yellow), 放松 (soft green), 释放 (coral red), 探索 (blue), 治愈 (lavender), 刺激 (orange), 回忆 (muted pink). Marker size SHALL reflect emotion weight (higher weight = larger marker).

#### Scenario: Multiple emotion markers visible
- **WHEN** the map displays 10 nearby places
- **THEN** each marker has the color corresponding to its primary emotion tag, and markers with weight > 0.7 are 20% larger than those with weight <= 0.7

### Requirement: Place detail modal on marker click
When a user clicks a POI marker, the system SHALL display a modal containing: place name, address, emotion match reason, estimated stay duration, and an action prompt ("现在就出发" style gentle nudge).

#### Scenario: Marker click shows detail
- **WHEN** user clicks a marker for "衡山书院"
- **THEN** a modal appears showing name "衡山书院", address, emotion_reason "这个地方的安静氛围很适合你现在的心情", avg_stay "45分钟", and a gentle action prompt

#### Scenario: Modal dismiss
- **WHEN** user clicks outside the modal or the close button
- **THEN** the modal closes and the map returns to full view

### Requirement: Discovery Feed and map bidirectional sync
Feed items SHALL be linked to map coordinates. Clicking a feed item SHALL pan/zoom the map to that location and highlight its marker. Clicking a marker SHALL scroll the corresponding feed item into view.

#### Scenario: Feed click focuses map
- **WHEN** user clicks a Discovery Feed card for "武康路咖啡馆"
- **THEN** the map pans to that location, zooms to level 16, and the corresponding marker pulses

#### Scenario: Marker click highlights feed item
- **WHEN** user clicks a marker on the map
- **THEN** the corresponding feed card (if visible) scrolls into view with a brief highlight animation
