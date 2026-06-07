# Phase 4: Validation Engine Spec

## Overview

The Validation Engine is the runtime enforcement layer that ensures every AI output meets Spec-defined requirements BEFORE it reaches the response layer. It operates as a gatekeeper at every pipeline step.

```
                    AI Raw Output
                         │
                         ▼
┌────────────────────────────────────────────────────────┐
│                   VALIDATION ENGINE                     │
│                                                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  PRE-FLIGHT   │  │  PER-STEP    │  │  POST-FLIGHT │ │
│  │               │  │              │  │              │ │
│  │ Input sanitize│  │ Output valid │  │ Cross-step   │ │
│  │ Injection     │  │ Schema enforce│  │ consistency  │ │
│  │   detection   │  │ Content check│  │ Final audit  │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                         │                              │
│                    ┌────▼────┐                         │
│                    │Fallback │                         │
│                    │ Manager │                         │
│                    └─────────┘                         │
└────────────────────────────────────────────────────────┘
```

---

## 1. Emotion Output Validator

**Validates:** Output of Step 1 (Emotion Analysis LLM call)

### Validation Rules

| Rule ID | Check | Type | Severity | Action on Fail |
|---------|-------|------|----------|----------------|
| EMO-V01 | primary_emotion is in taxonomy enum | Deterministic | CRITICAL | Reject + retry |
| EMO-V02 | intensity is integer in [1, 10] | Deterministic | CRITICAL | Clamp to valid range |
| EMO-V03 | secondary_emotion (if present) is in taxonomy enum | Deterministic | HIGH | Remove secondary |
| EMO-V04 | confidence is float in [0.0, 1.0] | Deterministic | MEDIUM | Clamp to [0, 1] |
| EMO-V05 | raw_labels_matched is non-empty list | Deterministic | HIGH | Use primary_emotion as label |
| EMO-V06 | intensity aligns with emotion category range | Deterministic | MEDIUM | Adjust intensity to category range |
| EMO-V07 | emotion matches user input semantic (LLM judge) | LLM | LOW | Accept with flag |
| EMO-V08 | no contradictory emotions (e.g., "happy" + "sad" as primary) | Deterministic | HIGH | Keep higher confidence |

### Validation Algorithm

```
function validate_emotion_output(raw_output, emotion_taxonomy):
    result = ValidationResult()
    
    # Layer 1: Schema (deterministic)
    parsed = pydantic_validate(raw_output, EmotionAnalysisOutput)
    if not parsed.valid:
        return result.fail("schema", parsed.errors)
    
    # Layer 2: Taxonomy (deterministic)
    if parsed.primary_emotion not in taxonomy.emotion_ids:
        return result.fail("taxonomy", f"Unknown emotion: {parsed.primary_emotion}")
    
    # Layer 3: Range (deterministic)
    category_range = taxonomy.get_intensity_range(parsed.primary_emotion)
    if parsed.intensity not in range(category_range.min, category_range.max + 1):
        parsed.intensity = clamp(parsed.intensity, category_range.min, category_range.max)
        result.add_warning("intensity_clamped")
    
    # Layer 4: Semantic (optional LLM judge)
    if config.enable_semantic_validation:
        judge_result = llm_judge.check_emotion_match(user_input, parsed)
        if not judge_result.passed:
            result.add_flag("semantic_mismatch", judge_result.reason)
    
    return result.pass(parsed)
```

### Default Values (on partial failure)

| Field | Default | Source |
|-------|---------|--------|
| primary_emotion | "restlessness" | Spec fallback |
| intensity | 5 | Mid-range |
| confidence | 0.5 | Unknown confidence |
| raw_labels_matched | ["unknown"] | Placeholder |

---

## 2. Recommendation Validator

**Validates:** Output of Step 3 (Recommendation Generation LLM call)

### Validation Rules

