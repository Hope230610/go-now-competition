## ADDED Requirements

### Requirement: 反馈事件触发偏好更新
FeedbackService 的 `record_event()` 方法 MUST 在事件持久化后异步触发 PreferenceLearningService 的偏好更新。route_complete 事件 MUST 使用 reward=1.2 更新所有路线中 POI 对应的 scene_preferences。route_abort 事件 MUST 使用 reward=-0.3 更新。触发失败 MUST NOT 阻断事件记录的返回。

#### Scenario: route_complete 触发偏好更新
- **WHEN** 用户完成一条包含 ["cafe_ambient", "park_relax", "bookstore_quiet"] 的路线
- **THEN** FeedbackService MUST 异步调用 PreferenceLearningService，scene_preferences 中 cafe_ambient、park_relax、bookstore_quiet 的值 MUST 通过 EMA 更新（reward=1.2）

#### Scenario: route_abort 触发负反馈
- **WHEN** 用户放弃一条以 "crowd_market" 为主的路线
- **THEN** scene_preferences["crowd_market"] MUST 通过 EMA 更新（reward=-0.3）

#### Scenario: 偏好更新失败不阻断
- **WHEN** PreferenceLearningService 抛出异常
- **THEN** FeedbackService 的 record_event() MUST 仍返回成功（201），异常 MUST 仅记录日志

### Requirement: 路线完成状态追踪
route_events 表 MUST 记录路线的完整生命周期事件：route_view → route_select → route_start → poi_arrive（多次）→ route_complete 或 route_abort。每条事件 MUST 包含 route_id 和 created_at。

#### Scenario: 完整生命周期
- **WHEN** 用户查看→选择→开始→到达 2 个 POI→完成一条路线
- **THEN** route_events 表 MUST 包含 6 条事件记录（1 view + 1 select + 1 start + 2 arrive + 1 complete）

#### Scenario: 中途放弃
- **WHEN** 用户开始路线后到达 1 个 POI 后放弃
- **THEN** route_events 表 MUST 包含 4 条事件记录（view + select + start + 1 arrive + abort）
