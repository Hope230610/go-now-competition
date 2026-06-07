## 1. 数据库迁移与模型

- [x] 1.1 创建 route_events 表迁移（Alembic）— 字段：id/user_id/route_id/event_type/poi_id/metadata/created_at，event_type 为枚举（route_view/route_select/route_start/poi_arrive/route_complete/route_abort）。治理影响：新增表，不影响现有表。
- [x] 1.2 创建 ugc_features 表迁移 — 字段：poi_id/quiet_score/crowd_score/wait_risk/solo_friendly/date_friendly/recovery_value/source/created_at/updated_at。治理影响：新增表。
- [x] 1.3 创建 user_preference_profiles 表迁移 — 字段：user_id/scene_preferences(JSONB)/tag_preferences(JSONB)/constraint_tendencies(JSONB)/updated_at。治理影响：新增表。
- [x] 1.4 定义 SQLAlchemy ORM 模型：RouteEvent、UGCFeature、UserPreferenceProfile。治理影响：新增模型文件，不修改现有模型。

## 2. Emotion Route Graph

- [x] 2.1 创建 backend/app/domain/emotion_graph/ 模块，定义 GraphQueryResult 数据结构（primary_goal/secondary_goals/scene_types/poi_tags/confidence_score）。治理影响：新增领域模块，复用现有 RecoveryGoal 枚举。
- [x] 2.2 实现 EmotionRouteGraph 内存数据结构，建立 emotion → RecoveryGoal → scene_types → poi_tags 四层映射。从现有 recovery_goal.py 的 emotion_to_goal_mapping 和 scene_profile.py 的 SCENE_REGISTRY 导入数据。治理影响：新增模块，不修改现有 recovery_goal.py。
- [x] 2.3 实现 query_graph(emotion) 方法，包含 fallback 映射和 confidence 计算逻辑。
- [x] 2.4 编写单元测试：stress/fatigue/boredom 正常查询、未知情绪回退、多目标映射排序。

## 3. UGC Intelligence Layer

- [x] 3.1 创建 backend/app/services/ugc/ 模块，定义 UGCFeatureVector Pydantic 模型（6 维：quiet_score/crowd_score/wait_risk/solo_friendly/date_friendly/recovery_value）。治理影响：新增服务模块。
- [x] 3.2 编写 UGC 抽取 prompt（backend/app/prompts/ugc_extraction.txt），从评论文本抽取特征向量。治理影响：新增 prompt 文件。
- [x] 3.3 实现 LLM 评论抽取服务（UGCExtractor），调用 Gemini API，输出 UGCFeatureVector。包含失败回退（基于 POI 类型的默认向量）。
- [x] 3.4 实现 UGC 缓存层（UGCCacheService），查询 ugc_features 表，支持 stale-while-revalidate（7 天 TTL）。
- [x] 3.5 编写单元测试：正常抽取、LLM 失败回退、缓存命中/过期。

## 4. Real-Time POI Universe

- [x] 4.1 创建 backend/app/services/poi_universe/ 模块，定义 UnifiedPOI 数据结构（id/name/lat/lng/source/tags/ugc_features/emotion_features/price_level/rating/address）。治理影响：新增服务模块。
- [x] 4.2 实现双层检索服务（POIUniverse），Layer 1 查询 place_scenes 表，Layer 2 调用 AmapClient.search_poi（当 Layer 1 < 10 候选时触发）。复用现有 poi_client.py 的速率限制和缓存。
- [x] 4.3 实现去重逻辑：基于 name + lat/lng 相似度（<50m）合并，优先保留 seed 来源。
- [x] 4.4 实现 UGC 富化：为每个 UnifiedPOI 查询 UGCFeatureVector（从 UGCCacheService）。
- [x] 4.5 实现 search_unified(scene_ids, lat, lng, radius_m, limit) 查询接口。
- [x] 4.6 编写单元测试：Layer 1 充足时不调 API、Layer 1 不足时触发 Layer 2、去重逻辑。

## 5. Constraint Solver

- [x] 5.1 创建 backend/app/services/route_solver/ 模块，定义 ConstraintResult 数据结构（is_valid/total_score/dimension_scores/violations）。治理影响：新增服务模块。
- [x] 5.2 实现多维度成本计算：time_cost（步行+停留）、walk_cost（总步行距离）、budget_cost（消费估算）、queue_cost（基于 UGC wait_risk）。
- [x] 5.3 实现 evaluate(route_stops, constraints) 接口，返回 ConstraintResult。
- [x] 5.4 实现约束松弛策略：按优先级（budget → queue → walk → time）逐项放宽 20%，直到可行路线 >= 3 条。
- [x] 5.5 编写单元测试：完全满足/超出约束/边界情况/自动松弛。

## 6. Route Optimizer

