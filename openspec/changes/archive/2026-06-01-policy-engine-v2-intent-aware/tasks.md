## 1. IntentSignal Schema

- [x] 1.1 新增 `IntentSignal` dataclass 到 `app/schemas/action_intent.py`：intent_type (ActionIntentType), confidence (float 0-1), ambivalence (float 0-1), matched_patterns (list[str])。Governance: 无直接影响，纯数据结构。

- [x] 1.2 更新 `detect_action_intent()` 返回 `IntentSignal` 替代 `ActionIntent`，保持 ActionIntentType enum 不变。Governance: 无，输出格式向后兼容。

## 2. Enhanced Intent Detector

- [x] 2.1 新增弱信号模式到 `_GO_OUT_PATTERNS` 和 `_STAY_PATTERNS`：hedged 语言（好像想、有点想、可能想）赋予 confidence=0.55。Governance: 无，纯规则扩展。

- [x] 2.2 实现矛盾态检测：当 GO_OUT 和 STAY 模式同时匹配时，设置 ambivalence >= 0.8，intent_type=STAY（negation 优先）。Governance: 无。

- [x] 2.3 新增不确定性模式（不知道要不要、有点矛盾、纠结）→ UNKNOWN + ambivalence >= 0.6。Governance: 无。

## 3. Intent Modifier

- [x] 3.1 新增 `apply_intent_modifier(policy: PolicyDecision, intent: IntentSignal) -> PolicyDecision` 纯函数到 `app/services/behavior/intent_modifier.py`。Governance: 无副作用，纯函数。

- [x] 3.2 实现 Dampen 规则：STAY (conf>=0.7) + aggressive policy → neutral_suggestion；GO_OUT (conf>=0.7) + empathy_only → gentle_push；ambivalence >= 0.6 → gentle_push。Governance: modifier reasoning 追加到 PolicyDecision.reasoning，policy_source 设为 "intent_modifier"，确保可审计。

- [x] 3.3 实现弱信号透传：confidence < 0.5 时不修改 policy。Governance: 无。

- [x] 3.4 实现 reasoning 追加：保留原始 select_policy() reasoning，追加 modifier reasoning。Governance: reasoning 链进入 BehaviorPolicyLog，支持事后审计。

## 4. Pipeline Integration

- [x] 4.1 在 `ai_pipeline.py` Step 2.1 和 Step 2.2 之间插入 `apply_intent_modifier()` 调用，传入 context.policy_decision 和 context.action_intent (as IntentSignal)。Governance: pipeline 行为变更，需在 governance audit 中记录 intent 贡献度。

- [x] 4.2 添加 try/except 包裹 modifier 调用：异常时使用原始 PolicyDecision 并记录 fallback。Governance: fallback 记录到 context.fallback_used["intent_modifier"]。

## 5. Backward Compatibility

- [x] 5.1 确保所有现有引用 `detect_action_intent()` 的代码兼容 IntentSignal（通过 IntentSignal.intent_type 访问 ActionIntentType）。Governance: 无。

- [x] 5.2 更新 `ai_pipeline.py` 中 `recommendation_required` 赋值：从 `action_intent.intent_type == GO_OUT` 改为 `intent_signal.intent_type == GO_OUT`。Governance: 无，逻辑不变。

## 6. Tests

- [x] 6.1 新增 `test_intent_modifier.py`：覆盖所有 Dampen 规则（8 个 scenario），纯函数测试，无 DB/HTTP。Governance: 测试覆盖 modifier reasoning 审计链。

- [x] 6.2 新增 `test_intent_signal.py`：覆盖 IntentSignal 输出（强信号、弱信号、矛盾态、UNKNOWN）。Governance: 无。

- [x] 6.3 更新 `test_emotional_regression.py`：新增 intent modifier 验证维度，更新 activated+STAY cases 验证 policy 降级。Governance: regression suite 扩展确保 modifier 不引入回归。

- [x] 6.4 运行全量测试确认无回归：`pytest tests/e2e/test_emotional_regression.py -v`。Governance: 全量通过作为 archive 前置条件。
