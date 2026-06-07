# Tasks — Emotion Route Engine Polish

## 1. Schema 扩展（后端）

- [x] 1.1 在 `backend/app/schemas/route.py` 新增 `EliminatedPOI` Pydantic 模型（place_id, place_name, reason, reason_category 枚举）
- [x] 1.2 在 `RoutePlanResponse` 中新增 `eliminated_pois: List[EliminatedPOI] = []` 和 `cold_start: bool = False` 字段
- [x] 1.3 在前端 `apiService.ts` 的 `RoutePlanResponse` TypeScript 接口中同步新增字段

## 2. 冷启动策略（后端）

- [x] 2.1 在 `backend/app/services/preference_learning/service.py` 新增 `build_cold_start_profile(intent: ParsedIntent) -> dict` 函数
- [x] 2.2 在 `backend/app/api/v1/routes.py` 的 POST /routes/plan 端点中，profile 为空时调用 build_cold_start_profile 并标记 cold_start=True
- [x] 2.3 确保冷启动 profile 不写入数据库（临时对象）

## 3. 淘汰 POI 追踪（后端）

- [x] 3.1 在 `backend/app/services/route_planner/candidate_retriever.py` 中，ConstraintSolver 过滤时收集被淘汰 POI 及原因
- [x] 3.2 在 V2 pipeline 的 RouteOptimizer 逻辑中，收集未入选 Top 3 的候选 POI 及原因
- [x] 3.3 在 `recovery_route_generator.py` 的 `generate_v2()` 返回值中携带 eliminated_pois
- [x] 3.4 在 `routes.py` 的 POST /routes/plan 响应中包含 eliminated_pois（最多 5 个，按严重度排序）

## 4. POI 种子数据（数据层）

- [x] 4.1 创建 `backend/app/db/seed_ugc_features.py` — 为现有种子 POI 填充 7 维 UGC 特征向量（≥40 个 POI）
- [x] 4.2 扩展 `backend/app/db/seed_place_scenes.py` — 确保所有种子 POI 至少关联 1 个 scene
- [x] 4.3 扩展 `backend/scripts/seed_emotion_profiles.py` — 确保所有种子 POI 有 emotion_profiles 记录
- [x] 4.4 为 seed_places.py 中缺失 rating/price_level 的 POI 补充数据
- [x] 4.5 编写 `backend/app/db/seed_all.py` — 统一执行所有种子脚本

## 5. 前端约束配置 UI

- [x] 5.1 在 `go_now_frontend/src/pages/RouteResult.tsx` 添加可折叠约束配置面板组件
- [x] 5.2 实现时间预算、步行距离、排队容忍、美食偏好、节奏 5 个分段按钮
- [x] 5.3 约束变更后调用 `planRoutes()` 并传入新约束参数
- [x] 5.4 页面加载时显示约束摘要（折叠态）

## 6. 前端反馈 UI

- [x] 6.1 在 `RouteCard` 组件中添加 👍/👎 反馈按钮
- [x] 6.2 按钮点击调用 `submitRouteFeedback()` 并有视觉反馈（toast + 按钮状态）
- [x] 6.3 在路线列表下方添加淘汰 POI 折叠展示区域
- [x] 6.4 cold_start=true 时显示引导文案

## 7. 端到端验证

- [x] 7.1 编写 `tests/test_route_pipeline_e2e.py` — 端到端测试 V2 pipeline 生成路线
- [x] 7.2 验证上海坐标 + 疲劳情绪 → 返回 ≥2 条路线 + eliminated_pois
- [x] 7.3 验证冷启动（无历史偏好）→ 返回合理路线 + cold_start=True
- [x] 7.4 验证约束变更 → 路线内容相应变化

## 依赖图

```
1 (Schema) ──→ 2 (Cold Start) ──→ 7 (验证)
   │                                   ↑
   ├──→ 3 (Eliminated POIs) ──────────┤
   │                                   │
4 (Seed Data) ───────────────────────→─┤
                                       │
5 (约束 UI) ──→ 6 (反馈 UI) ─────────→─┘
```

任务 1/2/3/4 可并行；任务 5 依赖 1（schema）；任务 6 依赖 1+5；任务 7 依赖所有前置。
