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
