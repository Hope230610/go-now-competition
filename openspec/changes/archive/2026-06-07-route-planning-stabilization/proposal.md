## Why

The Route Planning pipeline has all core components built but is not stable enough for demo. A full audit reveals: V2 ConstraintSolver crashes on every request due to `budget_level` type mismatch (str vs int), silently forcing all traffic to V1. V1's price/weather filters are dead code — `ScenePlaceMatcher` never populates the required `score_breakdown` keys. Business hours filter exists but is never called. The frontend has 6 `any` casts in route components and missing type fields (`departure_probability`, `history_affinity`). The goal is zero new features — only fix, wire, and stabilize what exists into a demo-ready pipeline.

## What Changes

- **Fix ConstraintSolver type system**: Normalize `budget_level` string ("low"/"medium"/"high") to int (1/2/3) at the boundary. Fix `queue_tolerance` invalid enum value "high" in relaxation logic.
- **Wire dead filters in CandidateRetriever**: Call `_parse_open_hours()` in `retrieve_candidates()`. Populate `price_level` and `weather_suitability` in `ScenePlaceMatcher.score_breakdown` so budget/weather filters take effect.
- **Add exception guard to RouteOptimizer**: Wrap `optimize()` in try/except, return empty list on failure instead of propagating exceptions.
- **Sync frontend route types**: Add `departure_probability` to `RoutePlanData`, `history_affinity` to `RouteScoreBreakdown`, `budget_level` to `ConstraintSet`, `departure_time`/`weather` to `RoutePlanRequest`. Remove all `any` casts in route components.
- **Fix RouteResult flow**: Ensure Analysis -> RouteResult works without going through Result page first. Add geolocation fallback indicator.
- **Verify Timeline completeness**: Ensure all timeline fields render (departure time, POI order, dwell time, transport mode, total duration, route score).

## Capabilities

### New Capabilities

_(None — this is a stabilization change, no new capabilities.)_

### Modified Capabilities

- `constraint-solver`: Budget level type normalization, queue_tolerance enum fix in relaxation
- `route-optimizer`: Add exception guard for optimize() stability
- `scene-place-matching`: Populate missing price_level and weather_suitability in score_breakdown
- `route-planning`: Wire business hours filter into candidate retrieval pipeline
- `route-ui`: Frontend type sync, remove `any` casts, fix navigation flow

## Impact

- **Backend files**: `solver.py`, `candidate_retriever.py`, `scene_place_matcher.py`, `optimizer.py`, `recovery_route_generator.py`, `routes.py`
- **Frontend files**: `apiService.ts`, `RouteResult.tsx`, `RouteCard.tsx`, `RouteCompareView.tsx`, `RouteTimeline.tsx`, `RouteMap.tsx`
- **No API breaking changes**: All fixes are internal behavior corrections, response shapes are additive
- **No new dependencies**: Pure code fixes
- **Governance**: No impact on runtime boundaries or spec governance
