## MODIFIED Requirements

### Requirement: 候选路线生成
RouteOptimizer SHALL 从 CandidatePool 中组合生成候选路线。生成策略：从每个 stop_type 分组中选 1-2 个候选，组合生成最多 100 条候选路线。每条路线 MUST 包含 3-5 个 stop。optimize() 方法 MUST 内部捕获所有异常并返回空列表，禁止异常传播到调用方。

#### Scenario: 标准生成
- **WHEN** CandidatePool 包含 3 个 stop_type 分组，每组 5 个候选
- **THEN** 系统 MUST 生成 >= 30 条候选路线（每组选1个的笛卡尔积），上限 100 条

#### Scenario: 候选不足
- **WHEN** 某 stop_type 分组仅有 1 个候选
- **THEN** 系统 MUST 仍正常生成路线，该 stop_type 固定使用唯一候选

#### Scenario: 路线长度约束
- **WHEN** 生成候选路线
- **THEN** 每条路线 MUST 包含 >= 3 个且 <= 5 个 stop，低于 3 个 stop 的组合 MUST 被丢弃

#### Scenario: 异常安全
- **WHEN** optimize() 内部任何步骤抛出异常（如 ConstraintSolver TypeError、评分除零、空候选列表）
- **THEN** optimize() MUST catch 该异常、记录日志、返回空列表，MUST NOT 向调用方传播异常
