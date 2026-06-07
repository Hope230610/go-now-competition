## Why

The Go Now backend has 30+ test files and a fully built AI pipeline, but **frontend test coverage is zero** and **no E2E test infrastructure exists**. Meanwhile, a critical user-facing feature — **POI Collection / Check-in** — has no spec, no API, and no persistence. Without these, we cannot validate the core user flow (emotion → feed → map → collect → motivation) works end-to-end, and we cannot ship with confidence.

This change closes both gaps: it adds the Collection feature and builds a complete test pyramid (unit + frontend + E2E) so every core feature has automated validation.

## What Changes

- **New feature**: User can collect / bookmark POI from the map or feed. Collection state persists in DB and syncs to Runtime Session. Behavior state transitions (frozen → resistant → activated → exploring) trigger on collection events.
- **New API**: `POST /api/v1/sessions/{session_id}/collections` and `GET /api/v1/user/collections` endpoints for CRUD on collected places.
- **New event type**: `place_collected` and `place_uncollected` added to the event backbone.
- **Frontend test infrastructure**: Vitest + React Testing Library + MSW setup for the frontend. Unit tests for all pages, components, Zustand store, services, and hooks.
- **E2E test infrastructure**: Playwright setup with full-stack test environment. E2E tests covering the complete user journey: emotion input → feed rendering → map markers → POI detail → collection → motivation message.
- **Backend test additions**: Unit tests for the new Collection endpoints, integration tests for discovery feed aggregation with collected state, nearby search ranking with collection signals, and motivation generation across emotion inputs.
- **Edge case coverage**: Empty feed, missing POI, API rate limits, cache misses, degraded AI responses — all tested at unit, frontend, and E2E levels.

## Capabilities

### New Capabilities

- `user-collection`: POI collection/check-in feature — API endpoints, DB persistence, behavior state transitions, frontend UI (collect button, collection list), and corresponding tests.
- `frontend-test-pyramid`: Vitest + RTL + MSW test infrastructure for the React frontend, with unit tests for all pages, components, store, services, and hooks.
- `e2e-test-pyramid`: Playwright E2E test infrastructure covering the full emotional decision flow with success, failure, and edge-case scenarios.

### Modified Capabilities

- `event-backbone`: Add `place_collected` and `place_uncollected` event types to the valid event taxonomy.
- `footprint-timeline`: Timeline page now shows collected places alongside outing history.
- `discovery-feed`: Feed items carry a `collected` boolean so the frontend can render collection state.
- `frontend-e2e`: Upgrade from basic smoke tests to comprehensive E2E coverage including collection flow, behavior states, and edge cases.

## Impact

- **Backend API**: 2 new endpoints (`collections` CRUD), 1 new DB migration for `user_collection` table, 2 new event types.
- **Frontend**: New `CollectionButton` component, collection state in Zustand store, collection list on Footprint page. New test files across all existing components/pages.
- **Test infrastructure**: New `vitest.config.ts`, `playwright.config.ts`, `tests/` setup files, MSW handlers, test fixtures.
- **Dependencies**: `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `msw`, `@playwright/test` added to frontend. `pytest-asyncio` confirmed in backend.
- **DB**: 1 Alembic migration (`009_user_collection.py`).
- **No breaking changes**: All additions are additive.
