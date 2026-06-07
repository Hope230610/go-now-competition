## MODIFIED Requirements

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
