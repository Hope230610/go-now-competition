## Why

Runtime Core 的 Emotional Regression Suite (50 Case) 暴露了一个结构性缺口：**Intent Layer 已成功接入 Runtime，但没有进入 Policy Decision Layer。**

`select_policy()` 有 8 个参数，没有一个是 `action_intent`。用户说"不想出门"，activated 用户仍然收到 `direct_suggestion` (info_density=3)。这直接违背 Go Now 的核心价值——被理解感。

Intent 当前只在 `calibrate()` 中以一个二值 flag (`recommendation_required`) 参与决策，仅影响 info_density 下限。Policy 选择（empathy_only / gentle_push / direct_suggestion）完全由 Behavior State + p_go_out 决定，Intent 被检测了但没有被尊重。

## What Changes

- **新增 `IntentSignal` schema**：从二值 (GO_OUT/STAY/UNKNOWN) 升级为带 confidence + ambivalence 的结构化信号
- **新增 `apply_intent_modifier()` 函数**：在 `select_policy()` 之后、`calibrate()` 之前插入，采用 Dampen 策略
- **增强 Intent Detector**：支持弱信号检测和矛盾态识别，输出 IntentSignal 而非 ActionIntent
- **Intent 参与 Policy 决策**：STAY + aggressive policy → 降级；GO_OUT + frozen → 升级
- **更新 Regression Suite**：覆盖 intent modifier 的新规则

不修改：现有 `select_policy()` 签名、`calibrate()` 签名、Behavior State 计算逻辑、Governance 层。

## Capabilities

### New Capabilities
- `intent-aware-policy`: Intent modifier 层——将 IntentSignal 作为 Policy 决策的一级因子，定义 Dampen 规则、置信度衰减、矛盾态处理

### Modified Capabilities
- `action-intent-detection`: 从二值输出升级为 IntentSignal (confidence + ambivalence)，新增弱信号和矛盾态模式
- `adaptive-intervention`: calibrate() 接收增强后的 policy decision，需验证 intent modifier 输出与 adaptive dial 的兼容性

## Impact

**代码变更**：
- `app/schemas/action_intent.py` — 新增 IntentSignal dataclass
- `app/services/behavior/intent_detector.py` — 增强检测逻辑，输出 confidence
- `app/services/behavior/policy_engine.py` — 新增 apply_intent_modifier()
- `app/spec/runtime/ai_pipeline.py` — 在 Step 2.1 和 2.2 之间插入 modifier 调用
- `tests/e2e/test_emotional_regression.py` — 新增 intent modifier 测试用例

**API 无变更**：Intent modifier 是内部管道逻辑，不影响外部 API 响应格式。

**Governance Impact**：Intent modifier 输出的 policy decision 会进入 BehaviorPolicyLog，需要在 governance audit 中记录 intent 贡献度，确保可审计。
