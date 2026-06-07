## Context

Go Now 的 Route Agent V1 已构建了完整的路线规划 pipeline：Intent Parser → Emotion Need Mapping → Recovery Curve → Candidate Retrieval → LLM Route Planner → 8D Route Scorer → Narrative Assembly。系统具备 LLM 驱动的意图理解和路线生成能力。

但 POI 数据层存在 3 个结构性问题：

1. **数据贫瘠**：`poi_client.py:127` 使用 `extensions=base`，评分和消费数据未获取。`Place` 模型没有 `rating`、`price_level` 字段。
2. **时空约束断裂**：`Place.open_hours` 字段存在但 `CandidateRetriever` 不过滤；`Scene.weather_suitability` 存在但路线规划不使用；没有 Timeline Generator。
3. **动态调整未闭环**：后端 `route_scorer.py` 有 5 个 `ADJUSTMENT_PRESETS`，前端 `apiService.ts` 有 `adjustRoute()` 函数，但 RouteCard 没有调整按钮。

本次变更在现有架构上补齐上述 3 个缺口，同时用 LLM 批量生成 POI 情绪标签替代手工 YAML 规则。

约束：
- 禁止重构 Route Engine、重写 Route Scorer
- 禁止引入新外部依赖（Redis、向量数据库、GIS 库）
- 优先复用现有字段和能力

## Goals / Non-Goals

**Goals:**

- POI 数据层获取评分、人均消费、标签，扩展 Place 模型
- 候选检索阶段接入营业时间过滤、天气适配过滤、价格预算过滤
- 生成可执行时间线（真实到达/离开时间 + 步行时长）
- 前端 RouteCard 接入动态调整按钮
- LLM 批量生成 POI 情绪标签，替代部分手工规则

**Non-Goals:**

- 重构 Route Pipeline 架构
- 重写 Route Scorer 维度
- 引入点评爬虫或 UGC 采集系统
- 引入复杂 GIS/导航系统
- 引入向量数据库或 RAG

## Decisions

### Decision 1: Amap `extensions=all` 替代 `extensions=base`

**选择**：将 `poi_client.py:127` 的 `extensions` 参数从 `"base"` 改为 `"all"`。

**理由**：
- 高德 `extensions=all` 返回 `biz_ext` 中的 `rating`（评分）、`cost`（人均消费）、`tag`（标签）
- 零额外 API 调用成本，仅改变返回字段深度
- 当前代码已有 `biz_ext.get("rating")` 提取逻辑（line 179），只是值始终为空

**替代方案**：
- 单独调用 POI 详情接口获取更多数据 → 每个 POI 一次额外请求，配额消耗大

### Decision 2: Price Normalizer 使用分段映射而非精确金额

**选择**：将高德返回的 `cost`（人均消费元数）映射为 `$`/`$$`/`$$$` 三档。

**理由**：
- 用户不关心精确金额，关心"便宜/中等/贵"的感知
- 与 `ParsedIntent.budget_level`（low/medium/high）直接对齐
- 避免在评分中引入精确价格计算的复杂度

**映射规则**：
- 0-50 元 → `$`（低消费）
- 50-150 元 → `$$`（中消费）
- 150+ 元 → `$$$`（高消费）

### Decision 3: Timeline Generator 作为后处理层

**选择**：在 `recovery_route_generator.py` Step 7（Narrative Assembly）之后新增 Step 8（Timeline Generation），将 `estimated_arrival_minutes` 转换为真实时间。

**理由**：
- 数据已存在（每个 RouteStop 有 `estimated_arrival_minutes` 和 `estimated_dwell_minutes`）
- 只需一个简单的分钟偏移→时间转换
- 不修改 Route Scorer 或 Route Builder 的逻辑

**时间基准**：使用 `RoutePlanRequest.departure_time`，若为空则使用 `datetime.now()`。

### Decision 4: 天气适配作为软过滤而非硬过滤

**选择**：天气不适配的 POI 不直接排除，而是降低其 match_score（乘以 0.3 系数）。

**理由**：
- 硬过滤可能在恶劣天气下导致候选池为空
- 用户可能在雨天仍然愿意去室内场所
- 软过滤保证系统始终有推荐

### Decision 5: POI Emotion Tagger 使用 LLM 批量生成 + 缓存

**选择**：用 LLM 从 POI 元数据（类别、标签、评分、价格、氛围描述）生成 8 维情绪标签，结果写入 `Place.need_scores`。

**理由**：
- `need_scores` JSONB 字段已存在，无需新增字段
- 只需运行一次（批量），后续新 POI 入库时自动触发
- LLM 内化了大量人类对场所的情感共识，等效于"虚拟 UGC"

**替代方案**：
- 扩展 YAML 规则 → 仍需人工维护，不可扩展
- 从点评网站爬取 → 工程量大、法律风险

### Decision 6: Dynamic Adjustment 复用现有后端，仅补前端

**选择**：不修改后端 adjust 逻辑，只在 RouteCard 新增按钮调用已有 API。

**理由**：
- 后端 `ADJUSTMENT_PRESETS` 已有 5 个 preset
- `apiService.ts` 已有 `adjustRoute(routeId, adjustmentType)` 函数
- 只差前端 UI 接入
