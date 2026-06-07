## MODIFIED Requirements

### Requirement: Route planning pipeline upgrade
RecoveryRouteGenerator MUST 升级为新的 8 步管线：(1) Intent 解析 → (2) EmotionRouteGraph 查询 → (3) UnifiedPOI 候选检索 → (4) UGC 特征预取 → (5) ConstraintSolver 约束评估 → (6) RouteOptimizer 优化生成（含高德真实路网时间） → (7) TradeoffEngine 权衡分析 → (8) Route Plan 持久化 + 反馈事件写入。现有 7 步管线 MUST 保留为回退路径。CandidateRetriever.retrieve_candidates() MUST 在主流程中调用营业时间过滤。步骤 (6) MUST 使用高德驾行时间 API 获取相邻 stop 的真实路网时间，用于 distance_cost 和 time_cost 评分维度。

#### Scenario: 新管线完整执行
- **WHEN** 输入 emotion="stress"、user_text="想散散心，预算100，不想排队"
- **THEN** 系统 MUST 依次执行 Graph 查询、POI 检索、UGC 预取、约束求解、优化生成（使用高德真实时间）、Tradeoff 分析、持久化，返回 3 条评分路线，每条含 TradeoffResult

#### Scenario: 新管线失败回退
- **WHEN** EmotionRouteGraph 或 UnifiedPOI 查询失败
- **THEN** 系统 MUST 回退到现有 RecoveryRouteGenerator 管线（无 Tradeoff 分析）

#### Scenario: Tradeoff 分析步骤
- **WHEN** RouteOptimizer 输出 3 条候选路线
- **THEN** 系统 MUST 调用 TradeoffEngine 对 3 条路线做权衡分析，输出 gains/sacrifices/explanation/route_label

#### Scenario: 高德路网时间注入
- **WHEN** RouteOptimizer 生成候选路线后进入评分阶段
- **THEN** MUST 调用高德驾车/步行时间 API 获取相邻 stop 的真实路网时间，distance_cost 和 time_cost 维度 MUST 基于真实时间计算

#### Scenario: 路网时间 API 不可用回退
- **WHEN** 高德路网时间 API 返回错误或超时
- **THEN** RouteOptimizer MUST 回退到 Haversine 直线距离估算，日志中 MUST 记录 "amap_fallback"