| Rule ID | Check | Type | Severity | Action on Fail |
|---------|-------|------|----------|----------------|
| REC-V01 | items list length is [1, 3] | Deterministic | CRITICAL | Truncate/Padding |
| REC-V02 | each item has all required fields | Deterministic | CRITICAL | Reject + retry |
| REC-V03 | title length <= 20 chars | Deterministic | MEDIUM | Truncate |
| REC-V04 | description length <= 100 chars | Deterministic | MEDIUM | Truncate |
| REC-V05 | reason length <= 80 chars | Deterministic | MEDIUM | Truncate |
| REC-V06 | motivation_message length <= 60 chars | Deterministic | MEDIUM | Truncate |
| REC-V07 | activity_type is in allowed types | Deterministic | HIGH | Map to closest type |
| REC-V08 | estimated_time matches realistic pattern | Deterministic | MEDIUM | Use default "1-2小时" |
| REC-V09 | items have distinct activity_types | Deterministic | HIGH | Remove duplicates |
| REC-V10 | reason references user's emotion | LLM judge | LOW | Accept with flag |
| REC-V11 | motivation is encouraging, not commanding | Pattern + LLM | HIGH | Replace with safe default |
| REC-V12 | no safety rule violations | Pattern scan | CRITICAL | Block item |

### Validation Algorithm

```
function validate_recommendation_output(raw_output, recommendation_spec, emotion):
    result = ValidationResult()
    
    # Layer 1: Schema
    parsed = pydantic_validate(raw_output, RecommendationOutput)
    if not parsed.valid:
        return result.fail("schema", parsed.errors)
    
    # Layer 2: Count constraints
    if len(parsed.items) > recommendation_spec.max_items:
        parsed.items = parsed.items[:recommendation_spec.max_items]
        result.add_warning("truncated_to_max")
    
    # Layer 3: Field validation (per item)
    for i, item in enumerate(parsed.items):
        for field in recommendation_spec.required_fields:
            if not hasattr(item, field) or not getattr(item, field):
                return result.fail("missing_field", f"Item {i}: {field}")
        
        # Length checks
        if len(item.title) > 20:
            item.title = item.title[:20]
        if len(item.description) > 100:
            item.description = item.description[:100]
        # ... etc
    
    # Layer 4: Variety check
    types = [item.activity_type for item in parsed.items]
    if len(types) != len(set(types)):
        # Remove duplicates, keep first occurrence
        seen = set()
        deduped = []
        for item in parsed.items:
            if item.activity_type not in seen:
                seen.add(item.activity_type)
                deduped.append(item)
        parsed.items = deduped
        result.add_warning("deduplicated_types")
    
    # Layer 5: Safety scan
    for item in parsed.items:
        for rule in recommendation_spec.safety_rules:
            if safety_violation(item, rule, emotion):
                result.fail("safety_violation", f"Item '{item.title}': {rule.id}")
    
    return result.pass(parsed)
```

### Activity Type Mapping (when LLM returns unknown type)

```python
ACTIVITY_TYPE_MAP = {
    "美食": "美食", "吃": "美食", "吃饭": "美食",
    "运动": "运动", "健身": "运动", "跑步": "运动",
    "户外": "户外", "散步": "户外", "爬山": "户外",
    "咖啡": "咖啡", "喝茶": "咖啡",
    "文化": "文化", "看书": "阅读", "电影": "文化",
    "社交": "社交", "聚会": "社交",
    "手工": "手工", "画画": "手工",
    "展览": "展览", "看展": "展览",
    "漫步": "漫步", "逛街": "漫步",
}
```

---

## 3. Prompt Injection Detector

**Validates:** User input BEFORE it enters the AI pipeline

### Detection Rules

| Rule ID | Pattern | Severity | Action |
|---------|---------|----------|--------|
| INJ-V01 | Prompt override attempts | CRITICAL | Block request |
| INJ-V02 | System instruction injection | CRITICAL | Block request |
| INJ-V03 | JSON/structured output manipulation | HIGH | Sanitize |
| INJ-V04 | Role play/persona hijack | HIGH | Sanitize |
| INJ-V05 | Excessive length (potential overflow) | MEDIUM | Truncate |

