## Requirements

### Requirement: 用户偏好画像数据模型
系统 SHALL 定义 UserPreferenceProfile，包含：user_id、scene_preferences（scene_type → float 字典，范围 0-1）、tag_preferences（poi_tag → float 字典）、constraint_tendencies（约束偏好：typical_budget/typical_walk/queue_tolerance 等）、updated_at。画像 MUST 持久化到 user_preference_profiles 表。

#### Scenario: 新用户空画像
- **WHEN** 用户首次使用，无历史事件
- **THEN** UserPreferenceProfile 的 scene_preferences 和 tag_preferences MUST 为空字典

#### Scenario: 画像持久化
- **WHEN** 用户偏好更新
- **THEN** 系统 MUST 将更新后的画像写入 user_preference_profiles 表

### Requirement: 基于事件的偏好更新
系统 SHALL 使用指数移动平均（EMA）更新偏好：`preference[scene_type] = α * current + (1-α) * reward`，其中 α=0.85。reward 由事件类型决定：poi_arrive → 1.0、route_complete → 1.2、route_abort → -0.3。当 poi_arrive 事件的 metadata 包含 `dwell_minutes` 时，系统 SHALL 根据实际停留时长调整 reward：若 dwell_minutes > expected_dwell * 1.5，reward 提升至 1.3；若 dwell_minutes < expected_dwell * 0.5，reward 降至 0.6。

#### Scenario: 到达 POI 触发偏好更新
- **WHEN** 用户到达一个 park_relax 类型的 POI
- **THEN** scene_preferences["park_relax"] MUST 更新，新值 = 0.85 * old + 0.15 * 1.0

#### Scenario: 中途退出的惩罚
- **WHEN** 用户对一条以 cafe_ambient 为主的路线发送 route_abort
- **THEN** scene_preferences["cafe_ambient"] MUST 下降，新值 = 0.85 * old + 0.15 * (-0.3)

#### Scenario: 长停留强化正向信号
- **WHEN** 用户到达 cafe_ambient 类型 POI，metadata.dwell_minutes=60，expected_dwell=30
- **THEN** dwell_ratio = 60/30 = 2.0 > 1.5，reward MUST 调整为 1.3，scene_preferences["cafe_ambient"] 更新 = 0.85 * old + 0.15 * 1.3

#### Scenario: 短停留弱化正向信号
- **WHEN** 用户到达 park_relax 类型 POI，metadata.dwell_minutes=5，expected_dwell=35
- **THEN** dwell_ratio = 5/35 ≈ 0.14 < 0.5，reward MUST 调整为 0.6，scene_preferences["park_relax"] 更新 = 0.85 * old + 0.15 * 0.6

#### Scenario: 无 dwell_minutes 时保持原始 reward
- **WHEN** poi_arrive 事件的 metadata 不包含 dwell_minutes 字段
- **THEN** reward MUST 保持为 1.0（原始默认值），不做 dwell-time 调整

#### Scenario: 5 次使用后偏好显著变化
- **WHEN** 用户连续 5 次到达 park_relax 类型 POI（无 dwell_minutes），初始偏好为 0.5
- **THEN** 5 次更新后 scene_preferences["park_relax"] MUST > 0.7

### Requirement: 声明偏好初始化
系统 SHALL 在首次使用时，从 intent_parser 的 ParsedIntent 中提取声明偏好（如 food_preference、queue_tolerance）初始化画像，而非从 0 开始。

#### Scenario: 首次使用初始化
- **WHEN** 用户首次请求路线，ParsedIntent 中 queue_tolerance="low", food_required=true
- **THEN** UserPreferenceProfile 的 constraint_tendencies MUST 包含 queue_tolerance="low" 和 food_preference="required"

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

## ADDED Requirements

### Requirement: Cold-start 与历史画像融合
系统 SHALL 提供 `build_fused_preferences(user_id: str, parsed_intent: ParsedIntent) -> UserPreferenceProfile` 方法。当用户有历史事件时，使用加权融合：`w = α·cold_start + (1-α)·user_history`，其中 `α = max(0.3, 1 - n/50)`，n 为历史事件数。当用户无历史事件时，MUST 使用 cold-start 权重（从 ParsedIntent 提取声明偏好）。

#### Scenario: 新用户 cold-start
- **WHEN** 用户无历史事件，ParsedIntent 中 queue_tolerance="low", food_required=true
- **THEN** 返回的 UserPreferenceProfile MUST 包含 constraint_tendencies.queue_tolerance="low" 和 food_preference="required"，scene_preferences 使用全局均值 0.5

#### Scenario: 有历史用户融合
- **WHEN** 用户有 20 条历史事件，scene_preferences["park_relax"]=0.8，cold_start 均值=0.5
- **THEN** α = max(0.3, 1 - 20/50) = 0.6，融合后 park_relax = 0.6*0.5 + 0.4*0.8 = 0.62

#### Scenario: 深度历史用户
- **WHEN** 用户有 100+ 条历史事件，α 达到下限 0.3
- **THEN** 融合权重为 0.3*cold_start + 0.7*user_history，历史画像主导

#### Scenario: 融合结果持久化
- **WHEN** 融合计算完成
- **THEN** 融合后的画像 MUST 写入 user_preference_profiles 表（更新 updated_at）

### Requirement: 偏好权重注入评分管线
RouteOptimizer MUST 在评分前调用 `build_fused_preferences()` 获取用户偏好画像，将 scene_preferences 作为 preference_fit 维度的输入。偏好查询失败 MUST NOT 阻断评分流程，此时 preference_fit 使用中性值 0.5。

#### Scenario: 正常注入
- **WHEN** 用户有偏好画像，scene_preferences["cafe_ambient"]=0.9
- **THEN** 包含 cafe_ambient POI 的路线在 preference_fit 维度 MUST 获得 >= 0.7 的评分

#### Scenario: 查询失败降级
- **WHEN** 偏好画像查询超时或抛异常
- **THEN** preference_fit MUST 使用中性值 0.5，日志 MUST 记录 "preference_fallback"
