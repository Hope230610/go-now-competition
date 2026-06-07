## Requirements

### Requirement: Emotion Space Map graph schema
系统 SHALL 维护一个有向图，连接五类实体：Place、Atmosphere、Emotion、Need、Scene。图以 PostgreSQL 关系表表示，边带有权重和可解释性元数据。系统 SHALL 新增 `place_emotion_profiles` 表作为 Emotion → Place 的核心数据层，字段包含：place_id（关联 place_scenes.public_id）、emotion_scores（JSONB，8 维：quiet/social/recovery/novelty/energy/nature/foodie/creative，各 0-1）、recovery_scores（JSONB，5 维对应 RecoveryGoal 枚举的亲和度）、scene_tags（text[]，所属场景标签列表）、source（枚举：llm_generated/rule_based/manual）、confidence（float，0-1）、created_at、updated_at。唯一约束 on place_id。

#### Scenario: Full graph path exists
- **WHEN** 一个 Place 在 place_emotion_profiles 中有记录，且 emotion_scores.confidence >= 0.6
- **THEN** graph 查询可通过 Place → EmotionProfile → Scene 路径返回完整的 emotion-to-scene 映射

#### Scenario: Partial graph path
- **WHEN** 一个新导入的 POI 仅有 category-based emotion labels，无 place_emotion_profiles 记录
- **THEN** graph 查询 SHALL 返回基于 SceneProfile 默认维度的近似路径，confidence 标记为 0.4

#### Scenario: Emotion profile 数据密度
- **WHEN** 某 scene_type 在 place_emotion_profiles 中有 >= 20 条记录
- **THEN** 该 scene_type 的 graph 查询 confidence MUST >= 0.7

### Requirement: Scene-archetype bridge table
The system SHALL maintain a `scene_archetype_bridge` table mapping scene_ids (from scenes table) to archetype_ids (from space_archetypes.yaml) with fields: `scene_id` (string), `archetype_id` (string), `coverage` (float, 0.0-1.0, conceptual overlap), `mapping_type` (enum: direct/partial/inferred), `created_at`. The table SHALL have a unique constraint on (scene_id, archetype_id).

#### Scenario: Direct mapping between scene and archetype
- **WHEN** scene "quiet_recovery" is mapped to archetype "quiet_cafe" with coverage 0.9 and mapping_type "direct"
- **THEN** queries for either ID can find the other with high confidence

#### Scenario: Partial mapping
- **WHEN** scene "gentle_walk" maps to both archetype "slow_walk" (coverage 0.85) and archetype "cultural_exploration" (coverage 0.4)
- **THEN** both mappings are persisted and the higher-coverage mapping is preferred in scoring

#### Scenario: No bridge mapping exists
- **WHEN** a scene_id has no entries in the bridge table
- **THEN** the scene operates independently via SceneResolutionService only, with no archetype-based scoring contribution

### Requirement: Graph edge definitions
The system SHALL define the following edge types with weight and explainability metadata:

1. `place_atmosphere_edges`: place_id → atmosphere_id, weight (0.0-1.0), source (seed/inferred/feedback), explainability_template (Chinese string)
2. `atmosphere_emotion_edges`: atmosphere_id → emotion_tag, weight (0.0-1.0), direction (soothes/amplifies/neutral)
3. `emotion_need_edges`: emotion_tag → need_type (recovery/exploration/connection/release), weight (0.0-1.0)
4. `need_scene_edges`: need_type → scene_id, weight (0.0-1.0)

#### Scenario: Place-atmosphere edge with explanation
- **WHEN** a quiet cafe is linked to atmosphere "safety" with weight 0.9
- **THEN** the edge contains explainability_template "这里很安静，适合{emotion_context}" with the variable to be filled at query time

#### Scenario: Atmosphere-emotion edge direction
- **WHEN** atmosphere "release" is linked to emotion "焦虑" with direction "soothes" and weight 0.8
- **THEN** this edge indicates that the "release" atmosphere helps soothe anxiety

#### Scenario: Emotion-need edge
- **WHEN** emotion "疲劳" maps to need "recovery" with weight 0.9 and need "exploration" with weight 0.3
- **THEN** fatigue primarily drives recovery need but has minor exploration component

### Requirement: Graph weight strategy
Edge weights SHALL be initialized from seed data and updated through three mechanisms: (1) explicit feedback (place confirmed/visited → weight increase, dismissed → weight decrease), (2) implicit signals (dwell time, navigation completion), (3) periodic calibration from aggregate behavior data. Weight changes SHALL be bounded: per-update delta ≤ 0.1, absolute range [0.0, 1.0].

#### Scenario: Feedback-driven weight update
- **WHEN** a user confirms a recommended place with atmosphere "safety"
- **THEN** the place_atmosphere edge weight increases by min(0.05, delta) and the atmosphere_emotion edge weight is recalibrated from aggregate data

#### Scenario: Weight bounds enforced
- **WHEN** a weight update would push a value above 1.0 or below 0.0
- **THEN** the weight is clamped to [0.0, 1.0] and the clamping is logged

