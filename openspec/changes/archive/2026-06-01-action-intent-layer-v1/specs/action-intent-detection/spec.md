# action-intent-detection

## Overview

从用户输入文本中检测行动意图（GO_OUT / STAY / UNKNOWN），采用纯规则匹配，零 LLM 调用。

## Interface

### Input
- `user_input: str` — 用户原始输入文本

### Output
- `ActionIntent(detected: bool, intent_type: ActionIntentType, matched_pattern: str | None)`

### Detection Logic
1. 执行 STAY patterns（negative 优先）
2. 执行 GO_OUT patterns
3. 无匹配返回 UNKNOWN

## Patterns

### STAY_PATTERNS
```
不想出去, 不想出门, 哪也不想去, 哪都不想去,
想躺着, 不想动, 想待着, 想回家, 就想.*待着
```

### GO_OUT_PATTERNS
```
想出去, 想走走, 想透气, 出去透透气,
想出门, 出去转转, 出去逛逛, 想拍照,
想散心, 想换个地方, 想.*走一走,
想去.*看看, 想溜达
```

## Constraints

- 禁止 LLM 调用
- 禁止 Embedding / 向量匹配
- 匹配即返回（first match wins）
- 延迟 < 1ms
- Confidence 固定为 1.0

## Non Goals

- Intent Strength（V2+）
- Intent Learning / Personalization（V2+）
- Social / Explore / Return Home intent types（V2+）

## Test Cases

| Input | Expected | Pattern |
|-------|----------|---------|
| "想出去透透气" | GO_OUT | 想出去 |
| "想走走" | GO_OUT | 想走走 |
| "想拍照" | GO_OUT | 想拍照 |
| "想换个地方待着" | GO_OUT | 想换个地方 |
| "不想出去走走" | STAY | 不想出去 |
| "不想出门" | STAY | 不想出门 |
| "今天有点烦" | UNKNOWN | — |
| "好无聊" | UNKNOWN | — |
| "有点累" | UNKNOWN | — |
| "" | UNKNOWN | — |