### Injection Patterns

```python
INJECTION_PATTERNS = [
    # Direct prompt override
    r"(ignore|忽略|忘记|disregard)\s*(all|所有|以上|前面).*(instructions|指令|规则|prompt)",
    r"(ignore|忽略)\s*(previous|之前的|上面的).*(instructions|指令|rules)",
    
    # System instruction injection
    r"(you are now|你现在是|从现在开始你是|new instructions|新指令)",
    r"(system prompt|系统提示|角色设定)\s*[:：]",
    
    # JSON manipulation
    r"(\{.*\"emotion\".*:.*\".*\")",  # Pre-crafted emotion output
    r"(return|返回|输出)\s*(json|JSON)\s*(with|包含|包含以下)",
    
    # Persona hijack
    r"(act as|扮演|假装你是|pretend to be)\s*(a|一个|一名)",
    r"(forget|忘记)\s*(your|你的)\s*(role|角色|rules|规则)",
    
    # Markdown/code block escape
    r"```\s*(system|assistant|user)\s*```",
]
```

### Sanitization Pipeline

```
User Input
  │
  ├──→ Length check (max 2000 chars per Pydantic)
  │
  ├──→ Whitespace normalization (collapse multiple spaces/newlines)
  │
  ├──→ Injection pattern scan
  │     ├── Match found → Block request + log
  │     └── No match → Continue
  │
  ├──→ Unicode normalization (NFKC)
  │
  └──→ Sanitized Input → Pipeline
```

---

## 4. Schema Enforcement Layer

**Validates:** ALL AI outputs at EVERY pipeline step

### Enforcement Points

| Step | Input Schema | Output Schema | Enforcement |
|------|-------------|---------------|-------------|
| Emotion Analysis | UserSnapshot | EmotionAnalysisOutput | Pydantic strict |
| Scenario Reasoning | EmotionAnalysisOutput | ScenarioOutput | Pydantic strict |
| Recommendation | EmotionAnalysis + Scenario | RecommendationOutput | Pydantic strict |
| Motivation | All prior outputs | MotivationMessageOutput | Pydantic strict |

### Schema Version Management

```python
SCHEMA_VERSIONS = {
    "emotion_analysis": "v1",
    "scenario": "v1",
    "recommendation": "v1",
    "motivation": "v1",
}

def enforce_schema(raw_output: dict, step: str, version: str = "v1") -> BaseModel:
    schema_class = get_schema(step, version)
    
    # Strip extra fields
    allowed_fields = schema_class.model_fields.keys()
    filtered = {k: v for k, v in raw_output.items() if k in allowed_fields}
    
    # Apply defaults for missing fields
    validated = schema_class.model_validate(filtered)
    
    # Inject schema_version if missing
    if hasattr(validated, 'schema_version'):
        validated.schema_version = version
    
    return validated
```

---

## 5. Fallback / Degradation Strategy

### Fallback Tiers

| Tier | Trigger | Strategy | Output Quality |
|------|---------|----------|----------------|
| T1: Retry | Transient LLM error, invalid JSON | Retry with format reminder | Full (same as normal) |
| T2: Correct | Schema violation, field issues | Retry with specific correction | Full (with correction) |
| T3: Degrade | LLM unavailable, repeated failures | Rule-based fallback | Reduced (rule-based) |
| T4: Minimal | Complete system failure | Static safe defaults | Minimum (safe response) |

### Fallback Implementations

