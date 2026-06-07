## Context

Go Now 路线规划系统已具备完整的后端 pipeline：

```
Intent Parser → Emotion Need Mapping → Recovery Curve → Candidate Retrieval
→ LLM Route Planner → 8D Route Scorer → Timeline Generator → Dynamic Adjustment
```

后端 API 层也已完整：
- `POST /route-actions/start` — 记录 route_start 事件
- `POST /route-actions/complete` — 记录 route_complete 事件
- `POST /route-actions/abandon` — 记录 route_abort 事件
- `POST /routes/{route_id}/feedback` — 提交反馈

前端 `apiService.ts` 已封装 `startRoute()`、`completeRoute()`、`abandonRoute()`、`submitRouteFeedback()` 函数。

但前端没有任何组件调用这些函数。路线数据存在 `RouteResult.tsx` 的 `useState` 中，页面关闭即丢失。用户看到推荐路线后，没有"开始执行"的入口，也没有逐站打卡、完成或放弃的交互。

此外，`seed_place_scenes.py` 引用了 7 个不存在的 place name，导致 scene-based 路线评分缺失数据。

约束：
- Beta Freeze 有效（2026-06-04 启用），本次变更分类为 UX Polish + Data
- 禁止新增页面、Tab、Prompt 体系、AI Pipeline 步骤、外部依赖
- 所有路线生命周期事件通过已有后端 API 触发
- 保持 AI 语气温暖、低压力、陪伴感

## Goals / Non-Goals

**Goals:**

- 闭合路线生命周期：选择 → 开始 → 逐站打卡 → 完成/放弃
- 路线状态持久化到 Zustand，支持页面切换恢复
- 修复 seed_place_scenes.py 的 7 个断联引用
- 验证 AMAP_API_KEY 配置有效性

**Non-Goals:**

- 新增路线规划页面或 Tab
- 修改后端 RouteEvent 模型或 API 接口
- 新增 Prompt 或 AI Pipeline 步骤
- 实现 GPS 自动打卡（手动触发即可）
- 实现路线导航功能（使用外部地图 app 跳转即可）

## Decisions

### Decision 1: Route Session State 放入 useAppStore，不新建独立 store

**选择**：在现有 `useAppStore.ts` 中新增 route session 字段（activeRoute、routeSessionId、currentStopIndex、routeStatus）。

**理由**：
- useAppStore 已有 actionSession、emotionAnalysis 等相关状态，route session 与之逻辑连续
- 新建独立 store 增加心智负担，且 RouteResult.tsx 已经在用 useAppStore
- Zustand 单 store 足以管理当前复杂度，不需要状态切片

**字段定义**：

```typescript
// Route session state — added to AppStore
activeRoute: RoutePlanData | null;
routeSessionId: string | null;       // 后端 route event 的 route_id
currentStopIndex: number;             // 当前执行到第几站 (0-based)
routeStatus: 'idle' | 'selected' | 'in_progress' | 'completed' | 'abandoned';

setActiveRoute: (route: RoutePlanData | null) => void;
setRouteSessionId: (id: string | null) => void;
setCurrentStopIndex: (index: number) => void;
setRouteStatus: (status: RouteSessionStatus) => void;
startRouteSession: (route: RoutePlanData) => Promise<void>;
arriveAtStop: (stopIndex: number) => void;
completeRouteSession: () => Promise<void>;
abandonRouteSession: (reason?: string) => Promise<void>;
resetRouteSession: () => void;
```

**替代方案**：
- 独立 `useRouteStore.ts` → 增加文件数量和导入复杂度，当前规模不值得
- 保持 useState → 页面离开数据丢失，无法闭合生命周期

### Decision 2: "开始路线" 按钮放在 RouteCard 展开区域底部

**选择**：在 RouteCard 的展开区域（Adjustment Buttons 下方）新增"开始这条路线"主操作按钮。

**理由**：
- 用户先看详情、看评分、看时间线，再决定是否开始——符合决策流程
- 按钮放在展开区域底部，与 Adjustment Buttons 形成"调整 → 确认开始"的自然流程
- 不放在卡片头部，避免用户在未查看详情时误触

**交互设计**：
- 未选择时：展开区域底部显示"开始这条路线"按钮（主色渐变）
- 已开始但非当前卡片：显示"切换到此路线"
- 已开始且是当前卡片：显示当前进度（"正在执行 · 第 2/4 站"）

### Decision 3: 路线执行使用逐站手动打卡，不做 GPS 自动检测

**选择**：用户手动点击"到达这里"按钮推进 currentStopIndex，不使用 Geolocation API 自动检测。

**理由**：
- GPS 自动打卡需要后台定位权限、电池消耗、复杂的地理围栏逻辑
- 手动打卡在 MVP 阶段足够验证"用户是否真的走完了路线"
- Beta Freeze 约束：不做新功能，只做体验闭合
- 后端 poi_arrive 事件只需 stop_index，不依赖 GPS 坐标

**交互设计**：
- RouteResult 页面顶部显示"路线进行中"状态条
- 当前站点高亮，下方显示"到达这里"按钮
- 点击后 currentStopIndex++，调用后端记录 poi_arrive 事件
- 最后一站完成后提示"完成路线"或"继续探索"

