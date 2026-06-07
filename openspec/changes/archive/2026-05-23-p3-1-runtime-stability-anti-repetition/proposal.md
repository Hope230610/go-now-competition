## Why

Go Now 已完成 Behavior Control Layer v1（intervention policy + behavior state + feedback loop），但系统缺乏**运行时退化检测**和**推荐重复抑制**能力。随着用户使用次数增加，当前 ScoringService 的固定权重 + history_boost 机制会导致推荐类型收敛（recommendation collapse），最终造成用户推荐疲劳和流失。系统现在需要：先稳定，再学习。

## What Changes

- **新增 RecommendationFreshnessService**：计算重复分数（repetition score）、多样性熵（diversity entropy）、新颖弹性（novelty elasticity），在 ScoringService 中注入 freshness penalty 和 diversity boost
- **新增 RuntimeObservatoryService**：检测 recommendation loops、emotional recurrence、fatigue cascades、motivation decay，输出 runtime health score
- **新增 RecommendationReplayService**：支持完整推荐生命周期回放（emotion → behavior state → scoring → recommendation → feedback），用于调试和审计
- **新增 RuntimeMetricsRepository**：统一聚合 runtime degradation metrics
- **修改 ScoringService**：替换 novelty 为 behavioral_freshness，新增 repetition_penalty 和 fatigue_risk 扣分项
- **新增 BehavioralContextCompiler**：实施 context budget policy，限制每类 prompt context 的 token 预算
- **新增 5 个 observability API endpoints**：health、loops、replay、diversity、drift

## Capabilities

### New Capabilities
- `recommendation-freshness`: 推荐新鲜度引擎 — 计算重复分数、多样性熵、新颖弹性，输出 freshness adjustment 供 ScoringService 消费
- `runtime-observatory`: 运行时健康监控 — 检测 recommendation loops、diversity collapse、fatigue cascades、motivation decay，输出 health score
- `recommendation-replay`: 推荐回放系统 — 完整推荐生命周期记录与回放，支持调试和审计
- `runtime-metrics`: 运行时指标聚合 — 统一收集和查询 runtime degradation metrics
- `context-budget-policy`: Prompt 上下文预算 — 限制每类 context token 预算，防止 prompt entropy

### Modified Capabilities
- `minimal-scoring`: ScoringService 新增 freshness penalty、repetition penalty、fatigue risk 扣分项，替换固定 novelty 为 behavioral_freshness

## Impact

- **代码**：新增 5 个 service 模块，修改 `scoring_service.py`、`pipeline_adapter.py`、`state_loader.py`
- **数据库**：新增 4 张表（runtime_metrics、recommendation_replays、freshness_adjustments、prompt_drift_snapshots）
- **API**：新增 5 个 observability endpoints（`/api/v1/runtime/`）
- **Prompt**：motivation prompt 模板需适配 context budget policy
- **Governance**：所有新增组件必须通过 OpenSpec runtime boundary enforcement