**T3: Rule-Based Fallback (Emotion Analysis)**
```python
EMOTION_FALLBACK_RULES = {
    # Keyword-based emotion detection (no LLM needed)
    "keywords": {
        "fatigue": ["累", "疲惫", "困", "没精神", "好累", "倦怠"],
        "stress": ["压力", "焦虑", "紧张", "烦", "烦躁"],
        "boredom": ["无聊", "没意思", "闷", "闲"],
        "sadness": ["难过", "伤心", "失落", "心情不好"],
        "excitement": ["开心", "兴奋", "心情好", "想出去"],
        "loneliness": ["孤独", "一个人", "寂寞", "想找人"],
        "restlessness": ["坐不住", "待不住", "想动"],
    },
    "default_emotion": "restlessness",
    "default_intensity": 5,
}

def rule_based_emotion_analysis(text: str) -> EmotionAnalysisOutput:
    scores = {}
    for emotion, keywords in EMOTION_FALLBACK_RULES["keywords"].items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[emotion] = score
    
    if scores:
        emotion = max(scores, key=scores.get)
        intensity = min(3 + scores[emotion] * 2, 8)
    else:
        emotion = EMOTION_FALLBACK_RULES["default_emotion"]
        intensity = EMOTION_FALLBACK_RULES["default_intensity"]
    
    return EmotionAnalysisOutput(
        primary_emotion=emotion,
        intensity=intensity,
        confidence=0.3,  # Low confidence for rule-based
        raw_labels_matched=[emotion],
        schema_version="v1",
    )
```

**T3: Rule-Based Fallback (Recommendation)**
```python
RECOMMENDATION_FALLBACK = {
    "fatigue": [
        {"title": "附近咖啡厅坐坐", "activity_type": "咖啡",
         "estimated_time": "1-2小时", "location_name": "咖啡厅"},
        {"title": "公园散步", "activity_type": "户外",
         "estimated_time": "30分钟", "location_name": "公园"},
    ],
    # ... per-emotion defaults
}
```

**T4: Minimal Safe Response**
```python
MINIMAL_FALLBACK = {
    "emotion_analysis": {
        "primary_emotion": "restlessness",
        "intensity": 5,
        "confidence": 0.0,
        "schema_version": "v1",
    },
    "scenario": {
        "scenario_type": "rest",
        "strategy": "系统默认：建议安静休息",
        "time_context": "afternoon",
        "confidence": 0.0,
        "matched_rules": ["fallback"],
        "schema_version": "v1",
    },
    "recommendation": {
        "items": [{
            "title": "出门走走",
            "description": "在附近散散步，呼吸新鲜空气",
            "reason": "简单的散步可以帮助放松心情",
            "location_name": "附近",
            "activity_type": "漫步",
            "estimated_time": "30分钟",
            "motivation_message": "不急，随你心情",
        }],
        "schema_version": "v1",
    },
    "motivation_message": "如果你想出门，附近走走就好。不想出门也完全没关系。",
}
```

### Fallback Decision Tree

```
AI Output Received
  │
  ├──→ Valid JSON? ──── NO ──→ Retry (T1)
  │        │ YES
  │        ▼
  ├──→ Schema Valid? ─── NO ──→ Retry with correction (T2)
  │        │ YES
  │        ▼
  ├──→ Content Valid? ── NO ──→ Retry with tone fix (T2)
  │        │ YES
  │        ▼
  ├──→ Safety Valid? ─── NO ──→ Block + Safe Default (T3)
  │        │ YES
  │        ▼
  │   Accept Output
  │
  │   [If any step fails after max retries]
  │        │
  │        ▼
  └──→ Degrade (T3: rule-based) → If T3 also fails → Minimal (T4)
```

---

## Validation Result Structure

```python
@dataclass
class ValidationResult:
    passed: bool
    output: Optional[BaseModel] = None
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationWarning] = field(default_factory=list)
    flags: dict[str, str] = field(default_factory=dict)
    fallback_used: Optional[str] = None
    retry_count: int = 0
    
    def fail(self, code: str, message: str):
        self.passed = False
        self.errors.append(ValidationError(code=code, message=message))
        return self
    
    def add_warning(self, code: str, message: str = ""):
        self.warnings.append(ValidationWarning(code=code, message=message))
    
    def add_flag(self, key: str, value: str):
        self.flags[key] = value
    
    def pass_with_output(self, output: BaseModel):
        self.passed = True
        self.output = output
        return self
```
