## 1. Backend — Collection Feature

- [x] 1.1 Create `UserCollection` SQLAlchemy model in `backend/app/models/user/user_collection.py` with fields: id, user_id, place_id, session_id, collected_at, soft_deleted_at. Add relationship to User and Place models. Governance: additive model, no schema changes to existing tables.
- [x] 1.2 Create Alembic migration `009_user_collection.py` adding the `user_collection` table with unique constraint on (user_id, place_id) WHERE soft_deleted_at IS NULL. Governance: additive migration only.
- [x] 1.3 Create Pydantic schemas in `backend/app/schemas/collection.py`: CollectionCreateRequest, CollectionResponse, CollectionListResponse. Governance: additive schemas.
- [x] 1.4 Create `CollectionRepository` in `backend/app/repositories/collection.py` with methods: create, get_by_user, is_collected, soft_delete. Follows existing repository patterns with async SQLAlchemy. Governance: new repository, no changes to existing repos.
- [x] 1.5 Create `POST /api/v1/sessions/{session_id}/collections` endpoint in `backend/app/api/v1/collections.py`. Handles collection creation with idempotency (200 on duplicate). Emits `place_collected` event. Governance: additive endpoint.
- [x] 1.6 Create `GET /api/v1/user/collections` endpoint returning all non-deleted collections for the current user, sorted by collected_at DESC. Governance: additive endpoint.
- [x] 1.7 Create `DELETE /api/v1/sessions/{session_id}/collections/{collection_id}` endpoint with soft delete and `place_uncollected` event emission. Governance: additive endpoint.
- [x] 1.8 Register collection routes in `backend/app/api/v1/__init__.py`. Governance: additive route registration.
- [x] 1.9 Integrate collection events into `BehaviorStateRepository` — add `place_collected` handling to transition behavior states (frozen→resistant→activated→exploring) and increment momentum for already-exploring users. Governance: additive behavior, does not change existing event handling.

## 2. Backend — Modified Endpoints

- [x] 2.1 Update `backend/app/schemas/event.py` and event validation to accept `place_collected` and `place_uncollected` as valid event types (5 total). Governance: expands event taxonomy, backward compatible.
- [x] 2.2 Update `backend/app/services/discovery/feed_aggregator.py` to query user collections and attach `collected: bool` to each feed item that has a `place_id`. Governance: additive field on existing response, backward compatible.
- [x] 2.3 Update `backend/app/repositories/place_repository.py` to support batch collection-state lookup (query which of a set of place_ids are collected by a user). Governance: additive query method.

## 3. Backend — Tests

- [x] 3.1 Create `backend/tests/test_collection.py` with unit tests: create collection, duplicate idempotency, retrieve collections, soft delete, uncollection not found. Uses existing conftest.py fixtures. Governance: additive test file.
- [x] 3.2 Add behavior state transition tests to `backend/tests/test_collection.py`: frozen→resistant, resistant→activated, activated→exploring, exploring stays, momentum increment. Governance: additive tests.
- [x] 3.3 Add collection-related tests to existing test files: update `test_api.py` with collection endpoint integration tests, update `test_repositories.py` with collection repository tests. Governance: additive test coverage.
- [x] 3.4 Add feed aggregation tests: verify `collected` field is true/false correctly based on user collection state. Add to `backend/tests/discovery/test_nearby_search.py` or create new `backend/tests/discovery/test_feed_collection.py`. Governance: additive tests.
- [x] 3.5 Run full backend test suite (`pytest`) and confirm 100% pass rate. Governance: validation gate.

## 4. Frontend — Test Infrastructure

- [x] 4.1 Install test dependencies in `go_now_frontend/`: vitest, @vitest/ui, @testing-library/react, @testing-library/jest-dom, @testing-library/user-event, jsdom, msw. Governance: dev-only dependencies.
- [x] 4.2 Create `go_now_frontend/vitest.config.ts` with jsdom environment, path alias resolution (`@/` → `src/`), coverage configuration matching Vite config. Governance: new config file.
- [x] 4.3 Create `go_now_frontend/src/test/setup.ts` with @testing-library/jest-dom matchers import and MSW server lifecycle hooks. Governance: new test setup.
- [x] 4.4 Create MSW handlers in `go_now_frontend/src/test/handlers/` covering all API endpoints: analyze, discovery feed, places nearby, collections, events, feedback, memory. Governance: test-only code.
- [x] 4.5 Create MSW server setup in `go_now_frontend/src/test/mocks.ts` for use in test files. Governance: test-only code.
- [x] 4.6 Add test scripts to `go_now_frontend/package.json`: `"test": "vitest run"`, `"test:watch": "vitest"`, `"test:coverage": "vitest run --coverage"`. Governance: additive scripts.

## 5. Frontend — Collection UI

