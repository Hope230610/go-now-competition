## 1. Database Migration (Alembic)

- [x] 1.1 创建 migration: `ugc_features` 表新增 `noise_level` 列 (Float, default=0.5)
- [x] 1.2 创建 migration: `place_emotion_profiles` 表 (place_id unique, emotion_scores JSONB, recovery_scores JSONB, scene_tags text[], source text, confidence float, timestamps)

## 2. UGC Feature Vector 扩展 (noise_level)

- [x] 2.1 在 `backend/app/services/ugc/models.py` 的 UGCFeatureVector 中新增 `noise_level: float = Field(0.5, ge=0.0, le=1.0)` 字段，更新 `to_dict()` 方法
- [x] 2.2 更新 `backend/app/prompts/ugc_extraction.txt` prompt，增加 noise_level 维度说明和抽取要求
- [x] 2.3 更新 `backend/app/services/ugc/extractor.py` 的 category fallback defaults，为每种 POI 类型添加 noise_level 默认值

## 3. Emotion Space Map Seed Script

- [x] 3.1 创建 `backend/scripts/seed_emotion_profiles.py` 脚本框架：CLI 参数解析 (--city, --dry-run, --batch-size, --concurrency)，进度条输出
- [x] 3.2 实现 seed POI 遍历逻辑：查询 place_scenes 表中 source=seed 的记录，关联 ugc_features
- [x] 3.3 创建 `backend/app/prompts/emotion_profile_generation.txt` prompt：输入 POI category + UGC 特征 + 名称，输出 8 维 emotion_scores + 5 维 recovery_scores + scene_tags
- [x] 3.4 实现 DB upsert 逻辑：ON CONFLICT place_id DO UPDATE，更新 emotion_scores/recovery_scores/confidence/updated_at
- [x] 3.5 实现增量处理：跳过 place_emotion_profiles 中已有的记录，支持 --force 参数覆盖
- [x] 3.6 实现 category fallback：LLM 调用失败时使用 POI 类型默认 emotion profile，标记 confidence=low

## 4. UGC Batch Processor

- [x] 4.1 创建 `backend/app/services/ugc/batch_processor.py`，定义 `UGCBatchProcessor` 类和 `BatchResult` 数据模型
- [x] 4.2 实现 JSON/CSV 文件解析：支持 poi_id/poi_name/poi_type/reviews 字段，格式验证和错误记录
- [x] 4.3 实现批量调用逻辑：每批 10 条，2 并发调用 UGCExtractor，批次间隔 5s，429 限流自动重试 (3 次 exponential backoff)
- [x] 4.4 实现增量处理：查询 ugc_features 表跳过未过期记录，支持 force_refresh=True
- [x] 4.5 实现进度追踪：每批次输出已处理数/总数/成功数/预估剩余时间
- [x] 4.6 实现 dry-run 模式：仅解析输入文件统计条数，不调用 LLM 不写 DB

## 5. CandidateRetriever 集成 Emotion Space Map

- [x] 5.1 修改 `backend/app/services/route_planner/candidate_retriever.py`，在 `_retrieve_candidates` 方法中查询 place_emotion_profiles 表
- [x] 5.2 将查询到的 emotion_scores 附加到 UnifiedPOI 的 emotion_features 字段
- [x] 5.3 为无 emotion profile 的 POI 实现 SceneProfile fallback 逻辑
- [x] 5.4 添加 feature flag `ENABLE_EMOTION_MAP_SCORING` 环境变量控制是否启用 emotion profile 查询

## 6. Route Optimizer 集成 Emotion Space Map

- [x] 6.1 修改 `backend/app/services/route_optimizer/optimizer.py` 的 `_score_emotion_fit` 方法，使用 UnifiedPOI.emotion_features 替代纯 scene_affinity
- [x] 6.2 更新 emotion_fit 评分公式：结合 POI emotion_scores 与 RecoveryGoal 的亲和度，权重 0.7 * emotion_scores_match + 0.3 * scene_affinity
- [x] 6.3 在 ScoredRoute 中记录 emotion_fit 的可解释性信息（哪些 POI 贡献了多少 emotion_fit 分数）

## 7. Route Replanning Engine

- [x] 7.1 创建 `backend/app/services/route_planner/replanner.py`，定义 `RouteReplanner` 类和 `ReplanContext` 数据模型
- [x] 7.2 实现上下文恢复：从 route_events 表查询原始路线的 POI 列表和时间线，处理 poi_arrive 缺失（跳过站点）场景
- [x] 7.3 实现核心 replan 逻辑：计算剩余时间/距离 → 从最后完成站点坐标出发 → 调用 RouteOptimizer 生成后续站点 → 拼接完整路线
- [x] 7.4 实现时间线重算：已完成站点时间锁定，新站点从最后完成站点 leave_time + 步行时间开始
- [x] 7.5 实现约束松弛：复用 ConstraintSolver.evaluate_batch_with_relaxation，标记松弛项
- [x] 7.6 在 `backend/app/api/v1/routes.py` 中新增 `POST /routes/replan` 端点
- [x] 7.7 在 `backend/app/schemas/route.py` 中新增 `RouteReplanRequest` 和 `RouteReplanResponse` schema

## 8. Preference Learning dwell-time 加权

- [x] 8.1 修改 `backend/app/services/preference_learning/service.py` 的 `_compute_reward` 方法，当 event_type=poi_arrive 且 metadata 含 dwell_minutes 时，根据 dwell_ratio 调整 reward (1.3 / 0.6)
- [x] 8.2 新增 `_get_expected_dwell` 辅助方法：从 stop_scene_mapping.DEFAULT_DWELL_MINUTES 查询该 scene_type 的预期停留时间
- [x] 8.3 保持无 dwell_minutes 时的原始 reward=1.0 行为不变

## 9. Schema 更新

- [x] 9.1 在 `backend/app/schemas/route.py` 中新增 `PlaceEmotionProfile` Pydantic 模型 (emotion_scores, recovery_scores, scene_tags, confidence)
- [x] 9.2 在 UnifiedPOI schema 或 POI Universe models 中新增 `emotion_features: PlaceEmotionProfile | None` 字段
- [x] 9.3 在 RoutePlanResponse 中新增 `emotion_map_confidence: float` 字段，反映整体 Emotion Space Map 数据密度

## 10. 端到端集成验证

- [x] 10.1 运行 Alembic migration 确认表结构创建成功
- [x] 10.2 运行 seed_emotion_profiles.py --dry-run 确认 seed POI 数量和脚本逻辑
- [x] 10.3 运行 seed_emotion_profiles.py 生成 Emotion Space Map 数据
- [x] 10.4 调用 POST /routes/plan 确认 V2 pipeline 正确使用 emotion profile 评分
- [x] 10.5 调用 POST /routes/replan 确认 replan 端点正常工作（模拟 2/4 站完成 + 时间压缩场景）
- [x] 10.6 确认 dwell-time 加权偏好更新正确写入 user_preference_profiles 表
