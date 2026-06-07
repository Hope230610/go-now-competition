## MODIFIED Requirements

### Requirement: Emotion-to-recovery-sequence mapping
系统 SHALL 通过 EmotionRouteGraph 查询情绪到恢复序列的映射，替代当前直接硬编码的 recovery_sequences.py 映射。查询流程：emotion → EmotionRouteGraph.query_graph() → RecoveryGoal + scene_types + poi_tags → CandidatePool 构建。映射 MUST 覆盖至少：fatigue, stress, boredom, low_mood, anxiety。系统 MUST 同时保留现有 RecoveryGoal 枚举和 recovery_sequence.py 作为回退。

#### Scenario: Fatigue recovery sequence via Graph
- **WHEN** 用户主情绪为 "fatigue"
- **THEN** 系统 MUST 通过 EmotionRouteGraph 查询得到 RecoveryGoal=RESTORE_ENERGY，scene_types 包含 "quiet_recovery"、"solo_rest"，poi_tags 包含 "quiet"、"low_energy"

#### Scenario: Stress recovery sequence via Graph
- **WHEN** 用户主情绪为 "stress"
- **THEN** 系统 MUST 通过 EmotionRouteGraph 查询得到 RecoveryGoal=RELEASE_PRESSURE，scene_types 包含 "park_relax"、"riverside_walk"，poi_tags 包含 "nature"、"open_space"

#### Scenario: Unknown emotion fallback
- **WHEN** 用户情绪不在已知映射中
- **THEN** EmotionRouteGraph MUST 使用 fallback 映射返回 RESTORE_ENERGY 及默认 scene_types

### Requirement: POI candidate retrieval for route stops
系统 SHALL 通过 UnifiedPOI 池（real-time-poi-universe）检索候选 POI，替代当前仅查询 place_scenes 表的 CandidateRetriever。检索策略：Layer 1 预置种子 + Layer 2 高德实时搜索（当候选不足时触发）。每个 stop_type MUST 查询 >= 5 个候选。

#### Scenario: 双层检索
- **WHEN** stop_type 为 "rest"，place_scenes 表返回 3 个候选
- **THEN** 系统 MUST 触发 Layer 2 高德搜索补充至 >= 5 个候选

#### Scenario: UGC 富化
- **WHEN** 检索到候选 POI
- **THEN** 系统 MUST 为每个候选查询 UGC Feature Vector（如已缓存则直接读取，否则标记为待抽取）

#### Scenario: 候选不足回退
- **WHEN** 双层检索后某 stop_type 仍不足 2 个候选
- **THEN** 系统 MUST 使用现有 stop_scene_mapping 的 fallback scene_ids 重试

### Requirement: Route planning pipeline upgrade
RecoveryRouteGenerator MUST 升级为新的 7 步管线：(1) Intent 解析 → (2) EmotionRouteGraph 查询 → (3) UnifiedPOI 候选检索 → (4) ConstraintSolver 约束评估 → (5) RouteOptimizer 优化生成 → (6) 偏好画像加载 → (7) 反馈事件写入。现有 8 步管线 MUST 保留为回退路径。

#### Scenario: 新管线完整执行
- **WHEN** 输入 emotion="stress"、user_text="想散散心，预算100，不想排队"
- **THEN** 系统 MUST 依次执行 Graph 查询、POI 检索、约束求解、优化生成，返回 >= 3 条评分路线

#### Scenario: 新管线失败回退
- **WHEN** EmotionRouteGraph 或 UnifiedPOI 查询失败
- **THEN** 系统 MUST 回退到现有 RecoveryRouteGenerator 管线

#### Scenario: 反馈事件写入
- **WHEN** 路线生成成功并返回给用户
- **THEN** 系统 MUST 写入 route_view 事件到 route_events 表

## ADDED Requirements

### Requirement: Recovery route generator entry point
The system SHALL provide a `RecoveryRouteGenerator` that wraps the existing `RouteBuilder` and `RouteScorer` with recovery-first logic. The generator SHALL accept a RecoveryGoal and produce routes with recovery narrative, recovery goal context, and recovery-first scoring weights.

#### Scenario: Generator produces recovery-framed routes
- **WHEN** RecoveryRouteGenerator is called with emotion="fatigue", user location, and constraints
- **THEN** it SHALL return routes with: recovery_goal="RESTORE_ENERGY", recovery_narrative (per-step descriptions), and scoring using recovery-first weights

#### Scenario: Generator preserves existing route quality
- **WHEN** RecoveryRouteGenerator produces routes
- **THEN** each route SHALL contain the same RoutePlan structure as the existing planner (stops, legs, scores, risk_notes)

### Requirement: Recovery narrative generation
The system SHALL generate a per-step recovery narrative for each route. Each step description SHALL explain WHY this step contributes to emotional recovery, using warm and supportive language. The narrative SHALL be template-based (no LLM calls)。

#### Scenario: Fatigue route narrative
- **WHEN** a RESTORE_ENERGY route has steps: quiet_cafe (30min) → park_bench (40min) → river_walk (25min)
- **THEN** the narrative SHALL contain step descriptions like "先找一个安静的空间，让身心慢下来" / "在自然环境中坐一会儿，感受周围的宁静" / "沿着水边走一走，让身体慢慢恢复活力"

#### Scenario: Empty narrative fallback
- **WHEN** a route has fewer than 2 stops
- **THEN** the narrative SHALL contain a single general recovery description for the RecoveryGoal