- [x] 5.1 Add collection state to Zustand store in `go_now_frontend/src/store/useAppStore.ts`: collections array, isCollected(placeId) selector, toggleCollection, fetchCollections. Governance: additive state.
- [x] 5.2 Create `go_now_frontend/src/components/CollectionButton.tsx`: bookmark icon (outline/filled), toggle on click, loading state during API call. Uses lucide-react Bookmark icon. Governance: new component.
- [x] 5.3 Integrate CollectionButton into `PlaceDetailModal.tsx` and `EmotionSpaceCard.tsx` (only when place_id is present). Governance: additive integration.
- [x] 5.4 Add "收藏地点" section to `Footprint.tsx` above the timeline, rendering collected place cards with name, tags, and collection date. Governance: additive section on existing page.
- [x] 5.5 Update `apiService.ts` with collection API methods: createCollection, getCollections, deleteCollection. Governance: additive service methods.

## 6. Frontend — Unit Tests

- [x] 6.1 Create tests for `CollectionButton.tsx`: renders outline when uncollected, renders filled when collected, toggles on click, shows loading state. File: `go_now_frontend/src/components/__tests__/CollectionButton.test.tsx`. Governance: new test file.
- [x] 6.2 Create tests for `useAppStore.ts`: state mutations for session, recommendation, collections, reset. File: `go_now_frontend/src/store/__tests__/useAppStore.test.ts`. Governance: new test file.
- [x] 6.3 Create tests for `Home.tsx`: renders greeting, shows input form, renders/hides memory surface. File: `go_now_frontend/src/pages/__tests__/Home.test.tsx`. Governance: new test file.
- [x] 6.4 Create tests for `Analysis.tsx`: renders text input, handles submission, shows loading, navigates on success. File: `go_now_frontend/src/pages/__tests__/Analysis.test.tsx`. Governance: new test file.
- [x] 6.5 Create tests for `Result.tsx`: renders emotion analysis, recommendations, motivation, emits delivered event. File: `go_now_frontend/src/pages/__tests__/Result.test.tsx`. Governance: new test file.
- [x] 6.6 Create tests for `Discover.tsx`: renders three feed sections, renders map, hides ambient memory when null. File: `go_now_frontend/src/pages/__tests__/Discover.test.tsx`. Governance: new test file.
- [x] 6.7 Create tests for `Footprint.tsx`: renders collection section, renders timeline, renders empty state. File: `go_now_frontend/src/pages/__tests__/Footprint.test.tsx`. Governance: new test file.
- [x] 6.8 Create tests for discovery components: `EmotionSpaceCard.test.tsx`, `AmbientMemory.test.tsx`, `ContextualSuggestion.test.tsx`. File: `go_now_frontend/src/components/discovery/__tests__/`. Governance: new test files.
- [x] 6.9 Create tests for map components: `MapExplorer.test.tsx`, `PlaceMarker.test.tsx`, `PlaceDetailModal.test.tsx`, `EmotionLegend.test.tsx`. File: `go_now_frontend/src/components/map/__tests__/`. Governance: new test files.
- [x] 6.10 Create tests for `apiService.ts` and `eventService.ts`: verify request construction, headers, response parsing. File: `go_now_frontend/src/services/__tests__/`. Governance: new test files.
- [x] 6.11 Run full frontend test suite (`npx vitest run`) and confirm 100% pass rate. Verify coverage thresholds (>=80% components/pages, >=90% store/services). Governance: validation gate.

## 7. E2E — Playwright Infrastructure

- [x] 7.1 Install Playwright in project root: `@playwright/test`. Create `playwright.config.ts` with Chromium, baseURL, webServer config for both backend and frontend. Governance: new config, dev-only dependency.
- [x] 7.2 Create `e2e/fixtures/` with test helpers: `createTestDevice()`, `seedTestData()`, `cleanupTestData()`. Each test gets isolated state. Governance: test-only code.
- [x] 7.3 Create `e2e/helpers/api.ts` with helper functions to call backend API directly from tests (create session, submit events, get collections). Governance: test-only code.

## 8. E2E — Core Flow Tests

- [x] 8.1 Create `e2e/analysis-flow.spec.ts`: happy path (emotion input → Result page renders), empty input validation, loading state visible. Governance: new test file.
- [x] 8.2 Create `e2e/discovery-feed.spec.ts`: feed renders all sections, map renders with markers, feed-card tap centers map. Governance: new test file.
- [x] 8.3 Create `e2e/collection-flow.spec.ts`: collect from feed, view on Footprint page, uncollect. Governance: new test file.
- [x] 8.4 Create `e2e/behavior-states.spec.ts`: frozen→resistant on first collection, resistant→activated on second, activated→exploring on third. Governance: new test file.
- [x] 8.5 Create `e2e/error-handling.spec.ts`: API timeout, empty feed, network failure, rate limit (429), degraded AI response, missing POI data. Governance: new test file.
- [x] 8.6 Run full E2E test suite (`npx playwright test`) and confirm 100% pass rate. Governance: final validation gate.

## 9. Final Validation

- [x] 9.1 Run backend `pytest` — all tests pass (existing + new collection tests).
- [x] 9.2 Run frontend `npx vitest run` — all tests pass, coverage thresholds met.
- [x] 9.3 Run E2E `npx playwright test` — all scenarios pass.
- [x] 9.4 Verify no regressions: existing tests that were passing before this change still pass.
- [x] 9.5 Verify architecture freeze compliance: no changes to existing AI pipeline, spec runtime, or governance layer.
