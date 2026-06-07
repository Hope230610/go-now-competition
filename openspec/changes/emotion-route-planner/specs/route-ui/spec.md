## ADDED Requirements

### Requirement: Emotion Route Result Page
The frontend SHALL render an Emotion Route Result Page that displays 2–3 route cards after the user submits route planning intent. The page SHALL be accessible from the existing recommendation flow when route planning is triggered.

#### Scenario: Page displays route cards
- **WHEN** the route planning API returns 2 routes
- **THEN** the page SHALL display 2 route cards in a vertical scrollable list

#### Scenario: Page handles empty routes
- **WHEN** the route planning API returns an empty routes array
- **THEN** the page SHALL display a friendly message suggesting the user adjust their constraints

### Requirement: Route card component
Each route card SHALL display: route title (generated from the route's emotional arc), total estimated time, total walking distance, overall score (as a visual indicator), and a brief explanation.

#### Scenario: Route card with all fields
- **WHEN** a route has 3 stops, 2km distance, 3 hours, score 0.85
- **THEN** the card shows: title "安静恢复路线", "约3小时 · 步行2km · 推荐指数85%"

#### Scenario: Route card visual hierarchy
- **WHEN** multiple route cards are displayed
- **THEN** the highest-scoring route SHALL be visually emphasized (larger card or top position)

### Requirement: Route timeline component
Each route card SHALL contain a vertical timeline showing each stop with: stop name, stop type icon, estimated arrival time, recommended dwell duration, and a brief stop reason.

#### Scenario: Timeline with 3 stops
- **WHEN** a route has stops: cafe (14:00, 30min) → park (14:45, 45min) → riverside (15:45, 30min)
- **THEN** the timeline shows three nodes connected by a vertical line, each with name, time, and duration

#### Scenario: Timeline stop reason
- **WHEN** a stop is a cafe in the "rest" position of a fatigue route
- **THEN** the stop reason displays "在这里慢下来，给自己一杯咖啡的时间"

### Requirement: Stop dwell time display
Each timeline stop SHALL display the recommended dwell duration in a human-readable format. Dwell times SHALL be contextual: rest stops 20–40min, active stops 30–60min, walk-through stops 15–25min.

#### Scenario: Rest stop dwell time
- **WHEN** a stop_type is "rest" (cafe, library)
- **THEN** dwell time displays "建议停留30分钟"

#### Scenario: Active stop dwell time
- **WHEN** a stop_type is "interact" (market, exhibition)
- **THEN** dwell time displays "建议停留45分钟"

### Requirement: Recommendation reason display
Each route card SHALL display a route-level recommendation reason explaining why this route fits the user's emotional state. The reason SHALL be generated from the RouteExplanation.

#### Scenario: High-scoring route reason
- **WHEN** a fatigue route scores 0.85
- **THEN** the reason displays "这条路线从安静休息开始，慢慢恢复精力，适合现在的你"

#### Scenario: Trade-off reason
- **WHEN** a route sacrifices distance for better emotional fit
- **THEN** the reason displays "需要多走一些路，但沿途的环境更让人放松"

### Requirement: Risk warning display
Each route card SHALL display risk warnings when applicable. Warnings SHALL appear as subtle badges or notes, not as alerts. Warning types: crowd risk, distance risk, time risk.

#### Scenario: Crowd risk warning
- **WHEN** a stop has high crowd risk for the expected visit time
- **THEN** a subtle note appears: "周末下午可能人较多"

#### Scenario: No risk warnings
- **WHEN** all stops have low risk
- **THEN** no risk warnings are displayed

### Requirement: Dynamic adjustment buttons
Each route card SHALL display adjustment buttons: "少走路", "少排队", "美食优先", "放松优先". Tapping an adjustment button SHALL call the route adjustment API and update the displayed routes.

#### Scenario: Adjustment button triggers API call
- **WHEN** user taps "少走路" on a route card
- **THEN** the frontend calls POST /api/v1/routes/adjust with adjustment_type="less_walking" and displays a loading state

#### Scenario: Adjustment updates routes
- **WHEN** the adjustment API returns new routes
- **THEN** the page replaces the current route cards with the new routes

#### Scenario: Adjustment loading state
- **WHEN** the adjustment API is called
- **THEN** a loading indicator appears on the route card while waiting

### Requirement: Route selection interaction
The user SHALL be able to tap a route card to view the full route details. The detail view SHALL expand the timeline and show all stop details.

#### Scenario: Tap to expand route details
- **WHEN** user taps a route card
- **THEN** the card expands to show full timeline with all stop details, addresses, and reasons

#### Scenario: Collapse route details
- **WHEN** user taps an expanded route card again
- **THEN** the card collapses back to the summary view
