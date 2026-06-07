## 1. ConstraintSolver Type Fix (Backend)

- [x] 1.1 Add `_normalize_budget_level(budget_level: str) -> int` helper to `solver.py` that maps "low"→1, "medium"→2, "high"→3. Add inverse `_denormalize_budget_level(level: int) -> str` mapping 1→"low", 2→"medium", 3→"high". Governance: no boundary impact, internal utility only.
- [x] 1.2 Fix `_evaluate_budget()` in `solver.py:198` — change signature to accept str, call normalizer inside, use int for all arithmetic (`max(1, normalized)`, range comparisons). Governance: no boundary impact.
- [x] 1.3 Fix constraint relaxation in `solver.py:125` — normalize current budget_level to int before `min(3, ... + 1)`, then denormalize back to str for ConstraintSet construction. Governance: no boundary impact.
- [x] 1.4 Add `"high"` to `QueueTolerance` enum definition. Fix `solver.py:131` relaxation to use `QueueTolerance.HIGH` instead of raw string `"high"`. Governance: no boundary impact, enum is internal.

## 2. CandidateRetriever Filter Wiring (Backend)

- [x] 2.1 Wire `_parse_open_hours()` into `retrieve_candidates()` main loop — call it before scoring, filter out POIs that are closed at departure_time. Default to "open" when operating_hours data is missing. Governance: no boundary impact.
- [x] 2.2 Verify price_level filter works end-to-end after ScenePlaceMatcher populates score_breakdown (blocked by Task 3.1). Write a unit test that confirms price filtering actually removes over-budget POIs. Governance: no boundary impact.
- [x] 2.3 Verify weather_suitability filter works end-to-end after ScenePlaceMatcher populates score_breakdown (blocked by Task 3.2). Write a unit test that confirms weather filtering actually affects candidate ranking. Governance: no boundary impact.

## 3. ScenePlaceMatcher Score Breakdown Population (Backend)

- [x] 3.1 Add `price_level` key to `score_breakdown` dict in `ScenePlaceMatcher.match()` — map place price_tier ("$"→1, "$$"→2, "$$$"→3, default→2). Governance: no boundary impact, additive data.
- [x] 3.2 Add `weather_suitability` key to `score_breakdown` dict in `ScenePlaceMatcher.match()` — map place indoor_outdoor tag (indoor→0.9, outdoor→0.5, mixed→0.7, unknown→0.6). Governance: no boundary impact, additive data.

## 4. RouteOptimizer Exception Guard (Backend)

- [x] 4.1 Wrap `RouteOptimizer.optimize()` body in try/except Exception — log the exception with traceback, return empty list. Ensure the method signature return type remains `list[RoutePlan]`. Governance: no boundary impact.

## 5. Frontend Type Sync (Frontend)

- [x] 5.1 Add `departure_probability?: number` to `RoutePlanData` interface in `apiService.ts`. Governance: no boundary impact, additive type field.
- [x] 5.2 Add `history_affinity?: number` to `RouteScoreBreakdown` interface in `apiService.ts`. Governance: no boundary impact.
- [x] 5.3 Add `budget_level?: string` to `ConstraintSet` interface in `apiService.ts`. Governance: no boundary impact.
- [x] 5.4 Add `departure_time?: string` and `weather?: string` to `RoutePlanRequest` interface in `apiService.ts`. Governance: no boundary impact.

## 6. Frontend `any` Cast Removal (Frontend)

- [x] 6.1 Fix `RouteCard.tsx:86` — replace `(route as any).departure_probability` with typed `route.departure_probability` (after Task 5.1). Governance: no boundary impact.
- [x] 6.2 Fix `RouteCompareView.tsx:38` — replace `(r as any).departure_probability` with typed access. Governance: no boundary impact.
- [x] 6.3 Fix `RouteCompareView.tsx:40` — replace `(r.route_score.breakdown as any)[dim.key]` with Record<string, number> typed indexing or explicit field access per dimension. Governance: no boundary impact.
- [x] 6.4 Fix `RouteResult.tsx:113` — replace `adjustmentType as any` with proper AdjustmentType string literal union type. Governance: no boundary impact.
- [x] 6.5 Fix `RouteMap.tsx` `any` refs — add minimal AMap type declarations for `window.AMap` and `mapInstanceRef.current`. Governance: no boundary impact.

## 7. Frontend Navigation Flow Fix (Frontend)

- [x] 7.1 Verify Home → Analysis → RouteResult works without going through Result page. Ensure `emotionAnalysis` is available in Zustand store when navigating directly to `/routes`. Add guard in RouteResult that redirects to Home if emotionAnalysis is null. Governance: no boundary impact.
- [x] 7.2 Add geolocation fallback indicator in RouteResult — show a non-blocking toast/banner when using default Beijing coordinates instead of real location. Governance: no boundary impact, UX polish.

## 8. RouteTimeline Completeness (Frontend)

- [x] 8.1 Audit RouteTimeline.tsx to confirm all required fields render: departure time, POI order, dwell time, transport mode, total duration, route score. Fill any gaps. Governance: no boundary impact.
- [x] 8.2 Verify timeline uses real departure_time from API response (not hardcoded 14:00). Confirm time calculations are correct across stops. Governance: no boundary impact.

## 9. Smoke Tests (Backend)

- [x] 9.1 Create `tests/smoke/test_route_stabilization.py` with 5 test cases: fatigue+walk, stress+eat, weekend+relax, date+couple, budget+limited. Each verifies RoutePlanResponse is non-empty, has >= 3 POIs, timeline exists, score exists. Governance: no boundary impact, test-only.
- [x] 9.2 Run smoke tests against local backend. Fix any failures. Governance: no boundary impact.

## 10. Lint & Integration Verification (Frontend)

- [x] 10.1 Run `npm run lint` in go_now_frontend — fix all route-module errors. Verify zero `any` types in route components. Governance: no boundary impact.
- [x] 10.2 Manual smoke test: Home → emotion input → Analysis → Result → RouteResult. Verify route cards render, timeline shows, score breakdown visible. Governance: no boundary impact.
