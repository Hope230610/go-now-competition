# Design: Route Competition Delivery Lock

## Context

Current route code already contains the main planning stack:

- API entrypoints: `POST /api/v1/routes/plan`, `/adjust`, `/replan` in `backend/app/api/v1/routes.py`
- Route generation: `RecoveryRouteGenerator.generate_v2()` uses `IntentParser`, `EmotionRouteGraph`, `POIUniverse`, `ConstraintSolver`, and `RouteOptimizer`
- External enhancements: Gemini intent/route planning, Amap POI search, Amap route timing
- Local data: Seed POI, place-scene associations, UGC feature defaults, local scoring, route persistence
- Frontend route page: `go_now_frontend/src/pages/RouteResult.tsx` calls plan/adjust/replan and displays generation time

The gap is delivery certainty. The current path can still wait on LLM/network calls, and the repository does not yet prove 10s behavior with benchmark output. `npm run lint` currently fails, so the final artifact is not release-clean.

## Goals / Non-Goals

**Goals:**

- Guarantee at least one executable route without Gemini, Amap, network, or API keys.
- Enforce an 8s internal route generation budget so the competition-facing 10s requirement has headroom.
- Treat Gemini/Amap as enhancement paths only; they may improve quality but must never block the FastPath response.
- Return explainability fields answering: why this route, which constraints were satisfied, and what was traded off.
- Add benchmark and E2E evidence for plan, adjust, and replan.
- Fix frontend lint/type issues required for delivery checks.

**Non-Goals:**

- No new route algorithm beyond reusing existing local optimizer/builder/scorer paths.
- No new emotion taxonomy, recommendation engine, map feature, long-term memory, or user profile upgrade.
- No new external dependency or service.
- No architecture rewrite of the route engine.

## Decisions

### D1: FastPath is the first guaranteed path, not the last resort

**Decision:** Introduce a small route FastPath service/module that can build a valid `RoutePlanResponse` from existing seed POI data, rule intent/constraint extraction, and local route optimization/building. It returns at least one route when enough seed data exists.

**Rationale:** The competition asks for a result within 10s. A guaranteed local route should not wait for Gemini or Amap to fail before becoming available.

**Alternative rejected:** Keep V2 as primary and rely on broad exception fallback. This catches hard failures but does not solve slow dependencies.

### D2: SLA Guard owns the time budget

**Decision:** Add a `RouteExecutionGuard` or equivalent scoped helper with:

- total budget: 8s
- Gemini intent/LLM timeout: 3s max
- Amap POI timeout: 2s max
- Amap route timing timeout: 2s max
- local FastPath: no external I/O

When a step exceeds its budget, mark it degraded and continue with local data.

**Rationale:** The product needs a proofable SLA, not just best-effort fallback.

**Alternative rejected:** Increase httpx timeout or wait for all enrichment. That optimizes quality at the cost of delivery certainty.

### D3: External calls become enhancement-only

**Decision:** Route generation should be structured as:

```text
request
  -> SLA Guard starts
  -> local FastPath produces guaranteed candidate response
  -> optional enhancement attempts Gemini/Amap/UGC within remaining budget
  -> return enhanced response if ready, otherwise local response
```

**Rationale:** This keeps current intelligence but makes the demo/offline path deterministic.

### D4: Explainability is rule-derived

**Decision:** Populate:

- `why_this_route`: concise reasons from emotion fit, distance/time, preference/UGC, and route strategy
- `constraint_satisfaction`: time, walking, queue, budget status and scores
- `tradeoffs`: existing TradeoffEngine output or local score deltas

**Rationale:** Judges will ask why a route was recommended. Existing score dimensions are already auditable, so no LLM explanation is needed.

### D5: Benchmark is a first-class artifact

**Decision:** Add a benchmark script/test suite that runs fixed local scenarios repeatedly and prints JSON:

```json
{
  "runs": 10,
  "p50_ms": 1200,
  "p95_ms": 4800,
  "p99_ms": 5200,
  "success_rate": 1.0
}
```

The benchmark must run with network disabled/mocked and no API keys.

**Rationale:** The 10s claim needs measurable evidence the team can show in a terminal.

### D6: E2E targets the delivery path

**Decision:** Add E2E tests for:

- plan: local fallback returns route(s), explainability, and `generation_time_ms < 10000`
- adjust: constraint change returns valid route(s) without network
- replan: completed/removed stop returns a valid adjusted route or graceful partial route

