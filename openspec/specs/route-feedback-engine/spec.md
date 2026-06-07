## ADDED Requirements

### Requirement: 路线行为事件模型
系统 SHALL 定义 RouteEvent 数据模型，包含：id（UUID）、user_id、route_id、event_type（枚举：route_view/route_select/route_start/poi_arrive/route_complete/route_abort）、poi_id（可选）、metadata（JSONB）、created_at。

#### Scenario: 事件写入
- **WHEN** 用户查看路线结果页
- **THEN** 系统 MUST 写入一条 event_type="route_view" 的 RouteEvent

#### Scenario: 带 POI 关联的事件
- **WHEN** 用户到达路线中的某个 POI
- **THEN** 系统 MUST 写入 event_type="poi_arrive"，poi_id 字段 MUST 为该 POI 的标识

#### Scenario: 退出原因记录
- **WHEN** 用户中途退出路线
- **THEN** 系统 MUST 写入 event_type="route_abort"，metadata MUST 包含退出前的最后 poi_id 和可选的退出原因

### Requirement: 事件记录 API
系统 SHALL 提供 POST /routes/feedback 端点，接受 route_id 和 event_type，持久化到 route_events 表。端点 MUST 支持幂等性（相同 route_id + event_type + timestamp 窗口内不重复写入）。

#### Scenario: 正常记录
- **WHEN** POST /routes/feedback body 为 {"route_id": "xxx", "event_type": "route_select"}
- **THEN** 系统 MUST 返回 201，route_events 表 MUST 新增一条记录

#### Scenario: 幂等性
- **WHEN** 1 秒内对同一 route_id 发送两条相同 event_type 的请求
- **THEN** 系统 MUST 只写入一条记录，第二条返回 200（已存在）

#### Scenario: 无效事件类型
- **WHEN** event_type 不在枚举值中
- **THEN** 系统 MUST 返回 422 验证错误

### Requirement: 路线历史查询
系统 SHALL 提供 GET /routes/history 端点，返回用户最近 20 条路线的事件摘要。

#### Scenario: 历史查询
- **WHEN** 用户有 15 条路线事件记录
- **THEN** GET /routes/history MUST 返回 15 条记录，每条包含 route_id、event_types 列表、first_event_at、last_event_at

#### Scenario: 空历史
- **WHEN** 用户无任何路线事件
- **THEN** 返回空列表，不得抛出异常

### Requirement: 路线完成度计算
系统 SHALL 根据 poi_arrive 事件计算路线完成度（已到达 POI 数 / 路线总 POI 数）。

#### Scenario: 部分完成
- **WHEN** 路线含 4 个 POI，用户到达了 2 个
- **THEN** 完成度 MUST 为 0.5

#### Scenario: 完全完成
- **WHEN** 用户到达所有 POI 后发送 route_complete
- **THEN** 完成度 MUST 为 1.0，route_events 表 MUST 有对应数量的 poi_arrive 记录

### Requirement: 路线行为事件模型扩展
RouteEvent 的 event_type 枚举 MUST 包含：route_view、route_select、route_start、poi_arrive、route_complete、route_abort。其中 route_start 为新增事件类型，用于记录用户实际开始出行。

#### Scenario: route_start 事件
- **WHEN** 用户点击"开始出行"按钮
- **THEN** 系统 MUST 写入 event_type="route_start" 的 RouteEvent

#### Scenario: 事件链完整性
- **WHEN** 用户完整出行流程
- **THEN** route_events 表 MUST 按时间顺序包含：route_view → route_select → route_start → poi_arrive(×N) → route_complete

### Requirement: 事件写入触发 RouteMemory 更新
当 route_complete 或 route_abort 事件写入时，系统 MUST 触发 RouteMemoryService.materialize() 更新该路线的生命周期状态。

#### Scenario: 完成触发更新
- **WHEN** 写入 route_complete 事件
- **THEN** 系统 MUST 调用 RouteMemoryService.materialize() 更新该路线的 completed_at 和 completion_rate

#### Scenario: 放弃触发更新
- **WHEN** 写入 route_abort 事件
- **THEN** 系统 MUST 调用 RouteMemoryService.materialize() 更新该路线的 abandoned_at

### Requirement: feedback_score 扩展
route_complete 事件的 metadata MUST 支持 feedback_score 字段（1-5 整数），用于记录用户对路线的主观评分。

#### Scenario: 带评分的完成事件
- **WHEN** POST /routes/feedback body 包含 event_type="route_complete", metadata.feedback_score=4
- **THEN** RouteEvent 的 metadata MUST 包含 feedback_score=4

#### Scenario: 评分范围
- **WHEN** feedback_score = 0 或 6
- **THEN** 系统 MUST 返回 422 验证错误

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
