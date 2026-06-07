## MODIFIED Requirements

### Requirement: Footprint timeline display
The Footprint page SHALL display the user's outing history as a recovery trajectory timeline, not a statistics dashboard. The timeline SHALL include both emotion analysis sessions AND confirmed arrivals (ActionSession with ARRIVED state), with actual visits prioritized over analysis-only sessions.

#### Scenario: Timeline with confirmed visits
- **WHEN** the user has both emotion sessions and confirmed arrivals
- **THEN** the timeline merges both data sources sorted by date DESC, with confirmed visits showing a "已到访" badge and actual place coordinates

#### Scenario: Timeline with history
- **WHEN** the user has completed outings
- **THEN** the page renders a vertical timeline with entries sorted by date DESC, each showing date, location (if available), emotion_before, satisfaction indicator, mood_after, and visit status (analyzed/visited)

#### Scenario: Emotion before display
- **WHEN** a timeline entry has `emotion_before: "疲劳"`
- **THEN** the entry displays an emotion badge showing "疲劳"

#### Scenario: Satisfaction display
- **WHEN** a timeline entry has `satisfaction: 4` and `mood_after: "better"`
- **THEN** the entry shows a positive outcome indicator (e.g., upward trend or warm color)

#### Scenario: Empty state
- **WHEN** the user has no completed outings
- **THEN** the page displays a gentle empty state message like "你还没有出行记录，下次试试出门走走？" without pressure

### Requirement: Footprint page route
The frontend SHALL provide a Footprint page at route `/footprint` accessible from the bottom navigation "足迹" tab.

#### Scenario: Navigate to footprint
- **WHEN** the user taps the "足迹" tab in the bottom navigation
- **THEN** the app navigates to `/footprint` and renders the Footprint page

#### Scenario: Active tab highlighting
- **WHEN** the user is on the `/footprint` route
- **THEN** the "足迹" tab in the bottom navigation is visually highlighted as active
