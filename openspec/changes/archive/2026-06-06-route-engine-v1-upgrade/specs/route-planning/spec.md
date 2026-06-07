## MODIFIED Requirements

### Requirement: 情绪-恢复序列查询
系统 SHALL 通过 EmotionRouteGraph 查询情绪到恢复序列的映射，替代当前直接硬编码的 recovery_sequences.py 映射。查询流程：emotion → EmotionRouteGraph.query_graph() → RecoveryGoal + scene_types + poi_tags → CandidatePool 构建。映射 MUST 覆盖至少：fatigue, stress, boredom, low_mood, anxiety。系统 MUST 同时保留现有 RecoveryGoal 枚举和 recovery_sequence.py 作为回退。当 place_emotion_profiles 表有数据时，EmotionRouteGraph 的 scene_nodes MUST 附加该 scene 下各 POI 的 emotion_scores 用于置信度计算。

#### Scenario: Fatigue recovery sequence via Graph
- **WHEN** 用户主情绪为 "fatigue"，且 place_emotion_profiles 表中 quiet_cafe 类型有 20+ 条记录
- **THEN** 系统 MUST 通过 EmotionRouteGraph 查询得到 RecoveryGoal=RESTORE_ENERGY，scene_types 包含 "quiet_recovery"、"solo_rest"，且 scene_nodes 的 confidence MUST >= 0.7（基于 place_emotion_profiles 数据密度）

#### Scenario: Stress recovery sequence via Graph
- **WHEN** 用户主情绪为 "stress"
- **THEN** 系统 MUST 通过 EmotionRouteGraph 查询得到 RecoveryGoal=RELEASE_PRESSURE，scene_types 包含 "park_relax"、"riverside_walk"

#### Scenario: 数据密度不足时的置信度降级
- **WHEN** 某 scene_type 在 place_emotion_profiles 中仅有 < 5 条记录
- **THEN** 该 scene_node 的 confidence MUST 降为 0.4，并在 GraphQueryResult.metadata 中标记 "low_data_density"

### Requirement: Emotion Space Map V1 数据自动生成
系统 SHALL 提供 `scripts/seed_emotion_profiles.py` 脚本，从种子 POI 数据批量生成 place_emotion_profiles 记录。处理流程：1) 遍历 place_scenes 表中所有 seed source 的 POI；2) 查询对应 ugc_features（如有）；3) 结合 POI category + UGC 特征构建 context；4) 调用 Gemini API 生成 emotion_scores（8 维）和 recovery_scores（5 维）；5) 写入 place_emotion_profiles 表。

#### Scenario: 从 seed POI 生成 emotion profile
- **WHEN** place_scenes 表中有 200 条 seed source 的 POI
- **THEN** 脚本 MUST 为每条 POI 生成一条 place_emotion_profiles 记录，包含 emotion_scores（quiet/social/recovery/novelty/energy/nature/foodie/creative 各 0-1）和 recovery_scores（对应 5 个 RecoveryGoal 的亲和度）

#### Scenario: UGC 数据增强 emotion profile 精度
- **WHEN** 某 POI 在 ugc_features 表中有数据（quiet_score=0.8, crowd_score=0.2）
- **THEN** 脚本 MUST 将 UGC 特征注入 LLM prompt context，生成的 emotion_scores 中 quiet 维度 MUST 显著高于无 UGC 数据的同类 POI

#### Scenario: LLM 调用失败回退
- **WHEN** Gemini API 调用失败
- **THEN** 脚本 MUST 使用 category-based 默认 emotion profile（如 cafe → quiet=0.7, recovery=0.6），记录 confidence="low"，继续处理下一条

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
