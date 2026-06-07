## ADDED Requirements

### Requirement: 候选路线生成
RouteOptimizer SHALL 从 CandidatePool 中组合生成候选路线。生成策略：从每个 stop_type 分组中选 1-2 个候选，组合生成最多 100 条候选路线。每条路线 MUST 包含 3-5 个 stop。

#### Scenario: 标准生成
- **WHEN** CandidatePool 包含 3 个 stop_type 分组，每组 5 个候选
- **THEN** 系统 MUST 生成 >= 30 条候选路线（每组选1个的笛卡尔积），上限 100 条

#### Scenario: 候选不足
- **WHEN** 某 stop_type 分组仅有 1 个候选
- **THEN** 系统 MUST 仍正常生成路线，该 stop_type 固定使用唯一候选

#### Scenario: 路线长度约束
- **WHEN** 生成候选路线
- **THEN** 每条路线 MUST 包含 >= 3 个且 <= 5 个 stop，低于 3 个 stop 的组合 MUST 被丢弃

### Requirement: 多策略评分排序
RouteOptimizer MUST 使用新评分公式：`score = emotion_fit * 0.3 + preference_fit * 0.2 + ugc_fit * 0.15 + distance_cost * 0.15 + time_cost * 0.1 + novelty * 0.1`。对候选路线评分后取 Top 10。

#### Scenario: 评分排序
- **WHEN** 生成 100 条候选路线
- **THEN** 系统 MUST 对每条路线计算综合评分，按降序排列，返回 Top 10

#### Scenario: ugc_fit 纳入评分
- **WHEN** 路线 A 的 POI 全部有 UGC 数据（wait_risk 均 < 0.3），路线 B 无 UGC 数据
- **THEN** 路线 A 的 ugc_fit 维度 MUST 显著高于路线 B（差距 >= 0.1）

#### Scenario: preference_fit 基于偏好画像
- **WHEN** 用户有偏好画像（history 中 park 类型偏好 = 0.8）
- **THEN** 包含 park 类型 POI 的路线 MUST 在 preference_fit 维度获得加分

### Requirement: LLM 叙事生成与最终筛选
RouteOptimizer MUST 对 Top 10 路线调用 LLM 生成恢复叙事，然后基于叙事质量和评分综合选出 Top 3 返回。

#### Scenario: Top 3 输出
- **WHEN** Top 10 路线均已评分并生成叙事
- **THEN** 系统 MUST 返回 Top 3 路线，每条包含完整的 stops、score、narrative、timeline

#### Scenario: LLM 失败回退
- **WHEN** LLM 叙事生成失败
- **THEN** 系统 MUST 使用现有 recovery_narratives.py 的模板叙事作为回退，不得因叙事失败而减少返回路线数

### Requirement: 多样性保证
Top 3 路线 MUST 体现策略差异：至少 2 条路线的 Top 1 stop_type 不同。

#### Scenario: 策略多样性
- **WHEN** 生成 Top 3
- **THEN** 路线 1 和路线 2 的第一个 stop 的 stop_type MUST 不同（如路线 1 以 "rest" 开始，路线 2 以 "walk" 开始）

#### Scenario: 候选同质化时的回退
- **WHEN** 所有候选路线的 stop_type 高度同质（Top 10 中 80% 以上相同）
- **THEN** 系统 MUST 在返回结果中标记 "diversity_warning": true
