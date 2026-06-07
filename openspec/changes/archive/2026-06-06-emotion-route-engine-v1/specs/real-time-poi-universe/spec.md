## ADDED Requirements

### Requirement: UnifiedPOI 数据模型
系统 SHALL 定义 UnifiedPOI 作为统一的 POI 表示，包含：id、name、lat、lng、source（seed/amap/ugc）、tags（场景标签列表）、ugc_features（UGCFeatureVector，可选）、emotion_features（情绪亲和度字典）、price_level、rating、address。

#### Scenario: 来自预置种子的 UnifiedPOI
- **WHEN** 从 place_scenes 表加载 POI
- **THEN** source MUST 为 "seed"，tags 从 place_scenes 关系获取，ugc_features 从 ugc_features 表加载（如有）

#### Scenario: 来自高德实时搜索的 UnifiedPOI
- **WHEN** 从 AmapClient.search_poi 获取 POI
- **THEN** source MUST 为 "amap"，tags 由 category_affordance_mapping 推导，ugc_features 为 None（首次访问时异步触发抽取）

### Requirement: 双层 POI 检索
系统 SHALL 实现双层检索策略：Layer 1 从 place_scenes 表查询预置种子；当 Layer 1 返回候选数 < 10 时，自动触发 Layer 2 从高德实时搜索补充。

#### Scenario: Layer 1 候选充足
- **WHEN** place_scenes 表返回 >= 10 个匹配候选
- **THEN** 系统 MUST 不调用高德 API，仅使用预置数据

#### Scenario: Layer 1 候选不足触发 Layer 2
- **WHEN** place_scenes 表返回 < 10 个匹配候选
- **THEN** 系统 MUST 调用 AmapClient.search_poi 补充候选，搜索关键词由 scene_type 对应的 category_affordance_mapping 生成

#### Scenario: 双层结果合并去重
- **WHEN** Layer 1 和 Layer 2 返回同名或坐标相近（<50m）的 POI
- **THEN** 系统 MUST 保留 seed 来源的版本（优先保留有 UGC 数据的），丢弃重复项

### Requirement: POI 池查询接口
系统 SHALL 提供 `search_unified(scene_ids: list[str], lat: float, lng: float, radius_m: int, limit: int) -> list[UnifiedPOI]` 方法，作为路线规划的统一 POI 查询入口。

#### Scenario: 标准查询
- **WHEN** 调用 search_unified(scene_ids=["park_relax"], lat=39.9, lng=116.4, radius_m=3000, limit=20)
- **THEN** 返回最多 20 个 UnifiedPOI，按 match_score 降序排列，每个 POI 的 distance_m <= 3000

#### Scenario: 空结果
- **WHEN** 两层检索均无匹配
- **THEN** 返回空列表，不得抛出异常

### Requirement: 高德搜索速率控制
Layer 2 的高德 API 调用 MUST 遵守现有 AmapClient 的速率限制（50次/分钟，5000次/天），并复用其缓存机制。

#### Scenario: 速率限制触发
- **WHEN** 1 分钟内高德 API 调用已达 50 次
- **THEN** 后续 Layer 2 请求 MUST 返回 Layer 1 已有结果，不得触发 API 调用
