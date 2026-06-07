# Proposal: Route Competition Delivery Lock

## Why

The route planning system already has the core route capability: `/routes/plan`, `/routes/adjust`, `/routes/replan`, `POIUniverse`, `ConstraintSolver`, `RouteOptimizer`, Tradeoff analysis, persistence, and frontend route rendering. It is not yet competition-ready because the evidence chain is incomplete: 10s generation is not proven, external dependency failures can still delay delivery, frontend type checks currently fail, and benchmark/E2E coverage does not yet prove a stable demo path.

## What Changes

- Add a route delivery FastPath that generates at least one executable route using only Seed POI, rule intent parsing, and local optimization.
- Add an SLA Guard with an 8s internal budget; Gemini, Amap POI, and Amap route calls must timeout quickly and never block local route generation.
- Make Local Fallback the guaranteed response path for offline/no API key/demo conditions.
- Extend route response explainability with `why_this_route`, `constraint_satisfaction`, and `tradeoffs` derived from existing scoring and TradeoffEngine data.
- Add benchmark tooling that reports P50, P95, P99, and success_rate for repeat route generation.
- Add E2E coverage for plan, adjust, and replan under local fallback conditions.
- Fix frontend lint/type errors needed for delivery checks.

No new route algorithm, emotion taxonomy, recommendation engine, map capability, long-term memory, or user profile upgrade is included.

## Capabilities

### New Capabilities

- `route-delivery-lock`: Competition delivery guarantees for local FastPath, SLA guarded dependency use, offline fallback, explainability, benchmark evidence, E2E proof, and lint readiness.

### Modified Capabilities

- `route-planning`: Route planning must have a guaranteed local response path and must not depend on Gemini/Amap availability for minimal route generation.
- `dynamic-adjustment`: Route adjustment must be covered by E2E and must preserve local fallback behavior.
- `route-replanning`: Replan must be covered by E2E and must not require network access for a valid response.

## Impact

- Backend: `backend/app/api/v1/routes.py`, route planner services, POI retrieval/fallback path, route schemas, benchmark script/tests, route E2E tests.
- Frontend: Type/lint fixes in existing route/discovery/test/config files; no new UI surfaces.
- Dependencies: no new external services; no new database schema required unless existing route plan persistence gaps block tests.
- Governance impact: reinforces rule + LLM hybrid and deterministic fallback. Rules decide the guaranteed route; LLM/Amap become enhancement only.