### Decision 4: 放弃路线需要选择原因，但不强制填写

**选择**：点击"放弃路线"时弹出底部 Sheet，提供预设原因选项（太累了/改主意了/天气不好/时间不够），可选填文字。

**理由**：
- ABANDONED 事件的 reason 字段对行为学习有价值（abandonment_triggers 分析）
- 预设选项降低用户填写压力
- 不强制填写——直接关闭 Sheet 也视为放弃（reason=null）

### Decision 5: Seed 数据修复补充 7 个缺失地点，带合理真实信息

**选择**：在 `seed_places.py` 中新增 7 条地点记录，使用真实城市中的合理坐标。

**补充地点清单**：

| Place Name | City | Place Type | 用途 |
|------------|------|------------|------|
| 购物中心中庭 | 上海 | shopping_mall | people_watching scene |
| 市集广场 | 上海 | market | people_watching + photo scene |
| 深夜食堂 | 上海 | food | comfort_food scene |
| 艺术展览馆 | 上海 | museum | photo_exploration scene |
| 独立书店 | 上海 | bookstore | focus_session + quiet scene |
| 城市骑行道 | 上海 | park | gentle_walk + urban_escape scene |
| 河畔咖啡 | 上海 | cafe | quiet_recovery + gentle_walk scene |

**理由**：
- 这 7 个地点是 seed_place_scenes.py 的 scene associations 所引用的
- 每个地点都关联 seed_place_scenes.py 中定义的 scene_id 和 affinity
- 使用上海真实地理范围内的合理坐标
- 补充后 scene-based 评分覆盖率从 6/13 提升到 13/13

### Decision 6: AMAP_API_KEY 验证作为独立 task，不做自动修复

**选择**：验证 .env.dev 中 AMAP_API_KEY 是否有效（通过 dry-run 调用），如果无效记录 issue，不自动修改。

**理由**：
- API key 是外部服务凭证，不应在代码中自动替换
- 验证后如果无效，需要用户手动去高德开放平台申请/续期
- AMAP_ENV_ARCHITECTURE memory 记录了 key 必须在 Settings 和 POIConfig 两处声明

## Architecture

### Route Session Lifecycle State Machine

```
  idle
    │
    ▼ (用户选择路线，点击"开始这条路线")
  selected ──→ startRoute(route_id) ──→ in_progress
                                            │
                              ┌──────────────┼──────────────┐
                              ▼              ▼              ▼
                        poi_arrive      route_complete   route_abandon
                        (逐站推进)      (最后一站后)     (任何时候)
                              │              │              │
                              ▼              ▼              ▼
                        currentStopIndex++  completed      abandoned
                        继续 in_progress    → idle         → idle
```

### Frontend Component Wiring

```
RouteResult.tsx
  ├── reads: useAppStore.activeRoute, routeStatus, currentStopIndex
  ├── RouteCard (per route)
  │     ├── 展开区: "开始这条路线" 按钮 → startRouteSession()
  │     └── 执行中: 进度指示器 (第 N/Total 站)
  ├── 执行状态条 (routeStatus === 'in_progress')
  │     ├── 当前站点名称 + "到达这里" 按钮 → arriveAtStop()
  │     ├── "完成路线" 按钮 → completeRouteSession()
  │     └── "放弃路线" 按钮 → 底部 Sheet → abandonRouteSession()
  └── RouteCompareView (不变)
```

### Zustand Store Extension

```typescript
// useAppStore.ts — new fields
activeRoute: RoutePlanData | null;
routeSessionId: string | null;
currentStopIndex: number;
routeStatus: 'idle' | 'selected' | 'in_progress' | 'completed' | 'abandoned';

// compound actions
startRouteSession(route)  → setActiveRoute + setRouteStatus('in_progress')
                          + startRoute(route.route_id) + setRouteSessionId
arriveAtStop(index)       → setCurrentStopIndex(index) + submitRouteFeedback (poi_arrive)
completeRouteSession()    → completeRoute(routeSessionId) + setRouteStatus('completed')
                          + reset after 3s
abandonRouteSession()     → abandonRoute(routeSessionId, reason) + setRouteStatus('abandoned')
                          + reset after 3s
resetRouteSession()       → all fields back to initial
```

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| 用户开始路线后关闭 app，再次打开时状态丢失 | Zustand 是内存 store，刷新即丢失。MVP 阶段可接受。未来可通过 zustand/middleware/persist 持久化到 localStorage |
| startRoute() API 调用失败 | try/catch + toast 提示"操作失败，请重试"，不改变 UI 状态 |
| Seed 数据坐标不精确 | Seed 数据用于开发/演示，不要求精确到门牌号。真实 POI 由 Amap API 动态获取 |
| AMAP_API_KEY 无效导致 POI 搜索失败 | 验证 task 会检查，如无效则记录 issue。系统已有 fallback 到 seed 数据的降级路径 |
| 路线执行中用户切换到其他路线 | 支持切换——旧路线自动 abandon，新路线 start。或保留旧路线进度，允许用户多路线并行（简化版：单路线模式，切换即 abandon） |
