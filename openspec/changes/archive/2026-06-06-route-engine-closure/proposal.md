## Why

Go Now 的路线规划系统经过 Route Agent V1 和 Route Intelligence Enhancement 两轮迭代，**后端 pipeline 已经完整**：Intent Parser → Emotion Need Mapping → Recovery Curve → Candidate Retrieval → LLM Route Planner → 8D Scorer → Timeline → Dynamic Adjustment。

但从用户视角看，**路线功能是一个死胡同**：

1. **路线是"看完就走"的**：用户看到 RouteCard，展开看看详情，然后...就没有然后了。前端 `apiService.ts` 已经定义了 `startRoute()`、`completeRoute()`、`abandonRoute()` 三个生命周期 API，但**从未被任何组件调用**。后端 `RouteEvent` 模型（route_view/route_select/route_start/poi_arrive/route_complete/route_abort）和 `FeedbackService` 完整实现，但前端没有触发器。

2. **路线数据是临时的**：RouteResult.tsx 用 `useState` 存储路线数据，离开页面就消失。Zustand store 有 actionSession、emotionAnalysis、recommendations，但没有 route session 状态。用户无法"选了一条路线 → 开始执行 → 到达某个点 → 完成或放弃"。

3. **Seed 数据有 7 个断联引用**：`seed_place_scenes.py` 引用了 "购物中心中庭"、"市集广场"、"深夜食堂"、"艺术展览馆"、"独立书店"、"城市骑行道"、"河畔咖啡" 7 个 place name，但 `seed_places.py` 中不存在这些地点。结果：这些 scene associations 静默失败，scene-based 路线评分缺失大量数据。

**Beta Freeze 下的定位**：本次变更是 UX Polish（闭合路线生命周期体验）和 Data（修复 seed 数据质量），不新增页面、不新增 AI Pipeline 步骤、不新增 prompt 体系。

## What Changes

### Gap 1: RouteSession 生命周期闭合

- **RouteCard.tsx**：新增"开始路线"按钮（路由选择后触发），显示路线执行状态（未开始/进行中/已完成/已放弃）
- **RouteResult.tsx**：选择路线时调用 `startRoute()`，路线执行中提供"到达该站"/"完成路线"/"放弃路线"交互
- **路线执行状态 UI**：当前执行到第几站（currentStopIndex），已完成的站点标记，可选的地图导航跳转

### Gap 2: Route State 持久化到 Zustand

- **useAppStore.ts**：新增 route session 状态（activeRoute、routeSessionId、currentStopIndex、routeStatus）
- 路线数据从 RouteResult.tsx 的 useState 迁移到 Zustand，支持页面切换后恢复
- 路线执行进度持久化，支持"退出后回来继续"

### Gap 3: Seed 数据修复

- **seed_places.py**：新增 7 个缺失地点（购物中心中庭、市集广场、深夜食堂、艺术展览馆、独立书店、城市骑行道、河畔咖啡），包含合理的坐标、类型、标签、情绪关联
- **AMAP_API_KEY 验证**：确认 .env.dev 中 API key 有效，poi_client 能正常调用

## Capabilities

### New Capabilities

- `route-session-lifecycle`: 路线会话生命周期——从选择路线到开始执行、逐站打卡、完成/放弃的完整闭环，前端触发后端 RouteEvent 持久化
- `route-state-persistence`: 路线状态 Zustand 持久化——activeRoute、currentStopIndex、routeStatus 跨页面存活

### Modified Capabilities

- `seed-data-quality`: 修复 seed_place_scenes.py 的 7 个断联引用，确保 scene associations 完整

## Impact

- **前端修改**：`RouteCard.tsx`（开始路线按钮 + 状态指示）、`RouteResult.tsx`（生命周期事件触发）、`useAppStore.ts`（route session state）、`apiService.ts`（无变更，已有函数）
- **后端修改**：无新增代码，已有 API (`/route-actions/start`、`/route-actions/complete`、`/route-actions/abandon`、`/routes/{route_id}/feedback`) 已完整
- **Seed 数据**：`seed_places.py` 新增 7 条地点记录 + 情绪关联
- **Migration**：无新增 migration
- **Beta Freeze 合规**：UX Polish（路线体验闭合）+ Data（seed 修复），无新页面、无新 prompt、无新 pipeline 步骤
