## Context

Go Now 的推荐引擎当前输出单个 POI，用户获得一个地点后需要自行规划后续行程。在情绪低落或决策疲劳时，"去完这个地点之后做什么"成为新的决策负担。

当前系统架构：
- 4-step pipeline：emotion → scenario → recommendation → motivation
- ScenePlaceMatcher 输出 ranked places 列表（默认 limit=3）
- 前端展示推荐卡片，用户选择一个地点

本次变更在现有推荐管线之后新增路线规划层，将多个 POI 组合成情绪恢复路线。

约束：
- Beta Freeze 期间，不允许新增 AI Pipeline 步骤或新 Prompt 体系
- 路线规划是规则驱动的组合逻辑，不引入新的 LLM 调用步骤
- 复用现有 POI 数据和场景匹配能力，不新增数据库表

## Goals / Non-Goals

**Goals:**

- 从情绪状态出发，生成 2~3 条结构化路线，每条 3~5 个 POI
- 路线体现情绪恢复逻辑（如：咖啡馆 → 公园 → 河边散步），而非最短距离
- 解析用户自然语言中的时间、步行、饮食、排队等约束
- 基于七维度加权评分（Emotion Fit、Distance Cost、Time Cost、Crowd Risk、Preference Match、Novelty、Recovery Value）
- 支持动态调整（少排队、少走路、时间优先等）
- 提供路线级别的叙事解释

**Non-Goals:**

- 实时交通/导航/公交
- TSP 最优解（路线内 POI 顺序由情绪恢复逻辑决定，非距离最短）
- 新增数据库表
- 新增 LLM Prompt 体系
- 长期记忆/个性化学习

## Decisions

### Decision 1: 路线规划作为后处理层，不修改现有 Pipeline

**选择**：在现有 4-step pipeline 输出之后，新增 RoutePlanner 服务作为后处理层。

**理由**：
- 现有 pipeline 已稳定运行，修改风险高
- 路线规划是推荐能力增强，不是新 pipeline 步骤
- 符合 Beta Freeze 约束（不新增 AI Pipeline 步骤）

**替代方案**：
- 将路线规划嵌入推荐引擎内部 → 增加推荐引擎复杂度，违反单一职责

### Decision 2: 规则驱动的路线组合，不使用 LLM

**选择**：Route Builder 使用规则引擎组合 POI，不调用 LLM。

**理由**：
- Beta Freeze 禁止新增 Prompt 体系
- 路线组合逻辑可确定性表达（情绪恢复序列 + 约束过滤 + 评分排序）
- LLM 仅用于路线叙事生成（复用现有 motivation 能力）

**替代方案**：
- LLM 生成路线 → 不可控、不可测试、违反 Freeze 约束

### Decision 3: 情绪恢复序列为路线骨架

**选择**：预定义情绪→恢复序列表，作为路线组合的骨架。

**示例**：
- 疲劳：静歇 → 轻度活动 → 恢复性环境
- 压力：释放 → 舒缓 → 愉悦
- 无聊：探索 → 互动 → 沉浸

**理由**：
- 情绪恢复有心理学依据，不能随意组合
- 序列保证路线有"推进感"，不是随机 POI 堆砌
- 可测试、可验证

### Decision 4: 复用 ScenePlaceMatcher 获取候选 POI

**选择**：路线中的每个 stop 通过 ScenePlaceMatcher 获取候选 POI，而非独立的 POI 检索。

**理由**：
- ScenePlaceMatcher 已包含 affinity、need_match、atmosphere_fit 等评分
- 路线规划只需在 matcher 输出基础上增加路线级约束（距离、时间、去重）
- 避免重复建设

### Decision 5: 评分体系七维度加权

**选择**：RouteScorer 使用七维度加权评分，权重可配置。

**维度与默认权重**：
| 维度 | 权重 | 说明 |
|------|------|------|
| Emotion Fit | 0.25 | 路线整体情绪匹配度 |
| Distance Cost | 0.15 | 总步行距离 |
| Time Cost | 0.15 | 总时间是否在用户预算内 |
| Crowd Risk | 0.10 | 拥挤风险 |
| Preference Match | 0.15 | 用户偏好匹配 |
| Novelty | 0.10 | 路线新鲜感 |
| Recovery Value | 0.10 | 情绪恢复推进度 |

**理由**：
- 七维度覆盖用户关心的所有方面
- 权重可配置，支持后续调整
- 每个维度可独立解释

### Decision 6: 路线结果限制 2~3 条

**选择**：每次最多返回 3 条路线，且路线间必须有明显差异。

**理由**：
- 降低决策疲劳（核心产品原则）
- 差异化路线覆盖不同偏好（如：最舒适 vs 最丰富 vs 最省时）
- 用户不需要在 10 条路线中选择

### Decision 7: 前端展示路线卡片 + 时间轴，不展示地图

**选择**：路线结果页使用卡片 + 时间轴 UI，不嵌入地图。

**理由**：
- 产品定位不是地图工具
- 地图增加视觉复杂度，与"低决策压力"矛盾
- 时间轴更直观地表达路线节奏

## Risks / Trade-offs

**[风险] 候选 POI 数据不足**
→ 缓解：当某个 stop 类型候选不足时，跳过该 stop 或替换为同类替代，保证路线完整性

**[风险] 路线内 POI 距离过远**
→ 缓解：Distance Cost 维度惩罚远距离路线，ConstraintSet 中 max_walking_distance 硬约束过滤

**[风险] 情绪恢复序列不适用于所有情绪**
→ 缓解：预定义序列表覆盖主要情绪类型，fallback 到通用"轻松散步"序列

**[权衡] 规则驱动 vs LLM 驱动**
→ 规则驱动牺牲灵活性，换取可控性和可测试性。MVP 阶段优先验证路线概念是否成立，后续可引入 LLM 增强

**[权衡] 不展示地图**
→ 部分用户可能期望地图视图。MVP 阶段优先验证路线卡片是否足够，后续可作为 P2 功能添加
