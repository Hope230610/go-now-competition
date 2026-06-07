## ADDED Requirements

### Requirement: Route Plan 持久化存储
系统 SHALL 将 route plan 持久化到 PostgreSQL 数据库，不依赖内存缓存。每次路线规划请求 MUST 创建一条 route_plans 记录，包含用户会话 ID、情绪状态、约束条件、Tradeoff 标签。

#### Scenario: 创建 Route Plan
- **WHEN** 用户调用 `POST /api/v1/routes/plan` 成功返回路线
- **THEN** 系统 MUST 在 route_plans 表创建一条记录，包含 user_session_id、emotion_state（JSON）、constraint_json（JSON）、tradeoff_labels_json（JSON）、status="active"

#### Scenario: Route Plan 字段完整性
- **WHEN** 创建 route_plan 记录
- **THEN** MUST 包含 id（UUID）、user_session_id（string）、emotion_state（JSONB）、constraint_json（JSONB）、tradeoff_labels_json（JSONB）、created_at（timestamp）、updated_at（timestamp）、status（enum: active/completed/abandoned）

### Requirement: Route Stop 持久化
每条路线的站点 MUST 持久化到 route_stops 表，支持站点级状态更新（已完成/跳过）。

#### Scenario: 创建 Route Stops
- **WHEN** route_plan 创建成功
- **THEN** 系统 MUST 为路线中每个 POI 创建 route_stops 记录，包含 route_plan_id、poi_id、stop_order、arrival_time、dwell_minutes、transport_mode、leg_duration_seconds

#### Scenario: 站点状态更新
- **WHEN** 用户调用 adjust/replan 接口标记某站点已完成
- **THEN** 对应 route_stops 记录的 is_completed MUST 更新为 true

#### Scenario: 站点跳过记录
- **WHEN** 用户在 replan 时跳过某站点
- **THEN** 对应 route_stops 记录 MUST 记录 skipped_reason

### Requirement: Route Plan 查询接口
系统 SHALL 提供查询接口，支持按 user_session_id 查询历史路线。

#### Scenario: 查询用户路线历史
- **WHEN** 调用 `GET /api/v1/routes/history?session_id=xxx`
- **THEN** 系统 MUST 返回该 session 的所有 route_plans（按 created_at 降序），每条 plan 包含其 stops 列表

#### Scenario: 查询单条路线详情
- **WHEN** 调用 `GET /api/v1/routes/{route_id}`
- **THEN** 系统 MUST 返回完整的 route_plan 及其 stops，包含 tradeoff_labels_json

#### Scenario: 不存在的路线
- **WHEN** 查询不存在的 route_id
- **THEN** 系统 MUST 返回 404，body 包含 error message

### Requirement: Adjust/Replan 持久化
adjust 和 replan 操作 MUST 更新已有 route_plan 记录，而非创建新记录（replan 创建新 plan 但关联原 plan）。

#### Scenario: Adjust 更新原 Plan
- **WHEN** 调用 adjust 接口
- **THEN** 系统 MUST 更新原 route_plan 的 constraint_json 和 updated_at，更新受影响的 route_stops

#### Scenario: Replan 创建新 Plan
- **WHEN** 调用 replan 接口
- **THEN** 系统 MUST 创建新的 route_plan 记录，status="active"，原 route_plan status 更新为"abandoned"

### Requirement: 数据库 Migration
系统 SHALL 通过 Alembic migration 创建 route_plans 和 route_stops 表。

#### Scenario: Migration 可逆
- **WHEN** 执行 `alembic upgrade head`
- **THEN** MUST 创建 route_plans 和 route_stops 表；执行 `alembic downgrade` MUST 可回退

#### Scenario: 索引
- **WHEN** 表创建完成
- **THEN** route_plans MUST 有 user_session_id + created_at 复合索引，route_stops MUST 有 route_plan_id + stop_order 复合索引
