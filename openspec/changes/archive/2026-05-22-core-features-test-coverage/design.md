## Context

Go Now has a fully built AI pipeline, 7 API endpoints, 30+ backend test files, and a working React frontend — but two critical gaps prevent shipping:

1. **No frontend tests** — zero Vitest/Jest/RTL files. The frontend has 26 source files with zero automated validation.
2. **No E2E tests** — no Playwright or Cypress. The core user flow (emotion → feed → map → collect → motivation) has never been tested as an integrated journey.
3. **No Collection feature** — users cannot save/bookmark POIs. This is a missing link in the emotion-to-action chain.

The backend test suite is mature but lacks coverage for: collection endpoints, feed items with collection state, nearby search with collection signals, and motivation generation across multiple emotion inputs.

Current architecture constraints: spec-driven AI runtime is frozen until Ignition (L4). All changes must be additive — no breaking API changes, no schema rewrites.

## Goals / Non-Goals

**Goals:**
- Add user POI collection feature (API + DB + frontend UI + behavior state integration)
- Establish Vitest + RTL + MSW frontend test infrastructure with unit tests for all existing pages/components
- Establish Playwright E2E test infrastructure with tests covering the full emotional decision flow
- Add backend unit tests for collection endpoints, feed aggregation with collection state, nearby ranking, and motivation edge cases
- Achieve 100% pass rate on all new and existing tests

**Non-Goals:**
- Personalized learning / AI Companion features (P3)
- Microservices migration
- CI/CD pipeline setup (separate change)
- Docker containerization (separate change)
- Performance optimization / caching layer
- Multi-language support
- User authentication (device identity only for now)

## Decisions

### D1: Collection feature — simple bookmark model, not check-in

**Decision**: Implement collection as a simple POI bookmark (user saves a place). No check-in/location verification.

**Rationale**: Check-in requires location permission, GPS verification, and adds friction — contrary to the product philosophy of low-pressure action. A bookmark is lightweight, works offline, and still captures user interest signals for behavior state transitions.

**Alternatives considered**:
- GPS check-in: Rejected — too much friction, privacy concerns, battery drain
- Time-delayed check-in ("did you end up going?"): Deferred to P2 feedback system
- Rating system: Overlaps with existing feedback system

### D2: Collection events drive behavior state, not recommendation events

**Decision**: `place_collected` events trigger behavior state transitions (frozen → resistant → activated → exploring), independent of the existing recommendation lifecycle.

**Rationale**: Collection is a user-initiated action that signals engagement. The existing `recommendation_clicked` event tracks passive engagement with AI suggestions; collection tracks active user agency. Both signals should independently contribute to behavior state.

### D3: Frontend test stack — Vitest over Jest

**Decision**: Use Vitest instead of Jest for frontend unit tests.

**Rationale**: Vite-native, faster HMR-compatible watch mode, ESM-first (matches the project's Vite 6 setup), same API as Jest so learning curve is zero. React Testing Library and MSW work identically with both.

**Alternatives considered**:
- Jest: Mature but requires ESM configuration workarounds with Vite, slower in Vite projects
- Vitest + happy-dom: Default jsdom is sufficient for this project's needs

### D4: E2E tests — Playwright over Cypress

**Decision**: Use Playwright for E2E tests.

**Rationale**: Auto-wait, multi-browser support, native API testing (can hit backend directly), better for testing map interactions (WebGL context), faster parallel execution. The `frontend-e2e` spec already defines basic Playwright-style scenarios.

**Alternatives considered**:
- Cypress: Good DX but WebGL/Mapbox support is weaker, single-tab limitation, no native API testing
- Manual QA: Not scalable for regression coverage

### D5: MSW for frontend API mocking

**Decision**: Use MSW (Mock Service Worker) for frontend unit/integration tests to intercept API calls.

**Rationale**: MSW intercepts at the network level, so tests exercise the real fetch/service layer code. Handlers can be shared between unit tests and Playwright tests. No need to mock the Zustand store for API-related tests.

### D6: Backend collection endpoint follows existing patterns

**Decision**: New collection endpoints follow the exact same patterns as existing endpoints (Pydantic schemas, repository layer, async SQLAlchemy, identity middleware).

**Rationale**: Consistency with the existing codebase reduces cognitive load and ensures the new endpoints are testable with the same fixture infrastructure in `conftest.py`.

### D7: DB migration is additive only

**Decision**: Single new migration (`009_user_collection.py`) creating the `user_collection` table. No changes to existing tables.

**Rationale**: Additive migrations are safe, reversible, and don't require data migration. The `user_collection` table links `user_id` + `place_id` with a soft-delete for uncollection.

## Risks / Trade-offs

**[Risk] Mapbox GL WebGL context fails in Playwright headless mode** → Mitigation: Playwright supports WebGL via `--enable-webgl` flag and Chromium headless. If issues persist, test map marker rendering at the component level with mocked Mapbox, and test map integration separately with headed mode.

**[Risk] MSW handlers drift from actual API contracts** → Mitigation: Share TypeScript types between frontend and backend schemas. Generate MSW handlers from the same Pydantic schema definitions used in backend tests.

**[Risk] Collection feature adds scope creep to a test-infrastructure change** → Mitigation: The collection feature is small (1 table, 2 endpoints, 1 component) and is the only non-test code in this change. It provides the test target for E2E flows. Without it, the E2E tests would have nothing meaningful to validate beyond smoke tests.

**[Risk] Backend tests may have import path issues with new modules** → Mitigation: All new backend code follows existing module structure. `conftest.py` fixture patterns are reused. Run full test suite after each task to catch regressions early.
