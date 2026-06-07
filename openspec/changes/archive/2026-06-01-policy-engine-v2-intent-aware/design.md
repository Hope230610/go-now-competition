## Context

Go Now Runtime Core 采用四层纯逻辑管道：

```
Intent Detector → Probability Estimator → Policy Engine → Intervention Dial
```

当前架构中，`select_policy()` 仅消费 Behavior 信号 (state + p_go_out + momentum + trajectory)，不消费 Intent 信号。Intent 仅在 `calibrate()` 中以 `recommendation_required` 二值 flag 参与，仅影响 info_density 下限。

Emotional Regression Suite (50 Case) 验证发现：activated 用户说"不想出门"仍收到 `direct_suggestion` (info_density=3)。这不是 bug，是架构缺口——Intent 被检测了但没有被尊重。

核心约束：Architecture is FROZEN until Ignition (L4)。本次变更不修改现有函数签名，仅在现有管道中插入新层。

## Goals / Non-Goals

**Goals:**
- Intent 成为 Policy 决策的一级因子（与 Behavior 平级）
- 采用 Dampen 策略：Intent 衰减/增强 Policy 强度，而非覆盖
- 支持 Intent 置信度：强信号主导、弱信号让步、矛盾态安全降级
- 保持纯函数特性：无副作用、无 LLM、< 1ms

**Non-Goals:**
- 不推翻现有 `select_policy()` 逻辑（保持 Behavior 驱动的核心）
- 不引入 LLM 到 Intent 检测（保持规则化）
- 不修改 `calibrate()` 签名或 Intervention Dial 逻辑
- 不做 Intent Learning / Personalization（V3+）
- 不做多轮对话意图跟踪

## Decisions

### Decision 1: 插入位置——Post-Policy, Pre-Dial

**选择**: 在 `select_policy()` 之后、`calibrate()` 之前插入 `apply_intent_modifier()`

**替代方案**:
- A) Pre-Filter: Intent 调整 p_go_out 输入 → 混淆两个信号源，难以调试
- B) 修改 select_policy() 签名 → 违反 Architecture FROZEN 约束
- C) Post-Override (在 calibrate 之后) → Dial 已经做了 weight 调整，再覆盖会冲突

**理由**: Post-Policy 插入保持 `select_policy()` 纯净，Intent modifier 是独立的纯函数层，可测试、可审计、可回退。

### Decision 2: Dampen 策略——衰减而非覆盖

**选择**: Intent modifier 采用 policy 降级/升级，不直接设置 empathy_only 或 direct_suggestion

**规则矩阵**:

| Intent | Behavior State | 原始 Policy | Modifier 结果 |
|--------|---------------|-------------|--------------|
| STAY (confident) | activated | direct_suggestion | → neutral_suggestion |
| STAY (confident) | activated | adventure_prompt | → neutral_suggestion |
| STAY (confident) | resistant | memory_reinforce | 保持（一致） |
| STAY (confident) | resistant | neutral_suggestion | 保持（一致） |
| STAY (weak) | any | any | 保持（behavior 主导） |
| GO_OUT (confident) | frozen | empathy_only | → gentle_push |
| GO_OUT (confident) | frozen | gentle_push | 保持（已是低压） |
| GO_OUT (confident) | recovering | milestone_acknowledge | 保持（庆祝+支持） |
| GO_OUT (weak) | frozen | empathy_only | 保持（safety 优先） |
| UNKNOWN | any | any | 保持（无信号不干预） |
| ambivalent | any | any | → gentle_push（安全选择） |

**理由**: Dampen 尊重两个信号源的独立性。Intent 是 WANT，Behavior 是 CAN。当 WANT 说"不要"时，CAN 不应该强行推；当 WANT 说"要"但 CAN 说"困难"时，用 gentle_push 平衡。

### Decision 3: IntentSignal 从二值升级为连续信号

**选择**: 新增 `IntentSignal` dataclass，包含 confidence 和 ambivalence

```python
@dataclass
class IntentSignal:
    intent_type: ActionIntentType  # GO_OUT / STAY / UNKNOWN
    confidence: float   # 0.0-1.0, 检测确信度
    ambivalence: float  # 0.0-1.0, 矛盾程度
    matched_patterns: list[str]  # 匹配到的模式
```

**confidence 计算**:
- 强模式 (不想出门, 想出去) → confidence = 0.95
- 弱模式 (有点不太想动, 好像不太想) → confidence = 0.55
- 多个冲突模式匹配 → ambivalence = 0.8+

**替代方案**: 保持二值 + 阈值 → 无法区分"今天绝对不想出门"和"好像不太想动"

**理由**: Go Now 的核心用户是"想出去但起不来"的矛盾态。二值检测无法捕捉这种 nuance。

### Decision 4: 矛盾态处理——gentle_push 作为安全选择

**选择**: 当 ambivalence > 0.6 时，强制使用 `gentle_push`

**理由**: 矛盾态用户既有行动意愿又有阻力。gentle_push 是唯一同时提供共情 (empathy=0.7) 和轻推 (action=0.3) 的策略，不强迫也不放任。

## Risks / Trade-offs

**[Risk] Intent modifier 可能与 AdaptivePolicyEngine 冲突**
→ Mitigation: modifier 在 select_policy 之后执行，AdaptivePolicyEngine 在 select_policy 内部。两者作用于不同阶段，不冲突。如果 adaptive 调整后的 policy 仍被 intent modifier 降级，这是预期行为（Intent 优先级高于 preference signals）。

**[Risk] Confidence 计算不准确导致误判**
→ Mitigation: 采用保守策略——低 confidence 时 behavior 主导。只有 confidence > 0.7 的强信号才触发 modifier。误判的最坏结果是多给一个 gentle_push，不会造成伤害。

**[Risk] Architecture FROZEN 约束**
→ Mitigation: 本次变更不修改任何现有函数签名。`apply_intent_modifier()` 是新增纯函数。Pipeline 调用点新增一行代码。所有现有测试不受影响。

**[Trade-off] 增加管道复杂度**
→ 当前管道有 4 层，新增 modifier 后变为 5 层。但 modifier 是可选的——UNKNOWN intent 时完全透传，不影响现有行为。
