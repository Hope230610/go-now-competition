## MODIFIED Requirements

### Requirement: Route planning pipeline upgrade
RecoveryRouteGenerator MUST 升级为新的 7 步管线：(1) Intent 解析 → (2) EmotionRouteGraph 查询 → (3) UnifiedPOI 候选检索 → (4) ConstraintSolver 约束评估 → (5) RouteOptimizer 优化生成 → (6) 偏好画像加载 → (7) 反馈事件写入。现有 8 步管线 MUST 保留为回退路径。CandidateRetriever.retrieve_candidates() MUST 在主流程中调用营业时间过滤。

#### Scenario: 新管线完整执行
- **WHEN** 输入 emotion="stress"、user_text="想散散心，预算100，不想排队"
- **THEN** 系统 MUST 依次执行 Graph 查询、POI 检索、约束求解、优化生成，返回 >= 3 条评分路线

#### Scenario: 新管线失败回退
- **WHEN** EmotionRouteGraph 或 UnifiedPOI 查询失败
- **THEN** 系统 MUST 回退到现有 RecoveryRouteGenerator 管线

#### Scenario: 营业时间过滤生效
- **WHEN** CandidateRetriever.retrieve_candidates() 执行，departure_time 为 22:00，某 POI 营业时间 09:00-21:00
- **THEN** 该 POI MUST 被过滤出候选列表

#### Scenario: 营业时间数据缺失时放行
- **WHEN** 某 POI 无营业时间数据
- **THEN** 该 POI MUST 保留为候选（permissive default）

#### Scenario: 反馈事件写入
- **WHEN** 路线生成成功并返回给用户
- **THEN** 系统 MUST 写入 route_view 事件到 route_events 表
