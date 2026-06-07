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
