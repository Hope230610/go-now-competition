# Tasks — Route Planner Demo-Ready Upgrade

## Completed

- [x] **RouteMap.tsx rewrite** — Replaced broken `window.AMap` pattern with `@amap/amap-jsapi-loader`, added proper cleanup, loading/error states, highlighted stop support
- [x] **handleEliminateStop fix** — Now passes `placeId` in `completed_poi_ids` so replanner excludes the eliminated POI
- [x] **Demo script** — `backend/scripts/demo_route_planner.py` exercises plan→adjust→replan→feedback pipeline
- [x] **E2E test fix** — Mocked identity middleware and used correct mock path for `RoutePlanRepository`
- [x] **UGC test fix** — Updated assertion from 6→7 fields (noise_level addition)
- [x] **Repo test fix** — Fixed SQL assertion to check structure instead of parameterized value
- [x] **Full route test suite** — 81 unit/integration tests + 16 smoke tests = 97/97 passing
