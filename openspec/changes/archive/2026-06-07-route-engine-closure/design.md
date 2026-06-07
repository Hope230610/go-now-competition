# Design: Route Engine Closure

## Decision 1: Route session state in Zustand (not a new store)

Route session state is added directly to the existing `useAppStore` rather than creating a separate store. Rationale: the store already holds `emotionAnalysis`, `recommendations`, and `actionSession` — route session is a natural extension of the same user session.

```typescript
interface RouteSessionState {
  routeId: string;
  route: RoutePlanData;      // full route data for UI rendering
  status: RouteSessionStatus; // idle | started | completed | abandoned
  currentStopIndex: number;   // which stop the user is at
  visitedStops: number[];     // indices of visited stops
  startedAt: string;
  completedAt: string | null;
}
```

## Decision 2: Manual stop-by-stop check-in (no GPS)

Stop arrival is manual — user taps "已到达这里" button. This avoids GPS permission complexity and works offline. The `arriveAtStop` action both marks the stop as visited AND advances `currentStopIndex` to the next stop.

## Decision 3: "Start route" button placement

The "开始这条路线" button appears in RouteCard's expanded area, replacing the adjustment buttons when no session is active. This keeps the default view clean — users see the route overview first, then expand to start.

## Decision 4: Active route auto-expands

When a route session is active, the active RouteCard is forced open (`isExpanded` is true regardless of `expandedIndex`). This ensures the user always sees their progress without needing to manually expand.

## Decision 5: Abandon confirmation

"放弃" shows a two-step confirmation inline (not a modal) with "确定放弃" / "继续路线" options. This matches the app's low-pressure design philosophy — no jarring modals.

## Decision 6: API failure resilience

All lifecycle API calls (`startRoute`, `completeRoute`, `abandonRoute`) are wrapped in try/catch. On failure, the local state is still updated — the UI stays responsive even if the backend is unreachable. The backend event is best-effort.

## Decision 7: Seed data — 7 missing places

Added to `seed_places.py` with realistic Shanghai coordinates:
- 购物中心中庭 (shopping, 浦东)
- 市集广场 (market, 徐汇)
- 深夜食堂 (food, 黄浦)
- 艺术展览馆 (culture, 浦东)
- 独立书店 (bookstore, 徐汇)
- 城市骑行道 (sports, 浦东)
- 河畔咖啡 (cafe, 静安)

Each has 2 emotion associations matching the scene types referenced in `seed_place_scenes.py`.
