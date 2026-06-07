## Why

当前路线规划系统存在关键实现缺陷：session header 不一致导致前端无法关联路线结果，约束条件未正确定义导致求解器失败，高德真实路网时间未接入优化器导致推荐路线时间估算不准，用户偏好未闭环接入导致无法个性化推荐。这些缺陷阻断了从「原型演示」到「端到端可执行闭环」的跨越，必须在 Beta 验证阶段之前修复。

## What Changes

- 修复 `/routes/plan` 端点的 session header 映射（X-Session-Id ↔ X-Device-ID）及 constraints 未定义 bug
- 将高德真实路网时间注入 RouteOptimizer 评分管线，替换当前直线距离估算
- 接入用户偏好画像（cold-start → 历史融合），实现个性化权重生成与反馈学习
- 修复 UGC batch_processor 的 poi_name → poi_id 映射，补充高德实时 POI 的 UGC 特征融合
- 修复全部路线相关测试（75 条），确认前端 RouteCard / RouteResult 展示正确
- 在 RouteCard 中可视化 tradeoff 权衡（美食质量/排队风险/时间预算/路线效率）

## Capabilities

### New Capabilities

- `route-closed-loop-integration`: 端到端路线规划闭环集成 —— session 持久化修复、约束定义修复、真实路网时间接入、用户偏好闭环、UGC 映射修复的集成验证规格

### Modified Capabilities

- `route-planning`: 升级管线步骤 6 为真实路网时间（Amap 驾行/步行时间），新增 session header 标准化要求
- `route-optimizer`: 评分公式中的 distance_cost/time_cost 维度改为基于高德真实路网时间计算
- `preference-learning`: 新增 cold-start → 历史画像融合逻辑，偏好权重随路线完成/放弃事件自动更新
- `route-feedback-engine`: 路线完成事件触发偏好画像更新，ABANDONED 事件写入负反馈信号
- `route-ui`: RouteCard 展示 tradeoff 权衡标签（gain/sacrifice 可视化）

## Impact

- **后端**: `routes.py` (session/constraints), `recovery_route_generator.py` (路网时间注入), `optimizer.py` (评分公式), `batch_processor.py` (poi_id 映射), `universe.py` (UGC 融合), preference/feedback service 层
- **前端**: `RouteCard.tsx` / `RouteResult.tsx` (tradeoff 可视化), `apiService.ts` (header 映射)
- **数据**: route_plans / route_stops / route_events 表迁移验证
- **测试**: 75 条路线相关测试修复，前端 build + lint 通过
- **依赖**: 高德 API 驾行时间接口（已有 key，需确认配额）
