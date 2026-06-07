## MODIFIED Requirements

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
