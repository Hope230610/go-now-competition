## Context

Go Now 路线规划系统已有完整 spec 设计和 Demo 实现：
- 管线：`EmotionRouteGraph → POIUniverse → ConstraintSolver → RouteOptimizer → Timeline`
- API：`POST /api/v1/routes/plan`、`/adjust`、`/replan`
- 数据：Seed POI + 高德 POI + UGC 抽取器初步完成
- 测试：75/76 路线相关测试通过

当前瓶颈：路线时间基于估算（非真实路网），无可解释性（用户不知道为什么推荐），route plan 仅存内存。

## Goals / Non-Goals

**Goals:**
- 路线时间使用高德真实路网数据（步行/驾车/公交）
- 每条路线附带 Gain/Sacrifice 标签和自然语言解释
- Route Plan 持久化到 PostgreSQL，支持跨请求访问
- UGC 特征向量正式参与路线评分
- 前端展示三条差异化路线 + Tradeoff 标签
- 端到端验收：输入约束 → 三条可执行路线

**Non-Goals:**
- 城市情绪地图、长期记忆、复杂 Agent/RAG
- 实时交通拥堵数据（仅用静态路网时间）
- 多城市支持
- 用户账户系统

## Decisions

### D1: TradeoffEngine 作为独立 Service 层

**决策**：新增 `app/services/tradeoff_engine.py`，在 RouteOptimizer 之后执行，对 top-K 路线做多目标权衡分析。

**理由**：
- 分离关注点：RouteOptimizer 负责"生成最优路线"，TradeoffEngine 负责"解释为什么选这条"
- 可独立测试、独立迭代
- 输出结构化标签 + 自然语言解释，直接供前端渲染

**替代方案**：在 RouteOptimizer 内嵌入权衡逻辑 → 拒绝，因为 RouteOptimizer 已经复杂度足够

### D2: 高德路径规划 API 接入方式

**决策**：新增 `app/services/amap_route_client.py`，封装高德 V5 路径规划 API（步行/驾车/公交三种模式）。在 RouteOptimizer 计算 leg 时间时调用，替换当前估算公式。

**理由**：
- 项目已有 `AMAP_API_KEY`，高德 POI 搜索已在用
- V5 API 支持步行/驾车/公交，覆盖用户主要出行方式
- 结果可缓存（相同起终点 + 交通方式 = 相同结果），减少 API 调用

**替代方案**：前端直连高德 → 拒绝，因为后端需要真实时间做约束校验

### D3: Route Plan 持久化数据模型

**决策**：新增 `route_plans` 和 `route_stops` 两张表，通过 Alembic migration 创建。

```
route_plans:
  id, user_session_id, emotion_state, constraint_json,
  tradeoff_labels_json, created_at, updated_at, status

route_stops:
  id, route_plan_id, poi_id, stop_order, arrival_time,
  dwell_minutes, transport_mode, leg_duration_seconds,
  is_completed, skipped_reason
```

**理由**：
- 路线和站点 1:N 关系，独立表便于站点级更新（adjust/replan）
- constraint_json 和 tradeoff_labels_json 用 JSONB，灵活存储结构化数据
- user_session_id 而非 user_id（当前无账户系统）

**替代方案**：Redis 缓存 → 拒绝，因为需要跨进程持久化

### D4: UGC 特征接入评分的时机

**决策**：在 CandidateRetriever 阶段预取 UGC FeatureVector，RouteScorer 评分时直接读取。

**理由**：
- UGC 特征已缓存在数据库（7 天 TTL），读取成本低
- 避免在评分阶段异步调用 LLM
- 缺失数据使用 0.5 中性默认值，不阻塞流程

### D5: Tradeoff 解释生成策略

**决策**：基于规则模板生成解释，不调用 LLM。

**理由**：
- 48 小时交付约束，LLM 调用增加延迟和不确定性
- Tradeoff 维度有限（6 维），规则模板可覆盖所有组合
- 后续可升级为 LLM 生成更自然的解释

**模板示例**：
```
"这条路线美食评分最高(+20%)，但需要多等 15 分钟排队"
"这条路线几乎不用排队，但探索新鲜度略低(-10%)"
```

### D6: 路线差异化生成策略

**决策**：RouteOptimizer 生成 3 条路线时，使用 3 种不同权重 preset：
1. **恢复优先**：emotion_fit 0.40, ugc_fit 0.25, preference_fit 0.15, distance_cost 0.10, time_cost 0.05, novelty 0.05
2. **探索优先**：novelty 0.30, emotion_fit 0.20, preference_fit 0.20, distance_cost 0.10, time_cost 0.10, ugc_fit 0.10
3. **效率优先**：time_cost 0.30, distance_cost 0.25, ugc_fit 0.20, emotion_fit 0.10, preference_fit 0.10, novelty 0.05

**理由**：
- 保证三条路线有明显差异，用户有选择感
- TradeoffEngine 基于三条路线的维度对比生成标签

## Risks / Trade-offs

**[高德 API 限流]** → 缓存路径规划结果（相同起终点+模式，TTL 1 小时），候选 POI 组合有限（≤10），API 调用可控

**[UGC 数据缺失]** → 新 POI 无 UGC 数据时使用 0.5 中性默认值，不影响流程，标记 confidence="low"

**[规则模板解释生硬]** → 初期接受，后续迭代升级为 LLM 生成。当前优先保证可交付

**[营业时间数据不全]** → Seed POI 已有营业时间，高德 POI 通过 API 获取。缺失时标记为"营业时间未知"，不阻塞

## Migration Plan

1. Alembic migration 创建 `route_plans`、`route_stops` 表
2. 后端新增 TradeoffEngine、AmapRouteClient
3. 修改 RouteOptimizer 接入真实时间 + UGC 评分
4. 修改 routes.py 接入持久化
5. 前端 RouteResult.tsx 展示差异化路线 + Tradeoff 标签
6. 修复现有测试 + 新增端到端验收

**回滚策略**：各模块独立，可逐个回退。TradeoffEngine 和 AmapRouteClient 有 fallback 路径（估算时间 + 无标签）。

## Open Questions

- 高德公交路径规划 API 是否需要额外权限？（当前 key 已用于 POI 搜索）
- 用户 session ID 如何生成？（建议 UUID v4，存 localStorage）
