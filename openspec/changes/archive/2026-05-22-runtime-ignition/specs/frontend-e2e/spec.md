## ADDED Requirements

### Requirement: Frontend renders and connects to backend
The frontend application SHALL render correctly and communicate with the backend API.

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

### Requirement: CORS allows frontend origin
The backend SHALL accept requests from the frontend origin.

#### Scenario: Cross-origin request succeeds
- **WHEN** the frontend at `localhost:5173` sends a request to the backend at `localhost:8000`
- **THEN** the response is not blocked by CORS policy
