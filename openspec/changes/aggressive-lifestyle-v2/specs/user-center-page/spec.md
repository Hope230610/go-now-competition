## ADDED Requirements

### Requirement: User center page route
The frontend SHALL provide a User Center page at route `/profile` accessible from the Header user icon. The page SHALL be the 4th main navigation destination.

#### Scenario: Navigate to user center
- **WHEN** the user taps the Header user icon (replacing the current grey dot)
- **THEN** the app navigates to `/profile` and renders the User Center page

#### Scenario: Back navigation
- **WHEN** the user is on the `/profile` page
- **THEN** a back arrow in the header navigates to the previous page, and the bottom nav remains visible

### Requirement: User profile display
The User Center page SHALL display the user's profile data from `GET /user/profile` in four sections: behavior overview, preferences, recovery trend, and encouragement.

#### Scenario: Profile sections rendered
- **WHEN** the profile API returns full data
- **THEN** the page renders: (1) a summary card with total outings, streak, and current state, (2) a preferences section showing top activities/places, (3) a recovery trend section with a simple SVG chart, (4) an encouragement message at the top

#### Scenario: Cold-start profile
- **WHEN** the profile API returns `cold_start: true`
- **THEN** the page shows a gentle onboarding message: "多出门走走，我会慢慢了解你的" with no empty data sections

### Requirement: Personalized encouragement display
The User Center SHALL display a personalized encouragement message derived from `motivational_context`. The message SHALL be prominently placed at the top of the page.

#### Scenario: Encouragement from improving trend
- **WHEN** `motivational_context.recent_emotion_trend` is "improving"
- **THEN** the encouragement shows a warm message like "最近状态在变好呢，继续保持"

#### Scenario: Encouragement from streak
- **WHEN** `motivational_context.highlight` contains streak information
- **THEN** the encouragement incorporates the streak naturally without gamification language

#### Scenario: Encouragement for inactive user
- **WHEN** `motivational_context.days_since_last_outing` > 7
- **THEN** the encouragement is gentle and non-pressuring: "好久没出门了，想出去的时候随时找我"

### Requirement: Long-term trend visualization
The User Center SHALL display trend charts for outing frequency and emotional recovery using pure SVG rendering. Charts SHALL cover the last 30 days by default.

#### Scenario: Outing frequency chart
- **WHEN** the user has outing data in the last 30 days
- **THEN** a line chart shows daily outing count with date labels on x-axis

#### Scenario: Recovery index chart
- **WHEN** the user has session data with satisfaction scores
- **THEN** a line chart shows satisfaction trend over time with a subtle moving average line

#### Scenario: No data for charts
- **WHEN** the user has fewer than 3 data points in the last 30 days
- **THEN** charts are replaced with a placeholder message, not empty axes

### Requirement: Optional account binding
The User Center SHALL display an "账号绑定" section that allows optional phone number binding. This section SHALL be visually separated from the profile data and clearly marked as optional.

#### Scenario: Anonymous user sees binding option
- **WHEN** the user's identity type is "anonymous"
- **THEN** the page shows a "绑定手机号，保护你的数据" option with a "暂不绑定" dismiss button

#### Scenario: Bound user sees binding status
- **WHEN** the user's identity type is "phone"
- **THEN** the page shows the masked phone number (e.g., "138****1234") with an "已绑定" badge

#### Scenario: Dismiss binding prompt
- **WHEN** the user taps "暂不绑定"
- **THEN** the binding section collapses and is not shown again for 7 days
