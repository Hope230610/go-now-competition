# Design: Behavior Control Layer v1

## 技术决策记录

### Decision 1: 规则化概率估算 (非 ML)

**选择**: 使用加权启发式计算 P(go_out), 不引入 ML 模型。

**原因**:
- 当前用户数据量不足以训练可靠模型 (< 1000 sessions)
- 规则化估算可立即调试、可解释、可干预
- 后续可用 `BehaviorPolicyLog` 数据训练 logistic regression, 无需改架构

**权衡**: 精度低于 ML, 但 MVP 阶段优先可解释性和可控性。

**How to apply**: `BehaviorProbabilityEstimator` 内部为纯函数, 无外部依赖, 未来可替换为 trained model 而不影响上下游。

---

### Decision 2: 行为概率插入点 = Emotion Analysis 之后, Scenario 之前

**选择**: Step 2.0 (概率) 和 Step 2.1 (策略) 插入在 Step 1.5 (Cognitive Resolution) 之后, Step 2 (Scenario) 之前。

**原因**:
- Emotion Analysis 提供情绪信号 (intensity, valence, arousal)
- Cognitive Resolution 提供认知负荷
- UserBehaviorState 已在 context 中 (PipelineAdapter 加载)
- 这些信号足以做出策略决策
- 避免在确定"不推荐"后仍执行 Scenario → Archetype → Scoring 的浪费

**权衡**: Scenario 信息 (time_context) 被跳过。但 behavior probability 有自己的 time_of_day_factor 可补偿。

---

### Decision 3: Silent Path 返回空 recommendations 列表

**选择**: `empathy_only` 策略下, `recommendations = []`, `scenario_reasoning = null`。

**原因**:
- 最小化 API 变更
- 前端只需检查 `recommendations.length === 0`
- 不引入新的 response type (避免前端大改)

**权衡**: 前端需要处理空推荐状态, 但这比引入新的 response_type 更简洁。

---

### Decision 4: Intervention Dial 为连续 float (0.0-1.0)

**选择**: 干预强度为连续浮点数, 而非离散枚举。

**原因**:
- 允许微调: frozen 用户可以从 0.3 缓慢提升到 0.5
- 实验可搜索连续空间 (e.g. strength=0.4 vs 0.6)
- 但通过 `pressure_ceiling` 硬性上限约束

**权衡**: 比离散等级更灵活, 但也更难调试。通过 `BehaviorPolicyLog` 记录每次决策来保证可追溯性。

---

### Decision 5: Experiment Variant 覆盖 Policy Engine

**选择**: 实验 variant 可以完全覆盖规则化策略选择。

**原因**:
- 实验的目的是验证不同策略的效果
- 如果实验不能覆盖规则, 就无法做真正的 A/B 测试
- `policy_source = "experiment"` 标记区分实验决策和规则决策

**权衡**: 实验组用户可能收到不适合的策略。通过 `pressure_ceiling` 仍然生效来限制伤害。

---

### Decision 6: 连续 no_action 硬性上限

**选择**: 连续 3 次 `empathy_only` 后, 强制切换为 `neutral_suggestion`。

**原因**:
- 防止系统对用户"放弃"
- 即使概率很低, 也偶尔提供选项保持连接
- 这是产品价值观: "我们始终在这里"

**How to apply**: 在 PolicyEngine 中检查 `trajectory` 中最近 3 次的 `last_policy`, 如果全是 `empathy_only`, override 为 `neutral_suggestion`。

---

### Decision 7: BehaviorPolicyLog 延迟写入结果

**选择**: `went_outcome`, `satisfaction`, `mood_after` 字段在 feedback 提交后回填。

**原因**:
- 策略决策在 session 创建时产生
- 结果 (用户是否出门) 在 feedback 提交时才知
- 通过 `session_id` 关联回填

**How to apply**: feedback 提交逻辑中增加 `UPDATE behavior_policy_logs SET went_out = ..., satisfaction = ... WHERE session_id = ?`.

---

## 核心数据模型关系

```
UserBehaviorState (1 per user, mutable)
  │
  ├──read by──▶ BehaviorProbabilityEstimator ──▶ BehaviorProbability
  │                                                    │
  │                                                    ▼
  │                                          PolicyEngine ──▶ PolicyDecision
  │                                                    │
  │                                          InterventionDial
  │                                                    │
  │                                                    ▼
  │                                          InterventionProfile
  │                                                    │
  │                                    ┌───────────────┼───────────────┐
  │                                    ▼               ▼               ▼
  │                              ScoringService   ExpressionPrompt  MotivationPrompt
  │
  └──updated by──▶ BehaviorAggregator (after feedback)
                        │
                        ▼
                  UserBehaviorState (state mutation)

BehaviorPolicyLog (append-only, 1 per session)
  │
  ├──written at──▶ pipeline completion (decision snapshot)
  └──updated at──▶ feedback submission (outcome backfill)
```

## Prompt 模板变更

### 新增: empathy_only_motivation.txt

```
你是一个温暖的陪伴者。

用户当前状态:
{{emotion_analysis}}
{{behavioral_context}}

用户今天很累/很沉重。不要推荐任何行动计划。

你的任务是:
1. 表达理解 (不说教、不分析、不建议)
2. 陪伴感 (让用户感觉被听到)
3. 温和地暗示"没关系" (不强迫)

语气: 温和 · 克制 · 陪伴 · 不油腻
长度: 1-2 句话, 不超过 50 字
```

### 修改: motivation_message.txt (新增变量注入)

```
新增注入变量:
{{intervention_policy}}      // 当前干预策略
{{intervention_strength}}    // 干预强度 0.0-1.0
{{motivation_style}}         // 动机风格

IF motivation_style == "memory_anchored":
  → 强调记忆片段, 用过去成功鼓励
IF motivation_style == "celebratory":
  → 认可进步, 轻度庆祝
IF motivation_style == "gentle_suggestion":
  → 低压力建议, "如果你想的话..."
```
