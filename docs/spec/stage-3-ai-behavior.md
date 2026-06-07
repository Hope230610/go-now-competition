# Stage 3 — AI Behavior Spec

> Extracted from actual prompt templates, parser logic, normalize logic, and client behavior.

---

## AI Architecture: Rules + LLM Hybrid

| Step | Strategy | Implementation |
|---|---|---|
| Emotion Tagging | **LLM** (prompt-driven) | `emotion_analysis.txt` → Gemini API |
| Scenario Classification | **Rule-based** (pure function) | `build_scenario()` — time + emotion → rules |
| Place Recommendation | **LLM** (prompt-driven) | `recommendation_generation.txt` → Gemini API |
| Motivation Message | **LLM** (prompt-driven) | `motivation_message.txt` → Gemini API |

---

## Prompt Strategy

### P1: Emotion Analysis Prompt

**File**: `app/prompts/emotion_analysis.txt`
**Role**: "温暖、克制、有陪伴感的情绪分析助手"
**Input**: `{{user_input}}` (raw user text, 1-2000 chars)
**Output format**: Strict JSON

**System rules:**
1. 温和、不评判
2. 不说教、不鸡汤
3. 不过度心理咨询化
4. 真正理解用户在表达什么

**Analysis guidelines:**
1. 直接情绪表达（"累"、"烦"、"开心"）
2. 隐含情绪（"不想回家" 可能暗示回避、孤独）
3. 身体状态对情绪的影响
4. 社交需求暗示
5. 时间和场景线索

**Output schema:**
```json
{
  "primary_emotion": "string (english label: lonely|tired|anxious|bored|frustrated|sad|restless|overwhelmed|neutral)",
  "primary_emotion_label": "string (chinese name)",
  "secondary_emotion": "string|null",
  "secondary_emotion_label": "string|null",
  "intensity": "float [0.0, 1.0]",
  "valence": "float [-1.0, 1.0]",
  "arousal": "float [0.0, 1.0]",
  "confidence": "float [0.0, 1.0]",
  "potential_needs": {
    "items": ["string"],
    "reasoning": "string"
  }
}
```

### P2: Recommendation Generation Prompt

**File**: `app/prompts/recommendation_generation.txt`
**Role**: "温暖、克制的推荐助手"
**Input**: `{{emotion_analysis}}` (JSON), `{{scenario}}` (JSON)
**Output format**: Strict JSON

**System rules:**
1. 推荐理由要真实、有温度，不要套话
2. 不要给用户压力，不要说"你应该..."
3. 用"也许可以..."、"如果愿意的话..."这样低压力的表达
4. 不要推荐过于具体的目的地名称，推荐地点类型即可
5. 每个推荐 2-3 个即可，不要太多

**Strategy-emotion mapping:**
| Emotion | Strategy | Description |
|---|---|---|
| tired/exhausted | `emotional_comfort` | 能放松、不需要太多精力 |
| anxious/stressed/overwhelmed | `energy_match` | 能转移注意力或释放压力 |
| lonely/sad | `social_connection` | 有人但不强迫社交 |
| bored/restless | `solo_explore` | 能探索、发现新事物 |
| frustrated/angry | `emotional_comfort` | 能冷静或宣泄 |

**Output schema:**
```json
{
  "strategy_used": "string (emotional_comfort|energy_match|social_connection|solo_explore)",
  "items": [
    {
      "place_name": "string (e.g. 一家安静的咖啡馆)",
      "place_type": "string (cafe|park|bookstore|gym|cinema|restaurant)",
      "reason": "string (warm, non-preachy explanation)",
      "emotion_match_score": "float [0.0, 1.0]",
      "scenario_fit_score": "float [0.0, 1.0]",
      "confidence": "float [0.0, 1.0]"
    }
  ],
  "motivation_message": "string (embedded in recommendation, may be overridden by separate call)",
  "style": "string (default: gentle)"
}
```

### P3: Motivation Message Prompt

**File**: `app/prompts/motivation_message.txt`
**Role**: "温暖、克制、有陪伴感的朋友"
**Input**: `{{emotion_analysis}}` (JSON), `{{scenario}}` (JSON), `{{recommendations}}` (JSON)
**Output format**: Strict JSON

**Tone requirements (极其重要):**
1. 温和、像朋友随口说的一句话
2. 克制，不要长篇大论
3. 有陪伴感，让用户感觉被理解
4. 不油腻、不说教、不鸡汤
5. 不强迫行动（不要用"快去"、"你应该"、"一定要"）
6. 不心理咨询化（不要用"建议你"、"可以尝试"）
7. 最好有一点点轻松感

**Good examples:**
- "外面空气还不错，出去走走吧。"
- "累了就别回家了，找个地方坐坐。"
- "有时候换个环境，心情会不一样。"
- "不着急，先出去透透气。"

**Bad examples (explicit anti-patterns):**
- "我建议你去公园散步，这对你的身心健康有益。" ← 太说教
- "你一定可以的！加油！" ← 太鸡汤
- "根据分析，你现在需要户外活动来缓解压力。" ← 太心理咨询
- "快出门吧！不要再犹豫了！" ← 太强迫

