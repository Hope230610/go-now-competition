## ADDED Requirements

### Requirement: Playwright test infrastructure
The project SHALL have a working Playwright E2E test environment with configuration for Chromium, API server startup, and frontend dev server proxy.

#### Scenario: Playwright config exists and is valid
- **WHEN** developer runs `npx playwright test` from the project root
- **THEN** Playwright discovers and executes all `*.spec.ts` files in the e2e directory

#### Scenario: Test environment starts both servers
- **WHEN** E2E tests begin
- **THEN** the backend API server and frontend dev server are both available before test execution starts

### Requirement: Full emotional decision flow E2E
The E2E test suite SHALL validate the complete user journey from emotion input to recommendation result.

#### Scenario: Happy path — emotion input to result
- **WHEN** user navigates to the Analysis page
- **THEN** user types "今天感觉很累，不想动" and submits
- **THEN** loading state appears
- **THEN** Result page renders with emotion analysis, recommendations, and motivation message

#### Scenario: Empty input handling
- **WHEN** user submits the analysis form with empty text
- **THEN** the form shows a validation message and no API call is made

### Requirement: Discovery feed E2E
The E2E tests SHALL validate the Discovery page renders the feed and map correctly.

#### Scenario: Feed renders with all sections
- **WHEN** user navigates to the Discover page
- **THEN** space curation cards are visible
- **THEN** contextual suggestion is visible
- **THEN** the map component renders with markers

#### Scenario: Feed-map bidirectional sync
- **WHEN** user taps a space curation card with coordinates
- **THEN** the map centers on the place location

### Requirement: Collection flow E2E
The E2E tests SHALL validate the complete collection user flow.

#### Scenario: Collect a place from feed
- **WHEN** user is on the Discover page and taps a space card with a collect button
- **THEN** the bookmark icon toggles from outline to filled
- **THEN** a POST request is sent to the collections endpoint

#### Scenario: View collected places on Footprint
- **WHEN** user collects a place and navigates to the Footprint page
- **THEN** the collected place appears in the "收藏地点" section

#### Scenario: Uncollect a place
- **WHEN** user taps a filled bookmark icon on a collected place
- **THEN** the icon toggles back to outline
- **THEN** a DELETE request is sent to the collections endpoint

### Requirement: Behavior state E2E
The E2E tests SHALL validate behavior state transitions across multiple interactions.

#### Scenario: Frozen to resistant transition
- **WHEN** a new user (frozen state) collects their first place
- **THEN** subsequent API responses reflect behavior_state="resistant"

#### Scenario: Multiple collections advance state
- **WHEN** a resistant user collects a second place
- **THEN** subsequent API responses reflect behavior_state="activated"

### Requirement: Error handling E2E
The E2E tests SHALL validate graceful degradation under error conditions.

#### Scenario: API timeout handling
- **WHEN** the analyze API takes longer than 30 seconds
- **THEN** the frontend shows a timeout message and allows retry

#### Scenario: Empty feed handling
- **WHEN** the discovery feed API returns empty sections
- **THEN** the Discover page renders without crashing and shows appropriate empty states

#### Scenario: Network failure handling
- **WHEN** the backend API is unreachable
- **THEN** the frontend shows a network error message

### Requirement: Edge case E2E
The E2E tests SHALL validate system behavior under edge conditions.

#### Scenario: Rate limit response
- **WHEN** the API returns 429 Too Many Requests
- **THEN** the frontend displays a rate limit message

#### Scenario: Degraded AI response
- **WHEN** the AI pipeline returns a fallback response
- **THEN** the Result page still renders with the fallback recommendation and a generic motivation message

#### Scenario: Missing POI data
- **WHEN** a recommendation item has no place_id or coordinates
- **THEN** the Result page renders without a map preview and the collect button is hidden

### Requirement: E2E test isolation
Each E2E test SHALL be isolated — no test depends on state from a previous test.

#### Scenario: Test database cleanup
- **WHEN** each E2E test completes
- **THEN** test data is cleaned up (test database is reset or test-specific data is removed)

#### Scenario: Fresh session per test
- **WHEN** each E2E test starts
- **THEN** a new device identity and session are created
