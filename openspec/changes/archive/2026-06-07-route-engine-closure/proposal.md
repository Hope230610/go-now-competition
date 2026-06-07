# Route Engine Closure

## Summary
Close the route planning loop — connect the already-built backend route lifecycle endpoints to the frontend, persist route session state in Zustand, and fix broken seed data references.

## Motivation
The backend route planning pipeline is fully implemented (IntentParser, POIUniverse, RouteOptimizer, ConstraintSolver, TimelineGenerator, PreferenceLearningService, FeedbackService). But three gaps prevent a working end-to-end demo:

1. **Route lifecycle not wired** — `startRoute()`, `completeRoute()`, `abandonRoute()` are defined in apiService.ts but never called from any component
2. **Route state ephemeral** — route data lives in `useState` in RouteResult.tsx, lost on navigation
3. **Seed data broken** — `seed_place_scenes.py` references 7 place names that don't exist in `seed_places.py`

## Scope

### In scope
- Add `RouteSessionState` to Zustand store (route ID, status, current stop, visited stops)
- Add "开始这条路线" / "已到达" / "完成路线" / "放弃" buttons to RouteCard
- Wire lifecycle events in RouteResult.tsx to backend API calls
- Fix 7 missing seed places in seed_places.py
- Add missing `departure_time` field to frontend `RoutePlanResponse` interface

### Out of scope
- New pages or tabs (Beta Freeze)
- New prompt systems or AI pipeline steps
- GPS-based automatic stop detection
- Route replanning UI

## Beta Freeze compliance
Classified as **UX Polish** (route lifecycle closure) + **Data** (seed data fix). No new pages, no new strategies, no new dependencies.
