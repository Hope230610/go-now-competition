# Tasks: Behavior Control Layer v1

## Phase 1: 核心行为决策引擎

### Task 1.1: BehaviorProbability Schema + Estimator
- [x] 创建 `app/schemas/behavior.py` — BehaviorProbability dataclass
- [x] 创建 `app/services/behavior/probability_estimator.py`
- [x] 实现 `estimate(emotion, behavior_state, context) -> BehaviorProbability`
- [x] 实现 `compute_fatigue_level()` 和 `compute_recency_decay()` 到 BehaviorAggregator
- [ ] 单元测试: frozen/resistant/activated × high/low intensity 各组合
- **依赖**: 无
- **验证**: estimator 对 6 种 behavior_state 输出合理的概率分布

### Task 1.2: PolicyRegistry + PolicyEngine
- [x] 创建 `app/services/behavior/policy_registry.py` — 策略定义表
- [x] 创建 `app/services/behavior/policy_engine.py` — 策略选择逻辑
- [x] 实现 state → policy 映射规则
- [x] 实现连续 no_action 硬性上限检查 (trajectory 最近 3 次)
- [ ] 单元测试: 各 behavior_state × probability 组合 → 正确策略
- **依赖**: Task 1.1 (BehaviorProbability)
- **验证**: 无 frozen 用户收到 direct_suggestion; 连续 3 次 empathy 后切 neutral

### Task 1.3: InterventionDial + InterventionProfile
- [x] 在 `app/schemas/behavior.py` 添加 InterventionProfile dataclass
- [x] 创建 `app/services/behavior/intervention_dial.py`
- [x] 实现 `calibrate(policy, emotion, behavior_state) -> InterventionProfile`
- [x] 实现 pressure_ceiling 约束 (per-state)
- [x] 实现疲劳度 + 情绪强度调整规则
- [ ] 单元测试: 各 policy × fatigue 组合的 profile 正确性
- **依赖**: Task 1.2 (PolicyDecision)
- **验证**: frozen 用户的 pressure_ceiling ≤ 0.4

### Task 1.4: Pipeline Integration (Step 2.0-2.2 + Silent Path)
- [x] PipelineContext 添加: `behavior_probability`, `policy_decision`, `intervention_profile`
- [x] PipelineResult 添加: `intervention_policy`, `intervention_strength`, `policy_reasoning`
- [x] SpecBoundAIPipeline.execute() 中插入 Step 2.0, 2.1, 2.2
- [x] 实现 Silent Path: empathy_only 时跳过 scenario→archetype→scoring→expression
- [x] Silent Path 生成 presence anchor motivation
- [x] Fallback: 任何步骤失败时降级为 neutral_suggestion
- [ ] 集成测试: full path + silent path 两种路径
- **依赖**: Task 1.1, 1.2, 1.3
- **验证**: frozen+low_prob 用户走 silent path; activated 用户走 full path

---

## Phase 2: Prompt 改造 + API 适配

### Task 2.1: Policy-Conditioned Prompts
- [ ] 创建 `app/prompts/empathy_only_motivation.txt`
- [ ] 修改 `motivation_message.txt` 支持 `{{intervention_policy}}` / `{{motivation_style}}` 变量
- [x] 修改 `_wrap_motivation_llm` 传递 policy 上下文
- [ ] 修改 `_wrap_expression_llm` 接收 InterventionProfile
- [ ] PromptCompiler 注册新 prompt
- **依赖**: Task 1.4
- **验证**: empathy_only 模式下 prompt 不包含行动建议

### Task 2.2: AnalyzeResponse Schema 扩展
- [x] `AnalyzeResponse` 添加: `intervention_policy`, `intervention_strength`, `policy_reasoning`
- [x] `scenario_reasoning` 改为 `ScenarioResponse | None` (允许 null)
- [ ] 确保现有测试通过 (向后兼容)
- [ ] API 文档更新
- **依赖**: Task 1.4
- **验证**: 旧客户端忽略新字段; silent path 返回空 recommendations