- [x] 6.1 创建 backend/app/services/route_optimizer/ 模块。治理影响：新增服务模块，不修改现有 route_builder.py。
- [x] 6.2 实现候选路线生成：从 CandidatePool 按 stop_type 分组，笛卡尔积截断到 100 条，每条 3-5 个 stop。
- [x] 6.3 实现新六维评分公式：emotion_fit×0.30 + preference_fit×0.20 + ugc_fit×0.15 + distance_cost×0.15 + time_cost×0.10 + novelty×0.10。emotion_fit 包含 RecoveryGoal 亲和度（60:40 加权）。
- [x] 6.4 实现 Top 10 筛选 + LLM 叙事生成 + Top 3 最终输出。LLM 失败时回退到 recovery_narratives.py 模板。
- [x] 6.5 实现多样性保证：Top 3 中至少 2 条路线的首个 stop_type 不同。同质化时标记 diversity_warning。
- [x] 6.6 更新 route_scoring/spec.md 对应的 RouteScorer 实现，支持 legacy 路径兼容。
- [x] 6.7 编写单元测试：候选生成数量/评分排序正确性/多样性保证/LLM 失败回退。

## 7. Route Feedback Engine

- [x] 7.1 创建 backend/app/services/feedback/ 模块。治理影响：新增服务模块。
- [x] 7.2 实现事件记录服务（FeedbackService），写入 route_events 表。支持幂等性（相同 route_id + event_type + 1秒窗口不重复写入）。
- [x] 7.3 升级 POST /routes/feedback 端点：从当前的日志+返回成功，改为调用 FeedbackService 持久化。治理影响：修改现有端点实现，不改变请求/响应格式。
- [x] 7.4 实现 GET /routes/history 端点：返回用户最近 20 条路线的事件摘要（route_id/event_types/first_event_at/last_event_at）。
- [x] 7.5 实现路线完成度计算（已到达 POI 数 / 路线总 POI 数）。
- [x] 7.6 编写单元测试：事件写入/幂等性/历史查询/完成度计算。

## 8. Preference Learning

- [x] 8.1 创建 backend/app/services/preference_learning/ 模块。治理影响：新增服务模块。
- [x] 8.2 实现 EMA 偏好更新：α=0.85，reward 由事件类型决定（poi_arrive→1.0, route_complete→1.2, route_abort→-0.3）。
- [x] 8.3 实现声明偏好初始化：从 intent_parser 的 ParsedIntent 中提取 food_preference/queue_tolerance 初始化画像。
- [x] 8.4 实现 get_profile(user_id) 查询接口，无画像时返回空 UserPreferenceProfile。
- [x] 8.5 将 UserPreferenceProfile 集成到 RouteOptimizer 的 preference_fit 评分中。
- [x] 8.6 实现 GET /routes/profile 端点，返回用户偏好画像。
- [x] 8.7 编写单元测试：EMA 更新数学正确性/5 次使用后偏好变化/声明偏好初始化/空画像回退。

## 9. Pipeline 集成

- [x] 9.1 升级 RecoveryRouteGenerator 管线：集成 EmotionRouteGraph → UnifiedPOI → ConstraintSolver → RouteOptimizer。保留现有 8 步管线为回退路径。治理影响：修改 recovery_route_generator.py，新增新管线路径，旧路径保留。
- [x] 9.2 实现新管线失败自动回退：任何新模块异常时 catch 并降级到现有管线。
- [x] 9.3 更新 POST /routes/plan 端点：调用新管线，生成成功后写入 route_view 事件。治理影响：修改现有端点实现。
- [x] 9.4 升级 POST /routes/adjust 端点：从硬编码上下文改为缓存原始请求（Redis 预留接口，当前用内存 dict）。治理影响：修改现有端点实现。
- [x] 9.5 集成测试：完整管线 end-to-end（情绪输入 → 路线输出 → 反馈记录 → 偏好更新）。

## 10. 前端升级

- [x] 10.1 修复 RouteResult.tsx 硬编码：接入真实 GPS 定位（navigator.geolocation），用户文本从 Result 页传递。治理影响：修改现有页面。
- [x] 10.2 修复 RouteTimeline.tsx 硬编码：使用 API 返回的 departure_time 替代 14:00 基准。治理影响：修改现有组件。
- [x] 10.3 路线卡片增加策略标签（恢复优先/探索优先/效率优先）和 UGC 特征摘要标签。治理影响：修改现有组件。
- [x] 10.4 实现路线对比视图：六维评分对比表格或雷达图。治理影响：新增组件。
- [x] 10.5 实现路线地图展示：在展开视图中用高德 JS API 显示 POI 标注和步行路径。治理影响：新增组件。
- [x] 10.6 在 Result 页添加"生成恢复路线"CTA 按钮。治理影响：修改现有页面。
- [x] 10.7 路线卡片展开视图增加 UGC 维度评分条。治理影响：修改现有组件。
