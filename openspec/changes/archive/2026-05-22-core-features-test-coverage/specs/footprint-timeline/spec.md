## MODIFIED Requirements

### Requirement: Footprint page route
The frontend SHALL provide a Footprint page at route `/footprint` accessible from the bottom navigation "足迹" tab. The page SHALL display collected places above the outing timeline.

#### Scenario: Navigate to footprint
- **WHEN** the user taps the "足迹" tab in the bottom navigation
- **THEN** the app navigates to `/footprint` and renders the Footprint page

#### Scenario: Active tab highlighting
- **WHEN** the user is on the `/footprint` route
- **THEN** the "足迹" tab in the bottom navigation is visually highlighted as active

#### Scenario: Collected places section renders
- **WHEN** user navigates to Footprint page and has collected places
- **THEN** a "收藏地点" section renders above the timeline with place cards showing name, tags, and collected_at

#### Scenario: Empty collection section hidden
- **WHEN** user has no collected places
- **THEN** the collection section is not rendered (no empty placeholder)

#### Scenario: Collected place card details
- **WHEN** the collection section renders a collected place
- **THEN** the card displays place name, emotion tags, collection date, and a filled bookmark icon
