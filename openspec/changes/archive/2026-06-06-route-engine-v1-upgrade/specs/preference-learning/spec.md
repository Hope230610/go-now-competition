## MODIFIED Requirements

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