**Rationale:** The competition delivery story is the user flow, not isolated optimizer units.

## Current Implementation Status

- `routes.py` already exposes plan/adjust/replan and persistence hooks.
- `RecoveryRouteGenerator.generate_v2()` already orchestrates graph, POI, optimizer, Amap enrichment, and timeline.
- `POIUniverse` already has seed-first retrieval and Amap fallback, but Amap can still be entered on insufficient seed data.
- `RouteOptimizer` already generates/scored Top 3 and can use Amap route timing.
- `ConstraintSolver` already evaluates time, walk, budget, and queue.
- Frontend already calls plan/adjust/replan but overall TypeScript lint currently fails.
- OpenSpec route API spec requires 10s, but performance task is still incomplete.

## Gap Analysis

- No explicit 8s route execution budget.
- No guaranteed local route response contract for offline/no API key mode.
- External timeout behavior exists at client level but is too slow and not coordinated by total SLA.
- Explainability exists as score/tradeoff fragments, not as delivery-facing `why_this_route`, `constraint_satisfaction`, `tradeoffs`.
- No benchmark proving P50/P95/P99/success_rate.
- E2E does not yet prove plan/adjust/replan under local fallback.
- Frontend lint failures block delivery confidence.

## File Modification List

- Backend API/schema:
  - `backend/app/api/v1/routes.py`
  - `backend/app/schemas/route.py`
- Backend services:
  - `backend/app/services/route_planner/recovery_route_generator.py`
  - `backend/app/services/route_planner/constraint_extractor.py`
  - `backend/app/services/route_planner/route_builder.py` or local FastPath wrapper
  - `backend/app/services/route_optimizer/optimizer.py`
  - `backend/app/services/poi_universe/universe.py`
  - `backend/app/services/amap_route_client.py`
  - new `backend/app/services/route_planner/execution_guard.py`
  - new `backend/app/services/route_planner/fast_path.py`
  - new `backend/app/services/route_planner/explainability.py`
- Tests/scripts:
  - new `backend/tests/performance/test_route_delivery_sla.py`
  - new or updated `backend/tests/e2e/test_route_delivery_lock.py`
  - new or updated `backend/scripts/benchmark_route_delivery.py`
- Frontend:
  - `go_now_frontend/src/services/apiService.ts`
  - `go_now_frontend/src/pages/RouteResult.tsx`
  - existing TS failure sites in discovery/map/page/store tests and `vitest.config.ts`

## Execution Order

1. Define schema/API contract for delivery explainability and degraded/fallback metadata.
2. Add SLA Guard and FastPath behind existing route endpoint.
3. Convert Gemini/Amap calls to guarded enhancement steps.
4. Add local explainability assembly.
5. Add plan/adjust/replan E2E in no-network/no-key mode.
6. Add benchmark with P50/P95/P99/success_rate output.
7. Fix frontend lint/type errors.
8. Run backend route tests, benchmark, frontend lint.

## Risks / Trade-offs

- **[Risk] Local FastPath may be lower quality than enhanced V2** -> Mitigation: label degraded/enhanced source clearly; use it only as the guaranteed base response.
- **[Risk] Seed POI coverage may be insufficient for some coordinates** -> Mitigation: benchmark/demo scenarios use seeded cities/coordinates; fallback can widen radius locally before returning no route.
- **[Risk] Adding response fields may affect frontend types** -> Mitigation: additive optional fields in Pydantic/TypeScript.
- **[Risk] Guard complexity spreads across services** -> Mitigation: centralize budget/dependency timing in one guard helper.
- **[Risk] Existing dirty worktree may include unrelated changes** -> Mitigation: apply only scoped files and avoid refactors.

## Acceptance Criteria

- With `GEMINI_API_KEY` and `AMAP_API_KEY` unset, `POST /api/v1/routes/plan` returns at least one executable route for seeded demo scenarios.
- The same no-key path completes in under 10s; benchmark reports P50/P95/P99 and success_rate.
- Any Gemini/Amap timeout or error returns a degraded route instead of an API failure when seed data is sufficient.
- Response includes `why_this_route`, `constraint_satisfaction`, and `tradeoffs` for returned routes.
- E2E covers plan, adjust, and replan.
- `npm run lint` in `go_now_frontend` passes.
- Route-related backend tests and new delivery tests pass.
