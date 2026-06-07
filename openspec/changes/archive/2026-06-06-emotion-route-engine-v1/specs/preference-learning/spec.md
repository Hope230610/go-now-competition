## ADDED Requirements

### Requirement: 用户偏好画像数据模型
系统 SHALL 定义 UserPreferenceProfile，包含：user_id、scene_preferences（scene_type → float 字典，范围 0-1）、tag_preferences（poi_tag → float 字典）、constraint_tendencies（约束偏好：typical_budget/typical_walk/queue_tolerance 等）、updated_at。画像 MUST 持久化到 user_preference_profiles 表。

#### Scenario: 新用户空画像
- **WHEN** 用户首次使用，无历史事件
- **THEN** UserPreferenceProfile 的 scene_preferences 和 tag_preferences MUST 为空字典

#### Scenario: 画像持久化
- **WHEN** 用户偏好更新
- **THEN** 系统 MUST 将更新后的画像写入 user_preference_profiles 表

### Requirement: 基于事件的偏好更新
系统 SHALL 使用指数移动平均（EMA）更新偏好：`preference[scene_type] = α * current + (1-α) * reward`，其中 α=0.85。reward 由事件类型决定：poi_arrive → 1.0、route_complete → 1.2、route_abort → -0.3。

#### Scenario: 到达 POI 触发偏好更新
- **WHEN** 用户到达一个 park_relax 类型的 POI
- **THEN** scene_preferences["park_relinity"] MUST 更新，新值 = 0.85 * old + 0.15 * 1.0

#### Scenario: 中途退出的惩罚
- **WHEN** 用户对一条以 cafe_ambient 为主的路线发送 route_abort
- **THEN** scene_preferences["cafe_ambient"] MUST 下降，新值 = 0.85 * old + 0.15 * (-0.3)

#### Scenario: 5 次使用后偏好显著变化
- **WHEN** 用户连续 5 次到达 park_relax 类型 POI，初始偏好为 0.5
- **THEN** 5 次更新后 scene_preferences["park_relax"] MUST > 0.7

### Requirement: 声明偏好初始化
系统 SHALL 在首次使用时，从 intent_parser 的 ParsedIntent 中提取声明偏好（如 food_preference、queue_tolerance）初始化画像，而非从 0 开始。

#### Scenario: food_preference 初始化
- **WHEN** 用户首次使用，intent_parser 返回 food_preference="foodie"
- **THEN** scene_preferences 中 foodie 相关 scene_types MUST 初始化为 >= 0.6

#### Scenario: queue_tolerance 初始化
- **WHEN** 用户声明 queue_tolerance="low"
- **THEN** constraint_tendencies.queue_tolerance MUST 初始化为 "low"

### Requirement: 偏好画像查询接口
系统 SHALL 提供 `get_profile(user_id: str) -> UserPreferenceProfile` 方法。当用户无画像时返回空画像（不抛异常）。

#### Scenario: 有画像用户
- **WHEN** 用户有 10+ 条事件记录
- **THEN** get_profile MUST 返回非空的 scene_preferences 和 tag_preferences

#### Scenario: 无画像用户
- **WHEN** 用户无事件记录且无声明偏好
- **THEN** get_profile MUST 返回空 UserPreferenceProfile（所有字典为空）

### Requirement: 偏好影响路线评分
RouteOptimizer MUST 将 UserPreferenceProfile 的 scene_preferences 作为 preference_fit 维度的输入。

#### Scenario: 偏好加权
- **WHEN** 用户 scene_preferences["park_relax"]=0.9，某路线含 2 个 park_relax POI
- **THEN** 该路线的 preference_fit 维度 MUST 高于不含 park POI 的路线（差距 >= 0.15）

#### Scenario: 偏好画像为空时的中性评分
- **WHEN** 用户无偏好画像
- **THEN** preference_fit 维度 MUST 使用 0.5 中性值，不得影响路线排名
