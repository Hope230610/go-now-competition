# Tasks: Route Engine Closure

## Section 1: Zustand Store Extension
- [x] Add `RouteSessionStatus` type and `RouteSessionState` interface to useAppStore.ts
- [x] Import `RoutePlanData` from apiService
- [x] Add `routeSession` state field to AppStore interface
- [x] Add `startRouteSession`, `arriveAtStop`, `completeRouteSession`, `abandonRouteSession`, `clearRouteSession` actions
- [x] Implement `arriveAtStop` to both mark-as-visited AND advance currentStopIndex

## Section 2: RouteCard Lifecycle UI
- [x] Add lifecycle props to RouteCardProps (routeSession, onStartRoute, onArriveAtStop, onCompleteRoute, onAbandonRoute)
- [x] Add "开始这条路线" button (idle state)
- [x] Add progress indicator + "已到达这里" button (active state)
- [x] Add "完成路线" / "放弃" buttons (active state)
- [x] Add abandon confirmation inline (two-step)
- [x] Add completed/abandoned status badges
- [x] Hide adjustment buttons when route is active/completed/abandoned

## Section 3: RouteResult Lifecycle Wiring
- [x] Import lifecycle API functions (startRoute, completeRoute, abandonRoute)
- [x] Import route session state/actions from useAppStore
- [x] Implement handleStartRoute (API call + store update)
- [x] Implement handleArriveAtStop (store update)
- [x] Implement handleCompleteRoute (API call + store update)
- [x] Implement handleAbandonRoute (API call + store update)
- [x] Pass all props to RouteCard
- [x] Auto-expand active route card

## Section 4: Seed Data Fix
- [x] Add 购物中心中庭 to seed_places.py
- [x] Add 市集广场 to seed_places.py
- [x] Add 深夜食堂 to seed_places.py
- [x] Add 艺术展览馆 to seed_places.py
- [x] Add 独立书店 to seed_places.py
- [x] Add 城市骑行道 to seed_places.py
- [x] Add 河畔咖啡 to seed_places.py

## Section 5: API Type Fix
- [x] Add `departure_time` and `emotion_map_confidence` to frontend RoutePlanResponse interface