**Output schema:**
```json
{
  "message": "string (15-30字，简短自然)",
  "style": "gentle"
}
```

---

## LLM Input/Output Schema

### Input Pipeline
```
Prompt Template (.txt file)
  → String replacement: {{variable}} → JSON-serialized data
  → Complete prompt string
  → GeminiClient._generate(prompt) → raw text response
```

### Output Pipeline
```
Raw LLM text response
  → _extract_json(): Strip markdown ```json blocks → json.loads()
  → _validate_keys(): Check required keys present
  → parse_*(): Type coercion (float(), str(), etc.)
  → normalize_*(): Clamp ranges, apply defaults, tag _schema_version
  → Enrich: Add latency_ms, model_version
  → Return dict
```

---

## Anti-Hallucination Constraints

### Parser Layer (`parser.py`)

| Rule | Implementation | Error on Violation |
|---|---|---|
| Output must be valid JSON | `_extract_json()` → `json.loads()` | `AISchemaError("Invalid JSON in AI response")` |
| JSON may be in markdown code blocks | Regex `\`\`\`json?...\`\`\`` extraction | Falls through to raw parse |
| Required keys must exist | `_validate_keys(data, required, context)` | `AISchemaError("missing required keys: [...]")` |
| At least 1 recommendation item | `len(items) > 0` check | `AISchemaError("must contain at least one item")` |
| Each item must have required keys | Per-item `_validate_keys()` | `AISchemaError("RecommendationItem[i] missing...")` |

**Required keys per parser:**

| Parser | Required Keys |
|---|---|
| `parse_emotion_analysis` | `primary_emotion`, `primary_emotion_label`, `intensity`, `confidence` |
| `parse_recommendation` | `strategy_used`, `items`, `motivation_message` + per item: `reason`, `emotion_match_score`, `scenario_fit_score`, `confidence` |
| `parse_motivation_message` | `message` |

### Normalize Layer (`normalize.py`)

| Rule | Implementation |
|---|---|
| Floats must be in valid range | `_clamp_float(value, min, max)` — clamps out-of-range to boundary |
| Invalid types get defaults | `_clamp_float` returns midpoint on TypeError/ValueError |
| None-required-float returns midpoint | e.g., missing intensity → 0.5 |
| None-optional-float returns None | e.g., missing valence → None |
| String type coercion | `str()` applied to all string fields |
| Missing optional fields default gracefully | Each field has explicit `data.get("field", default)` |
| potential_needs normalizer | Handles list, dict, string, and None inputs |
| Schema version tag | `_schema_version: "v1"` appended to all outputs |

---

## Emotional Tone Policy

### System Personality (Across All Prompts)
- **Tone**: 温和 (gentle), 克制 (restrained), 有陪伴感 (companionable)
- **NEVER**: 油腻 (cheesy), 说教 (preachy), 鸡汤 (motivational poster), 心理咨询化 (therapeutic)
- **Language**: Chinese (zh-CN)
- **Perspective**: Friend, not therapist

### Per-Prompt Personality
| Prompt | Persona | Key Behavior |
|---|---|---|
| Emotion Analysis | 温暖、克制、有陪伴感的情绪分析助手 | Analyze without judging; understand subtext |
| Recommendation | 温暖、克制的推荐助手 | Suggest with low pressure; "也许可以..." |
| Motivation | 温暖、克制、有陪伴感的朋友 | One short sentence; like a friend passing by |

---

## Recommendation Reasoning Format

Each recommendation item must include:

```json
{
  "place_name": "Generic place type (NOT specific venue name)",
  "place_type": "Standardized code (cafe|park|bookstore|gym|cinema|restaurant)",
  "reason": "Emotion-specific reasoning — WHY this place for THIS emotion",
  "emotion_match_score": "How well the place matches the detected emotion",
  "scenario_fit_score": "How well the place fits the current time/context",
  "confidence": "Overall confidence in this recommendation"
}
```

### Scoring Guidelines (Inferred from prompt + normalize)
- All scores: [0.0, 1.0]
- `emotion_match_score`: Primary signal — how the place addresses the emotion
- `scenario_fit_score`: Secondary signal — time/weather/social context fit
- `confidence`: Meta-score — how sure the AI is about this recommendation
- Out-of-range values clamped by normalize layer

---

## Retry and Resilience

| Behavior | Configuration |
|---|---|
| Retry on `TimeoutError`, `ConnectionError` | 3 attempts max |
| Backoff | Exponential: 1s min, 10s max, multiplier=1 |
| Logging before retry | `before_sleep_log(logger, "WARNING")` |
| Non-retryable errors | `AISchemaError`, `AIAnalysisError`, `AIRecommendationError` — fail immediately |
| Timeout | `AI_TIMEOUT_SECONDS = 30.0` (configurable) |

---

## Trace Recording

Each AI step records:
```
session_id, trace_id, step_type,
input_payload (what was sent to LLM),
output_payload (what was returned + parsed),
latency_ms, model_name, model_version,
token_usage_* (nullable — not yet captured from Gemini),
finish_reason (nullable),
is_success, error_detail
```

**Step types**: `emotion_analysis`, `recommendation_generation`, `motivation_generation`
