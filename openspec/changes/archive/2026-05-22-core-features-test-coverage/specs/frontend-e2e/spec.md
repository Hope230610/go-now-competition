## MODIFIED Requirements

### Requirement: Frontend renders and connects to backend
The frontend application SHALL render correctly and communicate with the backend API. E2E tests SHALL cover the complete user flow including feed, map, collection, and motivation.

#### Scenario: Home page renders
- **WHEN** the frontend dev server starts on `localhost:5173`
- **THEN** the home page loads without console errors
- **THEN** an input form is visible and interactive

#### Scenario: Submission triggers analysis
- **WHEN** the user types text into the input form and submits
- **THEN** a loading state is displayed
- **THEN** a POST request is sent to `http://localhost:8000/api/v1/sessions/analyze`

#### Scenario: Results page renders recommendation
- **WHEN** the backend returns a successful analysis response
- **THEN** the result page renders the recommendation with title and description
- **THEN** no console errors appear in the browser

#### Scenario: Full emotional decision flow
- **WHEN** user inputs emotion text, submits, and receives results
- **THEN** the complete flow from Analysis → Result → emotion analysis → recommendations → motivation message renders without errors

#### Scenario: Discovery feed renders with map
- **WHEN** user navigates to the Discover page
- **THEN** the three-section feed renders and the map component displays markers for places with coordinates

#### Scenario: Collection flow end-to-end
- **WHEN** user collects a place from the feed and navigates to Footprint
- **THEN** the collected place appears in the collection section

#### Scenario: Behavior state transitions across sessions
- **WHEN** a new user performs collection actions across multiple interactions
- **THEN** behavior state transitions correctly (frozen → resistant → activated → exploring)

#### Scenario: Error handling — API failure
- **WHEN** the backend API returns an error
- **THEN** the frontend displays an appropriate error message without crashing

#### Scenario: Edge case — empty feed
- **WHEN** the discovery feed returns empty sections
- **THEN** the Discover page renders without crashing

### Requirement: CORS allows frontend origin
The backend SHALL accept requests from the frontend origin.

#### Scenario: Cross-origin request succeeds
- **WHEN** the frontend at `localhost:5173` sends a request to the backend at `localhost:8000`
- **THEN** the response is not blocked by CORS policy
