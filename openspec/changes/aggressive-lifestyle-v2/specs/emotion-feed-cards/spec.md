## ADDED Requirements

### Requirement: Emotion Feed card component
The frontend SHALL implement an `EmotionFeedCard` component for the Discover page that displays rich place recommendations with visual and contextual information.

#### Scenario: Card with full data
- **WHEN** a feed item has `image_url`, `atmosphere_description`, `emotion_rationale`, and `avg_stay_minutes`
- **THEN** the card renders: place image (top), place name, atmosphere description, emotion match explanation, estimated stay time badge, and a navigation CTA button

#### Scenario: Card without image
- **WHEN** a feed item has no `image_url`
- **THEN** the card renders an EmotionSpacePortal-style visual fallback with CSS filters and gradient overlays based on the place's emotion tags

#### Scenario: Card navigation CTA
- **WHEN** the user taps the navigation button on an EmotionFeedCard
- **THEN** the app opens native map navigation to the place coordinates (reusing `openMapNavigation` from mapNavigation.ts)

#### Scenario: Card collection action
- **WHEN** the user long-presses an EmotionFeedCard
- **THEN** a CollectionButton appears allowing the user to bookmark the place

### Requirement: Emotion Feed layout
The Discover page SHALL render EmotionFeedCards in a vertical scrollable feed below the map toggle, replacing the current EmotionSpaceCard grid for the "推荐" (recommendation) section.

#### Scenario: Feed rendering
- **WHEN** the discovery feed API returns `nearby_places` with enriched fields
- **THEN** the page renders EmotionFeedCards in a vertical list, each card full-width with rounded corners and subtle shadow

#### Scenario: Feed loading state
- **WHEN** the feed is loading
- **THEN** skeleton placeholders matching the card layout are displayed

#### Scenario: Feed empty state
- **WHEN** no nearby places are available
- **THEN** the feed section shows a gentle message: "附近暂时没有找到合适的地方，试试换个心情看看"

### Requirement: Feed card emotion adaptation
Each EmotionFeedCard SHALL display an emotion-specific contextual message explaining why this place matches the user's current or recent emotion.

#### Scenario: Emotion match explanation
- **WHEN** a place's `emotion_rationale` is "安静的环境适合放松疲惫的身心"
- **THEN** the card displays this rationale as a subtle caption below the place name

#### Scenario: No emotion context
- **WHEN** no emotion context is available (cold start)
- **THEN** the card shows the `atmosphere_description` instead of emotion-specific rationale
