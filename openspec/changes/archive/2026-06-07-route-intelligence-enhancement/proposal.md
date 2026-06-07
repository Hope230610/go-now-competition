## Why

Go Now 当前的路线规划系统在 Route Agent V1 之后，架构上已经具备了"情绪→意图→候选→路线→评分"的完整 pipeline。但距离赛题要求的"本地智能路线规划系统"还有 3 个结构性缺口：

1. **POI 数据薄**：Amap API 用 `extensions=base`，评分、人均消费、标签数据全部未获取。Place 模型没有 `rating`、`price_level` 字段。路线评分无法考虑价格匹配。
2. **时空约束缺失**：`Place.open_hours` 和 `Scene.weather_suitability` 字段存在但从未被路线规划使用。没有 Timeline Generator——路线输出的是分钟偏移而非真实时间（如"17:30 到达咖啡馆"）。
3. **动态调整闭环未打通**：后端 5 个 AdjustmentType preset 完整，前端 `apiService.ts` 有 `adjustRoute()` 函数，但 RouteCard 没有任何调整按钮。

此外，POI 情绪标签完全依赖手工 YAML 规则（~20 条），覆盖有限且不可扩展。

本次变更在不重构 Route Pipeline 的前提下，补齐上述 3 个缺口，将系统从"推荐路线"升级为"可直接执行的个性化路线方案"。

## What Changes

### Phase 1: POI Data Enrichment

- **Amap Client**：`extensions=base` → `extensions=all`，解锁评分、人均、标签、照片
- **Place Model**：新增 `rating`、`price_level`、`popularity_score` 字段 + Alembic migration
- **Price Normalizer**：将高德返回的 `cost`（人均消费元数）映射为 `$`/`$$`/`$$$`
- **CandidateRetriever**：新增价格过滤逻辑，根据用户预算等级排除不匹配 POI

### Phase 2: Constraint Solving + Timeline

- **RoutePlanRequest**：新增 `departure_time: datetime | None` 字段
- **CandidateRetriever**：新增营业时间过滤（已关门/即将关门 POI 不进入候选池）、天气适配过滤
- **RouteTimelineGenerator**：新增服务，将 RouteStop 的 `estimated_arrival_minutes` 转换为真实时间线（arrival_time、leave_time、travel_time）
- **Route Response Schema**：新增 `timeline` 字段，支持前端直接渲染可执行时间线

### Phase 3: Dynamic Adjustment

- **RouteCard 组件**：新增 4 个调整按钮（少走路/少排队/美食优先/放松优先），调用 `POST /routes/adjust`
- **Loading State**：调整按钮触发后显示加载状态

### Phase 4: Emotion-aware POI Tagging

- **POIEmotionTagger**：LLM 从 POI 类别+标签+评分+价格+氛围描述生成 8 维情绪标签
- **批量生成工具**：`generate_poi_emotion_tags.py` 扫描所有 Place，自动回写 `need_scores`
- **CandidateRetriever**：优先使用 `need_scores` 参与排序，替代部分 YAML 规则

## Capabilities

### New Capabilities

- `poi-data-enrichment`: POI 数据增肥——从高德 API 获取评分/人均/标签，扩展 Place 模型，价格过滤
- `constraint-solving`: 时空约束求解——营业时间过滤、天气适配过滤、价格预算匹配
- `timeline-generator`: 可执行时间线生成——从分钟偏移转换为真实到达/离开时间
- `poi-emotion-tagger`: LLM 驱动的 POI 情绪标签自动生成——替代手工 YAML 规则

### Modified Capabilities

- `dynamic-adjustment`: 前端接入已有后端调整 API，RouteCard 新增交互按钮

## Impact

- **后端修改**：`poi_client.py`、`place.py`（model + migration）、`candidate_retriever.py`、`route.py`（schema）、`recovery_route_generator.py`
- **后端新增**：`route_timeline_generator.py`、`poi_emotion_tagger.py`、`generate_poi_emotion_tags.py`
- **前端修改**：`RouteCard.tsx`（调整按钮 + loading state）、`RouteTimeline.tsx`（真实时间渲染）、`apiService.ts`（timeline 类型）
- **API 变更**：RoutePlanRequest 新增 `departure_time`，RoutePlanResponse 新增 `timeline`
- **Migration**：1 个 Alembic migration（places 表新增 3 列）
- **依赖**：无新增外部依赖
