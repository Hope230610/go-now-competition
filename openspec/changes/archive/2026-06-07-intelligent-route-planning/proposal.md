## Why

当前路线规划系统有完整 spec 设计（route-planning, ugc-intelligence, route-optimizer 等），但实现停留在 Demo 阶段：路线时间基于估算而非高德真实路网，缺少可解释性（用户不知道为什么推荐这条路线），route plan 仅存内存无法跨请求保持。答辩演示需要：输入"想吃好但不想排队，三小时内"→ 输出三条差异化路线，每条附带 Gain/Sacrifice 标签和简明解释。这要求把现有 spec 落地为可执行、可解释、可持久化的系统。

## What Changes

- **新增 TradeoffEngine**：对候选路线做多目标权衡分析，输出每条路线的 Gain/Sacrifice 标签及自然语言解释
- **新增 Route Plan 持久化**：route plans、stops、adjust/replan context 写入 PostgreSQL，不依赖内存缓存
- **增强路线时间精度**：接入高德路径规划 API（步行/驾车/公交），用真实路网时间替换估算时间
- **增强营业时间校验**：出发时间 + 真实行程时间 → 逐站校验营业时间，不可达 POI 淘汰或重排
- **增强 UGC 参与评分**：UGCFeatureVector 正式接入 RouteScorer，排队风险、噪音水平等维度影响路线排序
- **前端 RouteResult 差异化展示**：三条路线并列，每条附带 Tradeoff 标签和推荐理由

## Capabilities

### New Capabilities

- `tradeoff-engine`：多目标权衡分析引擎，对候选路线计算 Gain/Sacrifice 维度，生成结构化标签和自然语言解释
- `route-plan-persistence`：Route Plan 持久化层，支持 plan/stops/context 的 CRUD，跨进程跨设备访问
- `amap-route-integration`：高德路径规划 API 集成，获取真实步行/驾车/公交路网时间，用于路线时间计算和站点校验

### Modified Capabilities

- `route-planning`：管线升级——加入 TradeoffEngine 步骤，接入真实路网时间，UGC 特征参与评分
- `route-scoring`：评分维度扩展——增加 UGC fit、真实时间偏差、营业时间可达性等维度
- `route-ui`：前端升级——RouteResult 页面展示三条差异化路线、Tradeoff 标签、推荐理由、重规划操作

## Impact

- **后端新增**：`app/services/tradeoff_engine.py`、`app/services/amap_route_client.py`、`app/models/route/` (RoutePlan, RouteStop, TradeoffResult)
- **后端修改**：`route_optimizer.py`（接入真实时间）、`route_scorer.py`（UGC 维度）、`routes.py`（持久化）
- **数据库**：新增 `route_plans`、`route_stops` 表（Alembic migration）
- **前端修改**：`RouteResult.tsx`（差异化路线展示 + Tradeoff 标签）
- **依赖**：高德路径规划 API（已有 AMAP_API_KEY）
- **测试**：修复现有 75 条测试 + 新增端到端验收测试
