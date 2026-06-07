## ADDED Requirements

### Requirement: BehaviorPattern 数据模型
系统 SHALL 定义 `BehaviorPattern`，包含：total_routes_viewed（int）、total_routes_accepted（int）、total_routes_started（int）、total_routes_completed（int）、total_routes_abandoned（int）、accept_rate（float）、start_rate（float）、completion_rate（float）、avg_completion_rate（float）、peak_action_hours（list[int]）、preferred_scenes（list[str]）、abandonment_triggers（list[str]）、streak_current（int）、streak_longest（int）。

#### Scenario: 模型字段完整性
- **WHEN** 分析用户行为
- **THEN** BehaviorPattern MUST 包含全部字段

### Requirement: BehaviorInsightEngine 分析接口
系统 SHALL 提供 `analyze(memories: list[RouteMemory]) -> BehaviorPattern` 方法，从路线记忆列表中提取行为模式。

#### Scenario: 有历史用户
- **WHEN** 用户有 20 条 RouteMemory
- **THEN** analyze() MUST 返回完整的 BehaviorPattern，所有计数和比率 MUST 与实际数据一致

#### Scenario: 无历史用户
- **WHEN** memories 为空列表
- **THEN** analyze() MUST 返回零值 BehaviorPattern（所有计数为 0，比率为 0.0，列表为空）

### Requirement: 接受率计算
accept_rate = total_routes_accepted / total_routes_viewed。无查看记录时为 0.0。

#### Scenario: 计算准确性
- **WHEN** 用户查看 20 条路线，接受 12 条
- **THEN** accept_rate MUST = 0.6

### Requirement: 完成率计算
completion_rate = total_routes_completed / total_routes_started。无开始记录时为 0.0。avg_completion_rate = 所有 RouteMemory.completion_rate 的均值。

#### Scenario: 两种完成率区分
- **WHEN** 用户开始 10 条路线，完成 4 条（completion_rate=0.4），但每条路线平均到达 80% 的 POI（avg_completion_rate=0.8）
- **THEN** completion_rate MUST = 0.4，avg_completion_rate MUST = 0.8

### Requirement: 高峰行动时段
peak_action_hours MUST 统计 route_start 事件的小时分布，返回 Top-3 最频繁时段。

#### Scenario: 时段分布
- **WHEN** 用户在 14:00 开始 5 次，15:00 开始 3 次，10:00 开始 2 次
- **THEN** peak_action_hours MUST = [14, 15, 10]

### Requirement: 偏好场景提取
preferred_scenes MUST 统计被接受路线中出现频率最高的场景类型，返回 Top-5。

#### Scenario: 场景偏好
- **WHEN** 用户接受的路线中 quiet_cafe 出现 8 次，park_relax 出现 5 次
- **THEN** preferred_scenes 第一个 MUST 为 "quiet_cafe"

### Requirement: 放弃触发因素
abandonment_triggers MUST 从 route_abort 事件的 metadata 中提取放弃原因关键词。

#### Scenario: 有放弃记录
- **WHEN** 用户放弃 3 条路线，metadata.reason 分别为 "下雨了"、"太远了"、"排队太长"
- **THEN** abandonment_triggers MUST 包含 ["下雨", "太远", "排队"]

#### Scenario: 无放弃记录
- **WHEN** 用户无 route_abort 事件
- **THEN** abandonment_triggers MUST 为空列表

### Requirement: 连续出行天数
streak_current MUST 计算用户连续有 route_complete 事件的天数。streak_longest MUST 记录历史最长连续天数。

#### Scenario: 连续 3 天
- **WHEN** 用户在 6/4、6/5、6/6 各完成一条路线
- **THEN** streak_current MUST = 3

#### Scenario: 中断
- **WHEN** 用户 6/4 完成，6/5 无完成，6/6 完成
- **THEN** streak_current MUST = 1（重新计数）