### Requirement: Graph traversal for recommendation scoring
The system SHALL support graph traversal from a user's current EmotionAnalysis through the graph to candidate Places. Traversal SHALL follow the highest-weight path: Emotion→Need (top 2 needs) → Need→Scene (top 3 scenes per need) → Scene→Place (via place_scenes). Each traversal step SHALL record the edge weight and explainability template for downstream explainability assembly.

#### Scenario: Traversal from fatigue emotion
- **WHEN** EmotionAnalysis has primary_emotion "疲劳" with intensity 0.8
- **THEN** traversal selects need "recovery" (weight 0.9) → scenes ["quiet_recovery", "comfort_food"] → top places with place_scenes affinity ≥ 0.3

#### Scenario: Traversal with multiple needs
- **WHEN** EmotionAnalysis has primary_emotion "无聊" with intensity 0.6
- **THEN** traversal selects needs "exploration" (0.7) and "connection" (0.4) → scenes from both needs are merged and deduplicated before place matching

### Requirement: Graph extensibility
The graph SHALL support adding new atmosphere types, emotion tags, need types, and scenes without code changes. New entities SHALL be added via seed data or admin API and take effect after registry refresh.

#### Scenario: New need type added
- **WHEN** a new need type "creativity" is added to the need_type enum and corresponding emotion_need edges are created
- **THEN** the graph traversal includes "creativity" in need resolution without code changes

### Requirement: place_emotion_profiles 数据模型
place_emotion_profiles 表 SHALL 包含以下字段和约束：
- `id`: BigInteger, primary key
- `public_id`: UUID, gen_random_uuid(), unique
- `place_id`: text, unique, 关联 place_scenes.public_id
- `emotion_scores`: JSONB, 包含 8 个 0-1 浮点维度
- `recovery_scores`: JSONB, 包含 5 个 RecoveryGoal 对应的 0-1 浮点亲和度
- `scene_tags`: text[], 场景标签列表
- `source`: text, 枚举值 "llm_generated" / "rule_based" / "manual"
- `confidence`: float, 0-1
- `created_at`: timestamp with time zone
- `updated_at`: timestamp with time zone

#### Scenario: 新建 emotion profile
- **WHEN** seed 脚本为某 POI 生成 emotion profile
- **THEN** 系统 MUST 写入包含所有字段的完整记录，place_id 有唯一约束

#### Scenario: 更新已有 profile
- **WHEN** 对已有 place_id 重新生成 emotion profile（如 UGC 数据更新后）
- **THEN** 系统 MUST 使用 UPSERT（ON CONFLICT place_id DO UPDATE），更新 emotion_scores、recovery_scores、confidence、updated_at

### Requirement: Seed 脚本批量生成
`scripts/seed_emotion_profiles.py` SHALL 支持以下运行模式：
- `--city <city_name>`: 仅处理指定城市的 seed POI
- `--dry-run`: 预览处理条数，不调用 LLM
- `--batch-size <n>`: 每批处理条数（默认 10）
- `--concurrency <n>`: 并发 LLM 调用数（默认 2）
- 输出进度条和最终统计（总数/成功/失败/跳过）

#### Scenario: 按城市批量生成
- **WHEN** 运行 `python scripts/seed_emotion_profiles.py --city 上海`
- **THEN** 脚本 MUST 仅处理 place_scenes 中 city="上海" 且 source="seed" 的 POI

#### Scenario: 增量生成（跳过已有）
- **WHEN** place_emotion_profiles 中已有 150 条记录，seed POI 共 200 条
- **THEN** 脚本 MUST 仅处理剩余 50 条，输出 "150 skipped, 50 to process"

#### Scenario: dry-run 模式
- **WHEN** 运行 `python scripts/seed_emotion_profiles.py --dry-run`
- **THEN** 脚本 MUST 输出 "Would process X POIs"，不调用 LLM，不写入数据库

### Requirement: Emotion Space Map 查询集成到 CandidateRetriever
CandidateRetriever 在为每个 stop_type 检索候选 POI 时，SHALL 查询 place_emotion_profiles 表获取 emotion_scores，附加到 UnifiedPOI 的 emotion_features 字段。当 place_emotion_profiles 中无该 POI 的记录时，使用 SceneProfile 的默认维度评分作为 fallback。

#### Scenario: 候选 POI 带有 emotion profile
- **WHEN** stop_type 为 "rest"，检索到 POI "星巴克臻选" 在 place_emotion_profiles 中有记录（quiet=0.85, recovery=0.7）
- **THEN** 返回的 UnifiedPOI.emotion_features MUST 包含该 POI 的真实 emotion_scores

#### Scenario: 无 emotion profile 的 fallback
- **WHEN** 检索到的 POI 在 place_emotion_profiles 中无记录
- **THEN** UnifiedPOI.emotion_features MUST 使用该 POI 所属 scene_id 的 SceneProfile 默认维度评分

#### Scenario: emotion_features 影响 optimizer 评分
- **WHEN** 用户情绪为 stress（RecoveryGoal=RELEASE_PRESSURE），路线 A 的站点全部有 emotion profile（recovery 均值 0.8），路线 B 无 emotion profile（recovery 默认 0.5）
- **THEN** RouteOptimizer 的 emotion_fit 维度 MUST 使路线 A 评分显著高于路线 B（差距 >= 0.15）
