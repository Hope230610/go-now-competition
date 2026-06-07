# Stage 7 — Validation Rules

> Derived from actual parser, normalize, schema, and prompt constraint implementations.

---

## Valid Output Rules

### Emotion Analysis Output

| Field | Valid Range | Type | Required | Default if Missing |
|---|---|---|---|---|
| `primary_emotion` | Any string | `str` | Yes | `"neutral"` |
| `primary_emotion_label` | Any string | `str` | Yes | `"未知"` |
| `secondary_emotion` | Any string or null | `str \| None` | No | `None` |
| `secondary_emotion_label` | Any string or null | `str \| None` | No | `None` |
| `intensity` | `[0.0, 1.0]` | `float` | Yes* | `0.5` |
| `valence` | `[-1.0, 1.0]` | `float \| None` | No | `None` |
| `arousal` | `[0.0, 1.0]` | `float \| None` | No | `None` |
| `confidence` | `[0.0, 1.0]` | `float` | Yes* | `0.5` |
| `analysis_result` | Any dict | `dict` | No | `{}` |
| `potential_needs` | Dict with `items` + `reasoning` | `dict` | No | `{"items": [], "reasoning": ""}` |
| `_schema_version` | `"v1"` | `str` | Auto | `"v1"` |

*Required by parser; normalize provides defaults if missing.

### Recommendation Output

| Field | Valid Range | Type | Required | Default if Missing |
|---|---|---|---|---|
| `strategy_used` | Any string | `str` | Yes | `"general"` |
| `items` | Non-empty list | `list[dict]` | Yes | `[]` |
| `items[].ranking_position` | Positive integer (1-indexed) | `int` | Auto | Sequential |
| `items[].place_name` | Any string | `str` | No | `"Place N"` |
| `items[].place_type` | Any string | `str` | No | `"unknown"` |
| `items[].reason` | Any string | `str` | Yes | `""` |
| `items[].emotion_match_score` | `[0.0, 1.0]` | `float` | Yes | `0.5` |
| `items[].scenario_fit_score` | `[0.0, 1.0]` | `float` | Yes | `0.5` |
| `items[].confidence` | `[0.0, 1.0]` | `float` | Yes | `0.5` |
| `motivation_message` | Any string | `str` | Yes | `""` |
| `style` | Any string | `str` | No | `"gentle"` |
| `_schema_version` | `"v1"` | `str` | Auto | `"v1"` |

### Motivation Message Output

| Field | Valid Range | Type | Required | Default if Missing |
|---|---|---|---|---|
| `message_text` | Any string | `str` | Yes | `""` |
| `style` | Any string | `str` | No | `"gentle"` |
| `_schema_version` | `"v1"` | `str` | Auto | `"v1"` |

---

## Invalid Output Rules

### Parser-Level Rejections (Raise `AISchemaError`)

| Condition | Error Message | Trigger |
|---|---|---|
| Response is not parseable JSON | `"Invalid JSON in AI response: ..."` | `json.JSONDecodeError` |
| Missing required emotion keys | `"EmotionAnalysis missing required keys: [...]"` | `_validate_keys()` |
| Missing required rec keys | `"Recommendation missing required keys: [...]"` | `_validate_keys()` |
| Empty items list | `"Recommendation must contain at least one item"` | `len(items) == 0` |
| Missing item required keys | `"RecommendationItem[i] missing required keys: [...]"` | Per-item validation |
| Missing motivation key | `"MotivationMessage missing required keys: [...]"` | `_validate_keys()` |

### Normalize-Level Corrections (No Error — Silently Fixed)

| Condition | Correction Applied |
|---|---|
| Float value > max range | Clamped to max (e.g., 1.5 → 1.0) |
| Float value < min range | Clamped to min (e.g., -0.5 → 0.0 for intensity) |
| None for required float | Midpoint default (e.g., None → 0.5) |
| None for optional float | Remains None |
| Non-numeric string for float | Midpoint default (e.g., `"abc"` → 0.5) |
| Non-numeric string for optional float | None |
| String in recommendation items | Wrapped as `{"reason": "string"}` |
| Non-list items | Replaced with `[]` |
| None potential_needs | `{"items": [], "reasoning": ""}` |
| List potential_needs | Converted to `{"items": [...], "reasoning": ""}` |
| String potential_needs | Converted to `{"items": ["string"], "reasoning": ""}` |

