## ADDED Requirements

### Requirement: Footprint page route
The frontend SHALL provide a Footprint page at route `/footprint` accessible from the bottom navigation "足迹" tab.

#### Scenario: Navigate to footprint
- **WHEN** the user taps the "足迹" tab in the bottom navigation
- **THEN** the app navigates to `/footprint` and renders the Footprint page

#### Scenario: Active tab highlighting
- **WHEN** the user is on the `/footprint` route
- **THEN** the "足迹" tab in the bottom navigation is visually highlighted as active

### Requirement: Footprint timeline display
The Footprint page SHALL display the user's outing history as a recovery trajectory timeline, not a statistics dashboard.

#### Scenario: Timeline with history
- **WHEN** the user has completed outings
- **THEN** the page renders a vertical timeline with entries sorted by date DESC, each showing date, location (if available), emotion_before, satisfaction indicator, and mood_after

#### Scenario: Emotion before display
- **WHEN** a timeline entry has `emotion_before: "疲劳"`
- **THEN** the entry displays an emotion badge showing "疲劳"

#### Scenario: Satisfaction display
- **WHEN** a timeline entry has `satisfaction: 4` and `mood_after: "better"`
- **THEN** the entry shows a positive outcome indicator (e.g., upward trend or warm color)

#### Scenario: Empty state
- **WHEN** the user has no completed outings
- **THEN** the page displays a gentle empty state message like "你还没有出行记录，下次试试出门走走？" without pressure

### Requirement: Discover page route
The frontend SHALL provide a Discover page at route `/discover` accessible from the bottom navigation "发现" tab.

#### Scenario: Navigate to discover
- **WHEN** the user taps the "发现" tab in the bottom navigation
- **THEN** the app navigates to `/discover` and renders the Discover page

#### Scenario: Active tab highlighting
- **WHEN** the user is on the `/discover` route
- **THEN** the "发现" tab in the bottom navigation is visually highlighted as active

### Requirement: Discovery feed display
The Discover page SHALL render the three-section discovery feed from the backend API.

#### Scenario: Three sections rendered
- **WHEN** the discovery feed API returns `space_curation`, `ambient_memory`, and `contextual_suggestion`
- **THEN** the page renders three distinct visual sections: emotional space cards at the top, ambient memory in the middle, and contextual suggestion at the bottom

#### Scenario: Space curation cards
- **WHEN** `space_curation` contains 2-3 space archetype entries
- **THEN** each entry renders as a card with `title`, `emotion_match_reason`, and `tags`

#### Scenario: Ambient memory absent
- **WHEN** `ambient_memory` is `null`
- **THEN** the ambient memory section is not rendered (no empty placeholder)

### Requirement: Bottom navigation routing
The bottom navigation SHALL route between the three main tabs: 发现, 出发, 足迹.

#### Scenario: Tab navigation
- **WHEN** the user taps any bottom navigation tab
- **THEN** the app navigates to the corresponding route (`/discover`, `/`, `/footprint`)

#### Scenario: Active state reflects current route
- **WHEN** the user is on any main route
- **THEN** the corresponding tab is visually highlighted and the others are muted

### Requirement: Home ambient memory surface
The Home page SHALL display a subtle memory line when the user has completed outings.

#### Scenario: Memory surface shown
- **WHEN** the memory summary API returns `last_outing` with non-null values
- **THEN** the Home page renders a memory line below the greeting, e.g., "你上次出门是3天前，在滨江公园，感觉还不错"

#### Scenario: Memory surface hidden for new users
- **WHEN** the memory summary API returns `last_outing: null`
- **THEN** no memory line is rendered on the Home page

#### Scenario: Memory surface is non-intrusive
- **WHEN** the memory line is displayed
- **THEN** it uses muted styling (small text, secondary color) and is not a call-to-action
