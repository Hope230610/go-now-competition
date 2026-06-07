## ADDED Requirements

### Requirement: POST /route-actions/start 端点
系统 SHALL 提供 POST /route-actions/start 端点，接受 route_id，记录 route_start 事件到 route_events 表。端点 MUST 受 ACTION_INTELLIGENCE_ENABLED Feature Flag 控制。

#### Scenario: 正常记录
- **WHEN** POST /route-actions/start body 为 {"route_id": "xxx"}
- **THEN** 系统 MUST 写入 event_type="route_start" 的 RouteEvent，返回 201

#### Scenario: Flag 关闭
- **WHEN** ACTION_INTELLIGENCE_ENABLED=False
- **THEN** 端点 MUST 返回 404

#### Scenario: 无效 route_id
- **WHEN** route_id 不存在
- **THEN** 系统 MUST 返回 404

### Requirement: POST /route-actions/complete 端点
系统 SHALL 提供 POST /route-actions/complete 端点，接受 route_id 和可选的 feedback_score（1-5），记录 route_complete 事件。当提供 feedback_score 时，MUST 存入 metadata。

#### Scenario: 完成记录
- **WHEN** POST /route-actions/complete body 为 {"route_id": "xxx", "feedback_score": 4}
- **THEN** 系统 MUST 写入 event_type="route_complete"，metadata MUST 包含 feedback_score=4

#### Scenario: 无反馈评分
- **WHEN** body 不包含 feedback_score
- **THEN** 系统 MUST 写入 route_complete 事件，metadata 中 feedback_score 为 None

#### Scenario: 评分范围校验
- **WHEN** feedback_score = 6（超出 1-5 范围）
- **THEN** 系统 MUST 返回 422 验证错误

### Requirement: POST /route-actions/abandon 端点
系统 SHALL 提供 POST /route-actions/abandon 端点，接受 route_id 和可选的 reason（str），记录 route_abort 事件。

#### Scenario: 放弃记录
- **WHEN** POST /route-actions/abandon body 为 {"route_id": "xxx", "reason": "下雨了"}
- **THEN** 系统 MUST 写入 event_type="route_abort"，metadata MUST 包含 reason="下雨了"

#### Scenario: 无原因
- **WHEN** body 不包含 reason
- **THEN** 系统 MUST 写入 route_abort 事件，metadata 中 reason 为 None

### Requirement: GET /users/action-profile 端点
系统 SHALL 提供 GET /users/action-profile 端点，返回用户的 ActionProfile，包含 archetype、行为统计和 BehaviorPattern。

#### Scenario: 有历史用户
- **WHEN** 用户有 15 条路线记录
- **THEN** 返回 MUST 包含 archetype、accept_rate、start_rate、completion_rate、behavior_pattern

#### Scenario: 新用户
- **WHEN** 用户无路线记录
- **THEN** 返回 MUST 包含 archetype=HESITANT，所有统计值为 0 或默认值

#### Scenario: Flag 关闭
- **WHEN** ACTION_INTELLIGENCE_ENABLED=False
- **THEN** 端点 MUST 返回 404

### Requirement: GET /users/action-insights 端点
系统 SHALL 提供 GET /users/action-insights 端点，返回 BehaviorInsightEngine 的分析结果。

#### Scenario: 正常查询
- **WHEN** 用户有历史数据
- **THEN** 返回 MUST 包含 peak_action_hours、preferred_scenes、abandonment_triggers、streak_current、streak_longest

#### Scenario: 无历史数据
- **WHEN** 用户无路线记录
- **THEN** 返回 MUST 包含空值/零值，不得抛出异常

### Requirement: 端点幂等性
route-actions 端点 MUST 支持幂等性。相同 route_id + 相同 event_type 在 1 秒窗口内 MUST 不重复写入。

#### Scenario: 重复请求
- **WHEN** 1 秒内对同一 route_id 发送两条 POST /route-actions/start
- **THEN** 系统 MUST 只写入一条记录
