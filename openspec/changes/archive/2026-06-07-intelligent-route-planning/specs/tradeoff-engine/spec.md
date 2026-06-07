## ADDED Requirements

### Requirement: Tradeoff 分析引擎
系统 SHALL 提供 TradeoffEngine 服务，对 top-K 候选路线进行多目标权衡分析。输入为 RouteOptimizer 输出的候选路线列表（含六维评分），输出为每条路线的 Gain/Sacrifice 标签列表和自然语言解释。TradeoffEngine MUST 在 RouteOptimizer 之后、API 返回之前执行。

#### Scenario: 三条路线权衡分析
- **WHEN** RouteOptimizer 输出三条候选路线，评分维度分别为 emotion_fit/preference_fit/ugc_fit/distance_cost/time_cost/novelty
- **THEN** TradeoffEngine MUST 为每条路线输出 TradeoffResult，包含 gains（该路线优于其他路线的维度）、sacrifices（该路线劣于其他路线的维度）、explanation（自然语言解释）

#### Scenario: Gain/Sacrifice 阈值
- **WHEN** 路线 A 的 ugc_fit=0.85，路线 B 的 ugc_fit=0.60
- **THEN** 路线 A MUST 在 gains 中包含 "ugc_fit" 标签（差距 >= 0.15 视为显著），路线 B MUST 在 sacrifices 中包含 "ugc_fit"

#### Scenario: 无显著差异
- **WHEN** 三条路线某维度差距均 < 0.10
- **THEN** 该维度 MUST NOT 出现在任何路线的 gains 或 sacrifices 中

### Requirement: Tradeoff 标签生成
TradeoffEngine MUST 为每个 gain/sacrifice 生成人类可读的中文标签。标签格式为"维度名 + 方向 + 量化描述"。

#### Scenario: UGC 维度标签
- **WHEN** 路线 A 的 ugc_fit=0.85（三条路线中最高），平均 quiet_score=0.8，平均 wait_risk=0.2
- **THEN** gain 标签 MUST 为类似"环境安静·排队少"的描述

#### Scenario: 时间维度标签
- **WHEN** 路线 B 的 time_cost=0.9（三条路线中最高，即耗时最短），总时间 90 分钟
- **THEN** gain 标签 MUST 为类似"最快完成·仅需90分钟"的描述

#### Scenario: 情绪维度标签
- **WHEN** 路线 C 的 emotion_fit=0.9（三条路线中最高），recovery_goal=RESTORE_ENERGY
- **THEN** gain 标签 MUST 为类似"最适合恢复能量"的描述

### Requirement: 自然语言解释生成
TradeoffEngine MUST 使用规则模板为每条路线生成自然语言解释（1-2 句话），说明"为什么推荐这条路线"。解释 MUST 包含该路线最突出的 gain 和最主要的 sacrifice。

#### Scenario: 解释包含 gain 和 sacrifice
- **WHEN** 路线 A 的主要 gain 为 ugc_fit，主要 sacrifice 为 time_cost
- **THEN** explanation MUST 类似："这条路线美食体验最好，环境安静排队少，但需要多花 20 分钟"

#### Scenario: 解释语气
- **WHEN** 生成任何路线解释
- **THEN** 语气 MUST 温和、克制、有陪伴感，MUST NOT 使用说教或鸡汤语气

#### Scenario: 无 sacrifice 时的解释
- **WHEN** 路线在所有维度均为最优或接近最优
- **THEN** explanation MUST 突出综合优势，如"这条路线综合体验最均衡"

### Requirement: Tradeoff 结构化输出
TradeoffEngine 的输出 MUST 为结构化 JSON，包含 gains 列表、sacrifices 列表、explanation 字符串、route_label（策略标签）。

#### Scenario: 输出结构
- **WHEN** TradeoffEngine 完成分析
- **THEN** 每条路线 MUST 返回 TradeoffResult { gains: TradeoffTag[], sacrifices: TradeoffTag[], explanation: string, route_label: string }

#### Scenario: TradeoffTag 结构
- **WHEN** 构建 TradeoffTag
- **THEN** MUST 包含 dimension（维度名）、direction（gain/sacrifice）、label（中文标签）、delta（与次优路线的差距数值）

### Requirement: 路线策略标签
TradeoffEngine MUST 为每条路线分配一个策略标签，基于该路线最突出的 gain 维度。标签 MUST 从以下集合中选择：恢复优先、探索优先、效率优先、美食优先、性价比优先。

#### Scenario: 恢复优先标签
- **WHEN** 路线的 emotion_fit 为三条路线中最高，且差距 >= 0.15
- **THEN** route_label MUST 为"恢复优先"

#### Scenario: 效率优先标签
- **WHEN** 路线的 time_cost + distance_cost 综合最优
- **THEN** route_label MUST 为"效率优先"

#### Scenario: 标签不重复
- **WHEN** 三条路线的策略标签
- **THEN** 三条路线的 route_label MUST NOT 完全相同；如有冲突，按维度优先级 emotion_fit > novelty > time_cost > ugc_fit > preference_fit 分配
