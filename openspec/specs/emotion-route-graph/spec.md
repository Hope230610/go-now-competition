## ADDED Requirements

### Requirement: Emotion Route Graph data model
系统 SHALL 定义 EmotionRouteGraph 作为内存数据结构，包含 emotion → RecoveryGoal → scene_types → poi_tags 的四层映射关系。每个 emotion 标签 MUST 映射到至少一个 RecoveryGoal，每个 RecoveryGoal MUST 映射到至少 2 个 scene_types，每个 scene_type MUST 映射到至少 2 个 poi_tags。

#### Scenario: stress 情绪查询图谱
- **WHEN** 输入 emotion 标签为 "stress"
- **THEN** 系统返回 RecoveryGoal "RELEASE_PRESSURE"，关联 scene_types 包含 "park_relax" 和 "riverside_walk"，poi_tags 包含 "quiet"、"low_crowd"、"nature"

#### Scenario: 未知情绪标签回退
- **WHEN** 输入 emotion 标签不在已知映射中
- **THEN** 系统 MUST 使用 fallback 映射，返回 RecoveryGoal "RESTORE_ENERGY" 及其默认 scene_types 和 poi_tags

#### Scenario: 多目标映射
- **WHEN** 一个 emotion 标签映射到多个 RecoveryGoal（如 "anxiety" → REDUCE_STIMULATION 和 RELEASE_PRESSURE）
- **THEN** 系统 MUST 按权重排序返回所有映射目标，权重由 emotion-goal affinity matrix 定义

### Requirement: Graph 查询接口
系统 SHALL 提供 `query_graph(emotion: str) -> GraphQueryResult` 方法，返回结构化的图谱查询结果，包含 primary_goal、secondary_goals、scene_types、poi_tags、confidence_score。

#### Scenario: 正常查询返回完整结果
- **WHEN** 调用 query_graph("fatigue")
- **THEN** 返回的 GraphQueryResult MUST 包含 primary_goal（RecoveryGoal类型）、scene_types 列表（至少2个）、poi_tags 列表（至少2个）、confidence_score（0.0-1.0）

#### Scenario: confidence 计算
- **WHEN** 情绪标签有精确映射
- **THEN** confidence_score MUST >= 0.8；使用 fallback 映射时 MUST <= 0.5

### Requirement: 与现有 RecoveryGoal 系统兼容
EmotionRouteGraph MUST 复用现有 `recovery_goal.py` 中的 RecoveryGoal 枚举和 emotion_to_goal_mapping，不得定义重复的枚举值。图谱数据结构 MUST 能从现有 SceneProfile 注册表中导入 scene_types。

#### Scenario: 枚举一致性
- **WHEN** EmotionRouteGraph 和 recovery_goal.py 同时加载
- **THEN** 两个模块中的 RecoveryGoal 枚举值 MUST 完全一致，不得出现重复定义

#### Scenario: SceneProfile 导入
- **WHEN** 初始化 EmotionRouteGraph
- **THEN** 系统 MUST 从 scene_profile.py 的 SCENE_REGISTRY 导入所有 12 个 scene_types 及其维度评分
