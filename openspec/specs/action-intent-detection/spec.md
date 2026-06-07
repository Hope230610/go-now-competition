# action-intent-detection

## Overview

从用户输入文本中检测行动意图，输出 `IntentSignal` 结构化信号。采用纯规则匹配，零 LLM 调用。

V1 输出 ActionIntent (二值)。V2 输出 IntentSignal (confidence + ambivalence)。
detect_action_intent() 保留为向后兼容包装器。

## Interface

### Input
- `user_input: str` — 用户原始输入文本

### Output (V2)
- `IntentSignal(intent_type: ActionIntentType, confidence: float, ambivalence: float, matched_patterns: list[str])`

### Output (V1 backward compat)
- `ActionIntent(detected: bool, intent_type: ActionIntentType, matched_pattern: str | None)`

## Detection Logic

1. 执行 Ambivalence patterns（矛盾态优先）
2. 执行 Weak STAY patterns（弱信号，confidence=0.55）
3. 执行 Weak GO_OUT patterns（弱信号，confidence=0.55）
4. 执行 Strong STAY patterns（强信号，confidence=0.95，含 negation filter）
5. 执行 Strong GO_OUT patterns（强信号，confidence=0.95）
6. 无匹配返回 UNKNOWN (confidence=0.0)

## Patterns

### Strong STAY Patterns (confidence = 0.95)
```
不想出去, 不想出门, 哪也不想去, 哪都不想去,
想躺着, 不想动, 想待着, 想回家, 就想.*待着
```

### Weak STAY Patterns (confidence = 0.55)
```
有点不太想动, 好像不太想出去, 大概不想出门,
不太想动, 似乎不想出门, 可能不想出去
```

### Strong GO_OUT Patterns (confidence = 0.95)
```
想出去, 想走走, 想透气, 出去透透气,
想出门, 出去转转, 出去逛逛, 想拍照,
想散心, 想换个地方, 想.*走一走,
想去.*看看, 想溜达
```

### Weak GO_OUT Patterns (confidence = 0.55)
```
好像想出去, 有点想走走, 可能想出门,
似乎想出去, 大概想走走, 或许想出门,
好像想走走, 好像想出门, 好像想透气
```

### Ambivalence Patterns (ambivalence = 0.8)
```
不知道要不要, 有点矛盾, 纠结,
想出去.*不想动, 又想.*又不想, 想走.*又懒得
```

## Negation Filter

当 STAY 和 GO_OUT 强模式同时匹配时，检查 GO_OUT 匹配是否被否定词（不/没）前缀。如果是，清除 GO_OUT 匹配，仅保留 STAY。

例如："不想出门" 匹配 STAY "不想出门" 和 GO_OUT "想出门"，但 "想出门" 被 "不" 前缀否定 → 仅返回 STAY。

## Constraints

- 禁止 LLM 调用
- 禁止 Embedding / 向量匹配
- 延迟 < 1ms
- detect_action_intent() 向后兼容，返回 ActionIntent

## Test Cases

| Input | Expected | Confidence | Ambivalence |
|-------|----------|------------|-------------|
| "想出去透透气" | GO_OUT | 0.95 | 0.0 |
| "不想出门" | STAY | 0.95 | 0.0 |
| "不想出去走走" | STAY | 0.95 | 0.0 |
| "好像想出去" | GO_OUT | 0.55 | 0.0 |
| "有点不太想动" | STAY | 0.55 | 0.0 |
| "不知道要不要出去" | UNKNOWN | 0.0 | 0.8 |
| "有点矛盾" | UNKNOWN | 0.0 | 0.8 |
| "今天有点烦" | UNKNOWN | 0.0 | 0.0 |
| "" | UNKNOWN | 0.0 | 0.0 |