---

## AI Hallucination Guard Rules

### Level 1: Prompt Constraints (Prevention)
1. **Explicit output format**: Each prompt specifies exact JSON schema
2. **"You must only output JSON"**: Repeated instruction to output only JSON
3. **No specific venue names**: Prompts instruct "不要推荐过于具体的目的地名称"
4. **Score range guidance**: Prompts specify valid ranges (0.0-1.0, -1.0-1.0)
5. **List item count**: "每个推荐 2-3 个即可，不要太多"

### Level 2: Parser Validation (Detection)
1. **JSON extraction**: Handles markdown code blocks (`\`\`\`json...\`\`\``)
2. **Required key check**: Validates all mandatory fields present
3. **Item count check**: At least 1 recommendation item required
4. **Per-item key check**: Each item must have `reason`, `emotion_match_score`, `scenario_fit_score`, `confidence`

### Level 3: Normalize Correction (Repair)
1. **Float clamping**: Out-of-range values forced to valid range
2. **Type coercion**: String numbers converted to float
3. **Default injection**: Missing fields get safe defaults
4. **Schema versioning**: `_schema_version: "v1"` tagged for forward compatibility

### Level 4: Error Propagation (Fallback)
1. **Parse failure**: `AISchemaError` → 502 response
2. **API failure**: `AIAnalysisError`/`AIRecommendationError` → 502 response
3. **Pipeline failure**: Session status → `failed`, exception re-raised

---

## Schema Validation Rules

### Request Validation (Pydantic)
```python
AnalyzeRequest:
  text: str
    - min_length: 1
    - max_length: 2000
    - Required: True
```

### Response Validation (Pydantic)
```python
EmotionAnalysisResponse:
  intensity: float (ge=0.0, le=1.0)
  confidence: float (ge=0.0, le=1.0)

RecommendationItemResponse:
  ranking_position: int
  reason: str
  emotion_match_score: float
  scenario_fit_score: float
  confidence: float
```

### API-Level Validation
```python
MAX_TEXT_LENGTH = 10000  # Checked before pipeline
# Note: Pydantic schema limits to 2000, but API layer checks 10000
# The Pydantic limit (2000) is the effective constraint
```

---

## Data Integrity Rules

| Rule | Enforcement |
|---|---|
| EmotionSession.user_id FK → User.id | PostgreSQL FK constraint, CASCADE |
| EmotionSnapshot.session_id UQ | DB unique constraint |
| EmotionAnalysis.session_id UQ | DB unique constraint |
| Scenario.session_id UQ | DB unique constraint |
| Recommendation.session_id UQ | DB unique constraint |
| RecommendationItem.recommendation_id FK | PostgreSQL FK constraint, CASCADE |
| MotivationMessage.recommendation_id UQ | DB unique constraint |
| ExplainabilityRecord.recommendation_item_id UQ | DB unique constraint |
| All public_id columns unique | DB unique constraints |
| Score fields in valid range | Normalize layer + Pydantic validators |
| Session status follows state machine | `update_status()` method controls transitions |

---

## Edge Cases

| Edge Case | Handling |
|---|---|
| Empty user input (`""`) | Rejected by Pydantic `min_length=1` |
| User input = 2000 chars | Accepted (max Pydantic limit) |
| User input > 2000 chars | 422 Validation Error |
| User input > 10000 chars | 422 (Pydantic catches first) |
| LLM returns empty response | `AISchemaError` (JSON parse failure) |
| LLM returns markdown only (no JSON) | `AISchemaError` |
| LLM returns nested JSON blocks | `_extract_json` uses first match |
| All scores = 0.0 | Valid (normalized, not rejected) |
| All scores = 1.0 | Valid (normalized, not rejected) |
| Unknown emotion label | Passed through (no validation against taxonomy) |
| Extremely long motivation message | No length validation at normalize level |
| Concurrent requests for same user | Supported (separate sessions) |
| DB connection pool exhaustion | `max_overflow=10` limits; new requests queue |