### Task 2.3: ScoringService 改造
- [ ] `score_candidates()` 接收 `intervention_profile` 参数
- [ ] memory_reinforce → history_boost 权重提升到 0.15
- [ ] adventure_prompt → novelty 加成
- [ ] reduce_density → diversity 权重降低
- [ ] 单元测试: 各 intervention_profile 下的权重变化
- **依赖**: Task 1.3
- **验证**: memory_reinforce 策略下 history 成功过的 archetype 排名上升

### Task 2.4: BehaviorAggregator 扩展
- [x] 添加 `compute_fatigue_level(feedbacks) -> float`
- [x] 添加 `compute_recency_decay(last_outing_at) -> float`
- [x] 更新 `compute()` 返回 fatigue_level
- [x] UserBehaviorState model: 添加 `fatigue_level` 字段
- [x] Alembic migration
- **依赖**: 无 (可与 Task 1.1 并行)
- **验证**: 近期高强度+低满意度 → 高疲劳度

---

## Phase 3: 审计 + 实验系统

### Task 3.1: BehaviorPolicyLog Model + Migration
- [x] 创建 `app/models/behavior/behavior_policy_log.py`
- [x] Alembic migration: CREATE TABLE behavior_policy_logs
- [ ] 创建 `app/repositories/behavior_policy_log.py`
- **依赖**: 无
- **验证**: migration 成功, 表结构正确

### Task 3.2: 策略决策记录
- [x] PipelineAdapter: pipeline 完成后写入 BehaviorPolicyLog (decision snapshot)
- [ ] Feedback 提交时: 回填 went_outcome, satisfaction, mood_after
- [x] Session service: 传递 experiment variant 到 log
- **依赖**: Task 1.4, Task 3.1
- **验证**: 每个 session 在 BehaviorPolicyLog 中有一条记录

### Task 3.3: Multi-Policy Experiment Framework
- [x] ExperimentService 改造: 支持 4-variant 分配
- [x] `resolve_for_session()` 返回 `policy_override: str | None`
- [x] PolicyEngine: 实验 variant 覆盖规则策略
- [x] UserBehaviorState: 添加 `last_policy`, `last_policy_at`
- [x] Alembic migration
- **依赖**: Task 1.2, Task 3.1
- **验证**: 实验组用户收到指定策略; baseline 组走规则策略

### Task 3.4: 实验效果指标 API
- [ ] 创建 `app/api/v1/experiment_analytics.py`
- [ ] 实现: go_out_rate, go_out_rate_by_state, go_out_rate_by_policy
- [ ] 实现: state_transition_rate, momentum_delta
- [ ] 实现: avg_satisfaction, mood_improvement_rate
- [ ] 实现: strategy × state 交叉矩阵
- **依赖**: Task 3.2
- **验证**: 返回正确的聚合指标

---

## Task 依赖图

```
Task 2.4 (BehaviorAggregator)
    │
    ├──▶ Task 1.1 (ProbabilityEstimator)
    │        │
    │        ├──▶ Task 1.2 (PolicyEngine)
    │        │        │
    │        │        └──▶ Task 1.3 (InterventionDial)
    │        │                 │
    │        │                 ├──▶ Task 2.3 (ScoringService)
    │        │                 │
    │        │                 └──▶ Task 1.4 (Pipeline Integration)
    │        │                          │
    │        │                          ├──▶ Task 2.1 (Prompts)
    │        │                          ├──▶ Task 2.2 (API Schema)
    │        │                          └──▶ Task 3.2 (Decision Logging)
    │        │                                   │
    │        │                                   └──▶ Task 3.4 (Analytics API)
    │        │
    │        └──▶ Task 3.1 (PolicyLog Model) [可并行]
    │                 │
    │                 └──▶ Task 3.3 (Multi-Policy Experiment)
```

## 关键路径

```
Task 2.4 → 1.1 → 1.2 → 1.3 → 1.4 → 2.1 → DONE (core)
                                    └→ 3.2 → 3.3 → 3.4 → DONE (experiment)
```

**预估总工期**: 7-10 人天
- Phase 1 (核心): 3-4 天
- Phase 2 (Prompt + API): 2-3 天
- Phase 3 (审计 + 实验): 2-3 天
