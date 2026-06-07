## Capability: llm-intent-parsing

LLM 驱动的用户意图解析，从自然语言中提取结构化意图。

### Behavior

**输入**：用户自然语言文本（如"今天很烦，想吃点好的，但不想排队，3小时以内"）

**输出**：`ParsedIntent` Pydantic 模型

```python
class ParsedIntent(BaseModel):
    primary_goal: str        # "放松" / "释放压力" / "探索" / "社交"
    mood: str                # "stress" / "fatigue" / "boredom" / "happy" 等
    duration_minutes: int    # 时间预算，默认 120
    travel_radius_km: float  # 出行半径，默认 3.0
    food_required: bool      # 是否需要餐饮
    queue_tolerance: str     # "none" / "low" / "moderate"
    walking_preference: str  # "minimal" / "moderate" / "active"
    budget_level: str        # "low" / "medium" / "high"
    companions: str          # "solo" / "couple" / "friends" / "family"
    must_have: list[str]     # 必须包含的元素 ["咖啡", "自然环境"]
    avoid: list[str]         # 必须避免的元素 ["人多", "嘈杂"]
```

**方法**：`to_constraint_set() -> ConstraintSet` — 映射回现有 ConstraintSet，保持向后兼容

**LLM 调用**：
- Prompt：`backend/app/prompts/intent_parsing.txt`
- 使用 `GeminiClient.generate_raw()` + `ai/parser.py` 的 `_extract_json()`
- Temperature: 0.3（低温度保证结构化输出稳定）

**降级策略**：
- LLM 超时/失败 → 调用现有 `constraint_extractor.extract_constraints()` + 填充默认 ParsedIntent
- LLM 输出 JSON 解析失败 → 同上
- 日志标记 `fallback_to_rules=true`

### Invariants

- `parsed_intent.to_constraint_set()` 的输出必须符合 ConstraintSet schema（ge/le 约束）
- `duration_minutes` 必须在 [30, 480] 范围
- `queue_tolerance` 必须是 QueueTolerance 枚举值之一
- `mood` 必须映射到已知的 16 个情绪标签或 FALLBACK

### Test Scenarios

1. **显式约束**："今天有点烦，想出去走走，2小时" → mood=stress, duration_minutes=120
2. **隐式意图**："加班好累" → mood=fatigue, primary_goal=放松, walking_preference=minimal
3. **复合约束**："想吃点好的，不想排队，3小时以内" → food_required=true, queue_tolerance=none, duration_minutes=180
4. **社交信号**："和朋友周末出去" → companions=friends
5. **降级**：LLM 超时 → 返回默认 ParsedIntent + ConstraintSet，日志标记 fallback
