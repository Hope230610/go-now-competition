# Route Planner Demo-Ready Upgrade

## Problem

The backend V2 route planning pipeline is **fully built** (EmotionRouteGraph → POIUniverse → ConstraintSolver → RouteOptimizer → Timeline), with 8 API endpoints, 8D scoring, constraint solver, replanner, tradeoff engine, and 50+ seed POIs all working. The frontend RouteResult/RouteCard/RouteTimeline/RouteCompareView components are also complete.

**But the system cannot be demoed end-to-end** due to 4 surgical gaps:

1. **RouteMap.tsx is broken** — relies on `window.AMap` but no script tag loads it. Map silently renders nothing.
2. **handleEliminateStop doesn't pass the POI to eliminate** — sends empty `completed_poi_ids` instead of the specific placeId.
3. **No demo script exists** to demonstrate the pipeline from terminal.
4. **Test assertions need UGC dimension compatibility fixes.**

## Design

### Fix 1: RouteMap.tsx — Rewrite to use amap-jsapi-loader

Refactor `RouteMap.tsx` to use the same `@amap/amap-jsapi-loader` pattern as `MapExplorer.tsx`:
- Load AMap via `AMapLoader.load()` with env vars (`VITE_AMAP_KEY`, `VITE_AMAP_SECURITY_CODE`)
- Add proper `map.destroy()` cleanup on unmount
- Support `highlightedRouteId` prop for card-click → map highlight
- Add loading/error states matching MapExplorer patterns

### Fix 2: handleEliminateStop — Pass placeId to replan

Update `RouteResult.tsx` line 205 to include the `placeId` in the `completed_poi_ids` array (as an eliminated/skip signal) or add it as `updated_constraints.excluded_poi_ids`. Since the replanner already supports POI exclusion via the completed_poi_ids mechanism, we mark the eliminated POI as "completed" (visited/skip) so it gets excluded from replanning.

### Fix 3: Demo Script

Create `backend/scripts/demo_route_planner.py`:
- Accept emotion + user_text as CLI args
- Call POST /routes/plan with mock data
- Call POST /routes/adjust
- Call POST /routes/replan
- Print formatted terminal output of route details
- Optionally dump JSON

### Fix 4: Test Compatibility

Run the existing test suite, fix any assertion failures related to UGC dimensions or missing fields.

## Tasks

| # | Task | Files | Deps |
|---|------|-------|------|
| 1 | Rewrite RouteMap to use amap-jsapi-loader | `go_now_frontend/src/components/route/RouteMap.tsx` | — |
| 2 | Fix handleEliminateStop to pass placeId | `go_now_frontend/src/pages/RouteResult.tsx` | — |
| 3 | Create demo script | `backend/scripts/demo_route_planner.py` | — |
| 4 | Run tests and fix failures | `backend/tests/` | — |
| 5 | End-to-end verification | Run demo + frontend | 1-4 |

## Success Criteria

- [ ] RouteMap renders with markers and polyline on RouteCard expand
- [ ] Eliminating a POI actually removes it from replanned route
- [ ] `python demo_route_planner.py --emotion fatigue` produces full route JSON
- [ ] All existing tests pass (≥90% pass rate)
