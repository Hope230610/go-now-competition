## ADDED Requirements

### Requirement: Vitest test infrastructure
The frontend SHALL have a working Vitest test environment configured with jsdom, React Testing Library, and path alias resolution matching the Vite config.

#### Scenario: Vitest config exists and is valid
- **WHEN** developer runs `npx vitest run` from the frontend directory
- **THEN** Vitest discovers and executes all `*.test.ts` / `*.test.tsx` files without configuration errors

#### Scenario: Path aliases resolve in tests
- **WHEN** a test file imports from `@/components/Layout`
- **THEN** the import resolves correctly to `src/components/Layout.tsx`

### Requirement: MSW mock handlers
The frontend SHALL include MSW handlers that mock all backend API endpoints used by the application.

#### Scenario: MSW handlers for analyze endpoint
- **WHEN** a test triggers `POST /api/v1/sessions/analyze`
- **THEN** MSW intercepts and returns a mock `AnalyzeResponse` matching the backend schema

#### Scenario: MSW handlers for discovery feed
- **WHEN** a test triggers `GET /api/v1/discovery/feed`
- **THEN** MSW intercepts and returns a mock `DiscoveryFeedResponse` with all three sections

#### Scenario: MSW handlers for places
- **WHEN** a test triggers `POST /api/v1/places/nearby`
- **THEN** MSW intercepts and returns a mock `NearbyResponse` with sample places

#### Scenario: MSW handlers for collections
- **WHEN** a test triggers collection endpoints
- **THEN** MSW intercepts and returns appropriate mock responses for create, list, and delete

#### Scenario: MSW error simulation
- **WHEN** a test configures MSW to return 500 for an endpoint
- **THEN** the application handles the error gracefully without crashing

### Requirement: Page component unit tests
Every page component SHALL have unit tests verifying rendering, user interactions, and API integration.

#### Scenario: Home page tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders greeting, shows input form, renders memory surface when available, hides memory surface for new users

#### Scenario: Analysis page tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders text input, handles form submission, shows loading state, navigates to result on success

#### Scenario: Result page tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders emotion analysis, renders recommendations, renders motivation message, emits delivered event on mount

#### Scenario: Discover page tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders three feed sections, renders space cards, hides ambient memory when null, renders map

#### Scenario: Footprint page tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders collection section, renders timeline, renders empty state, shows collected places

### Requirement: Component unit tests
Every shared component SHALL have unit tests verifying props rendering and interactive behavior.

#### Scenario: EmotionSpaceCard tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders title, renders tags, renders collection button when place_id present, handles collection toggle

#### Scenario: PlaceDetailModal tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders place info, renders collection button, opens/closes correctly

#### Scenario: MapExplorer tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders map container, passes markers data, handles marker click callback

#### Scenario: TimelineEntry tests
- **WHEN** frontend tests run
- **THEN** tests verify: renders date, renders emotion badge, renders satisfaction indicator

### Requirement: Zustand store unit tests
The Zustand store SHALL have unit tests verifying state mutations and derived state.

#### Scenario: Store state updates
- **WHEN** frontend tests run
- **THEN** tests verify: setSessionId updates state, setRecommendation updates state, collection toggle updates state, reset clears state

#### Scenario: Store persistence
- **WHEN** frontend tests run
- **THEN** tests verify: session_id persists across simulated navigation, recommendation data persists

### Requirement: Service layer unit tests
API service functions SHALL have unit tests verifying request construction and response parsing.

#### Scenario: apiService tests
- **WHEN** frontend tests run
- **THEN** tests verify: analyzeEmotion sends correct payload, getDiscoveryFeed includes device ID header, getNearbyPlaces sends correct coordinates

#### Scenario: eventService tests
- **WHEN** frontend tests run
- **THEN** tests verify: trackEvent sends correct event_type, failure does not throw

### Requirement: Test coverage threshold
The frontend test suite SHALL achieve minimum coverage thresholds.

#### Scenario: Coverage check
- **WHEN** `npx vitest run --coverage` executes
- **THEN** line coverage is >= 80% for src/components/ and src/pages/, and >= 90% for src/store/ and src/services/
