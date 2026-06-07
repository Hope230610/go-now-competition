## Context

路线规划闭环当前由 6 个核心模块组成：`routes.py`（API 层）、`recovery_route_generator.py`（管线编排）、`optimizer.py`（组合优化）、`solver.py`（约束求解）、`universe.py`（POI 池）、`batch_processor.py`（UGC 导入）。各模块已独立可运行，但集成层存在 3 类阻断性问题：

1. **Session 断裂**: 前端 `X-Device-ID` 与后端 `X-Session-Id` 未统一，导致路线结果无法跨请求关联
2. **时间估算不准**: 优化器使用直线距离/估算时间，未接入高德驾行时间 API
3. **偏好未闭环**: 用户偏好画像存在但未注入评分管线，反馈事件未触发画像更新

现有 spec 体系（`route-planning`、`route-optimizer`、`preference-learning`、`route-feedback-engine`、`tradeoff-engine`、`route-ui`）已覆盖大部分行为规格，本次变更聚焦于将这些 spec 的实现缺口补齐并端到端连通。

## Goals / Non-Goals

**Goals:**
- 修复 session header 映射，使前端 device_id 直接作为后端 session_id
- 将高德驾行/步行时间注入 optimizer 评分管线的 distance_cost/time_cost 维度
- 实现 cold-start → 历史画像融合的偏好权重生成，路线完成/放弃事件触发画像更新
- 修复 UGC batch_processor 的 poi_name → poi_id 映射逻辑
- 确保前端 RouteCard 展示 tradeoff 权衡标签
- 全部 75 条路线测试通过，前端 build + lint 通过

**Non-Goals:**
- 不新增推荐策略（Beta Freeze 约束）
- 不新增 Prompt 体系
- 不新增 AI Pipeline 步骤
- 不做大规模并发优化或缓存层重构
- 不新增外部依赖

## Decisions

### D1: Session Header 统一策略

**决策**: 前端 `X-Device-ID` 直接映射为后端 `user_session_id`，不引入额外 session 管理层。

**理由**: 当前系统使用 in-memory cache + PostgreSQL 双写，引入独立 session 层增加复杂度但无实际收益。device_id 本身已是用户标识，直接复用。

**替代方案**: 引入 Redis session store —— 过度工程化，当前规模不需要。

### D2: 高德路网时间接入点

**决策**: 在 `optimizer.py` 的 `_score_route()` 方法中，对候选路线的相邻 stop 调用高德驾车/步行时间 API，替换当前直线距离估算。使用批量请求（一次调用获取多段路线时间）控制 API 调用量。

**理由**: optimizer 是评分的唯一入口，在此处注入路网时间改动最小、覆盖面最全。批量请求避免 N² API 调用。

**替代方案**: 在 `recovery_route_generator.py` 候选池构建阶段预取路网时间 —— 候选池可能有 30+ POI，预取所有两两组合代价过高。

### D3: 偏好权重融合策略

**决策**: cold-start 使用全局均值权重（已有实现），有历史数据时使用 `w = α·cold_start + (1-α)·user_history`，α 随历史事件数衰减（α = max(0.3, 1 - n/50)）。路线完成事件更新用户画像，ABANDONED 事件写入负反馈。

**理由**: 平滑过渡避免 cold-start 到历史模式的突变。α 下限 0.3 保留一定探索性。

**替代方案**: 纯贝叶斯更新 —— 实现复杂度高，当前数据量不足以支撑。

### D4: UGC poi_id 映射修复

**决策**: `batch_processor.py` 中 `poi_name → poi_id` 的映射改为通过高德 POI 搜索 API 的 `id` 字段直接获取，建立 `amap_poi_id → internal_poi_id` 的映射表。

**理由**: 高德 POI id 是稳定标识，比名称匹配可靠。映射表支持增量更新。

### D5: Tradeoff 可视化策略

**决策**: 后端 `TradeoffEngine` 的 `gains/sacrifices` 标签直接传递到前端 `RouteCard`，前端使用颜色编码的 tag 组件展示（绿色=gain，橙色=sacrifice）。

**理由**: 已有 TradeoffResult 数据结构，前端仅需渲染，无需新增后端接口。

## Risks / Trade-offs

- **[高德 API 配额]** → 监控单次路线规划的 API 调用量，超出配额时回退到直线距离估算
- **[偏好冷启动质量]** → 新用户前 5 次使用全局均值权重，可能推荐不够个性化。可接受，因为冷启动期短
- **[UGC 覆盖率不完整]** → 部分 POI 可能无 UGC 数据，此时 ugc_fit 维度使用中性值 0.5，不惩罚也不奖励
- **[测试修复范围]** → 75 条测试可能涉及多种失败原因，需逐类分析修复

## Migration Plan

1. 修复 session header + constraints bug（无数据迁移，纯代码修改）
2. 接入高德路网时间（需确认 API 配额，有回退路径）
3. 接入偏好闭环（需验证 route_events 表结构）
4. 修复 UGC 映射（需重建部分 poi_id 映射数据）
5. 修复测试 + 前端联调（最后执行，验证全链路）

## Open Questions

- 高德驾行时间 API 的批量请求限制（每次最多几个途经点）？
- route_events 表是否已存在并有正确的 schema？
- 当前 75 条测试的主要失败模式是什么（import 错误 vs 逻辑错误）？
