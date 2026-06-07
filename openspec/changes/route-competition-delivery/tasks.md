## 1. Contract and Audit Lock

- [x] 1.1 Confirm current route response contract in `backend/app/schemas/route.py` and add additive delivery fields for `why_this_route`, `constraint_satisfaction`, `tradeoffs`, and degraded/source metadata. Governance impact: strengthens structured output and traceability; no breaking API changes.
- [x] 1.2 Audit seed POI coverage for the fixed demo scenarios and document usable coordinates/categories in the benchmark fixture. Governance impact: improves delivery evidence; no runtime boundary change.
- [x] 1.3 Add no-network/no-key fixtures for route tests so Gemini/Amap are unavailable by default in delivery tests. Governance impact: enforces deterministic fallback.

## 2. FastPath and Local Fallback

- [x] 2.1 Create `backend/app/services/route_planner/fast_path.py` that uses existing rule intent/constraint extraction, Seed POI retrieval, and local route building/scoring to produce at least one `RoutePlan`. Governance impact: reinforces rules-decide-what fallback.
- [x] 2.2 Wire FastPath into `RecoveryRouteGenerator.generate_v2()` or the route API so a local route is produced before external enhancement starts. Governance impact: changes execution ordering but preserves route planning capability.
- [x] 2.3 Ensure FastPath works with missing `GEMINI_API_KEY`, missing `AMAP_API_KEY`, and blocked network. Governance impact: implements deterministic fallback invariant.
- [x] 2.4 Add fallback metadata to responses indicating `source=local_fast_path` or `source=enhanced`. Governance impact: improves decision integrity.

## 3. SLA Guard

- [x] 3.1 Create `backend/app/services/route_planner/execution_guard.py` with total 8s budget and step budget helpers. Governance impact: adds performance control surface.
- [x] 3.2 Wrap Gemini intent/route planning calls with a max 3s guarded timeout and fallback to rule intent. Governance impact: LLM becomes expression/enhancement only for delivery path.
- [x] 3.3 Wrap Amap POI calls with max 2s guarded timeout and fallback to seed-only POIs. Governance impact: external API failure cannot block recommendation.
- [x] 3.4 Wrap Amap route timing calls with max 2s guarded timeout and fallback to Haversine/local timing. Governance impact: preserves route generation under dependency failure.
- [x] 3.5 Log per-step degraded reason and elapsed time without blocking the response. Governance impact: improves observability.

## 4. Explainability

- [x] 4.1 Create `backend/app/services/route_planner/explainability.py` to assemble `why_this_route` from route strategy, score breakdown, stop sequence, and recovery goal. Governance impact: structured, auditable explanation without LLM.
- [x] 4.2 Add `constraint_satisfaction` for time, walking distance, queue tolerance, food/budget, and relaxation/degradation status. Governance impact: makes constraint decisions transparent.
- [x] 4.3 Map existing TradeoffEngine output or local score deltas into response-level `tradeoffs`. Governance impact: exposes existing decision reasoning.
- [x] 4.4 Update TypeScript route response types to match added fields. Governance impact: frontend remains structured-output consumer only.

## 5. Plan / Adjust / Replan E2E

- [x] 5.1 Add E2E test: `/api/v1/routes/plan` returns at least one local route with explainability and `generation_time_ms < 10000` under no-key/no-network conditions. Governance impact: verifies delivery fallback.
- [x] 5.2 Add E2E test: `/api/v1/routes/adjust` returns valid adjusted routes under no-key/no-network conditions. Governance impact: verifies dynamic adjustment stability.
- [x] 5.3 Add E2E test: `/api/v1/routes/replan` preserves completed stops or returns graceful partial route under no-key/no-network conditions. Governance impact: verifies route lifecycle continuity.
- [x] 5.4 Ensure failures in persistence or feedback recording do not fail route response. Governance impact: observability/persistence failure remains non-blocking.

## 6. Benchmark Suite

- [x] 6.1 Create `backend/scripts/benchmark_route_delivery.py` with fixed scenarios: couple date, parent-child half day, tourist day, weekend relaxation, city walk. Governance impact: adds delivery proof artifact.
- [x] 6.2 Benchmark outputs JSON with `runs`, `p50_ms`, `p95_ms`, `p99_ms`, `success_rate`, `failures`, and `degraded_rate`. Governance impact: quantifies performance and fallback.
- [x] 6.3 Add `backend/tests/performance/test_route_delivery_sla.py` asserting success_rate is 1.0 and P95 is below 10000ms in local fallback mode. Governance impact: enforces 10s competition target.

## 7. Frontend Lint Fix

- [x] 7.1 Fix React namespace/type setup errors in frontend tests without weakening route code types. Governance impact: no product behavior change.
- [x] 7.2 Fix `EmotionFeedCard.tsx` API/signature mismatch. Governance impact: no route behavior change.
- [x] 7.3 Fix `useAppStore` test mock data to satisfy `RecommendationItem.rank`. Governance impact: no runtime behavior change.
- [x] 7.4 Fix `vitest.config.ts` coverage threshold typing. Governance impact: no runtime behavior change.
- [x] 7.5 Run `npm run lint` from `go_now_frontend` and make it pass. Governance impact: delivery quality gate.

## 8. Verification and Delivery Evidence

- [x] 8.1 Run route backend tests covering optimizer, route polish, intelligent E2E, replanner, and delivery-lock tests. Governance impact: verifies route delivery path.
- [x] 8.2 Run the benchmark script and save/report P50, P95, P99, and success_rate. Governance impact: provides competition evidence.
- [x] 8.3 Run frontend lint and relevant frontend route/API tests. Governance impact: verifies UI delivery readiness.
- [x] 8.4 Update `openspec/changes/route-competition-delivery/tasks.md` checkboxes as work completes and prepare for verify/archive. Governance impact: OpenSpec traceability.
