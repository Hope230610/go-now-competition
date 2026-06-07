## MODIFIED Requirements

### Requirement: Route card component
路线卡片 SHALL 升级显示：策略标签、Tradeoff gain/sacrifice 标签、推荐理由、路线标题、预估时间、步行距离、综合评分（视觉指标）、UGC 特征摘要（如"环境安静 · 排队少"）、恢复叙事摘要。展开视图 MUST 包含 UGC 维度评分条和 Tradeoff 维度对比。RouteCard MUST NOT 使用 `any` 类型断言。Tradeoff gain/sacrifice 标签 MUST 使用颜色编码：gain 标签绿色背景、sacrifice 标签橙色背景。每条路线 MUST 展示多条件评分与优化解释，包括美食质量、排队风险、时间预算、路线效率四个维度的可视化评分条。

#### Scenario: Tradeoff 标签样式
- **WHEN** 路线卡片展示 Tradeoff 标签
- **THEN** gains 标签 MUST 使用绿色背景，sacrifices 标签 MUST 使用橙色背景

#### Scenario: 多条件评分可视化
- **WHEN** 路线卡片展示评分维度
- **THEN** MUST 包含美食质量、排队风险、时间预算、路线效率四个维度的评分条（0-100 分制）

#### Scenario: 优化解释
- **WHEN** 路线 API 返回 tradeoff.explanation
- **THEN** 路线卡片 MUST 在评分维度下方展示 explanation 作为优化解释

#### Scenario: UGC 特征摘要
- **WHEN** 路线中 80% 以上 POI 的 UGC quiet_score > 0.7
- **THEN** 卡片 MUST 显示"环境安静"标签

#### Scenario: UGC 维度评分条
- **WHEN** 展开路线卡片
- **THEN** MUST 显示 ugc_fit 维度的细分评分（quiet_score/crowd_score/wait_risk 的路线均值）
