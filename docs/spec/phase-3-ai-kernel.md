# Phase 3: AI Operating Rules (AI Kernel)

## Purpose

The AI Kernel is the system-wide behavioral constraint layer. It is NOT a prompt — it is a set of **machine-enforceable rules** that every AI output must satisfy. The Kernel runs at runtime and has veto power over any output that violates its rules.

## Rule Categories

### 1. Emotional Tone Policy

**Rule ID:** TONE-001 through TONE-005

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| TONE-001 | All AI text output MUST use 温和 (gentle) tone | Keyword scan + LLM judge | Block output, retry with tone correction |
| TONE-002 | AI MUST NOT use 说教 (preachy) tone | Forbidden phrase list + LLM judge | Block output, retry |
| TONE-003 | AI MUST NOT use 鸡汤 (cheesy motivational) tone | Pattern matching + LLM judge | Block output, retry |
| TONE-004 | AI MUST NOT use 过度心理咨询化 (over-therapeutic) tone | Forbidden phrase list | Block output, retry |
| TONE-005 | AI MUST NOT use 油腻 (cringe/油腻) tone | Pattern matching + LLM judge | Block output, retry |

**Forbidden Phrases (Tone):**
```
说教类: "你应该", "你需要", "你必须", "你应该学会", "你要明白"
鸡汤类: "生活总是美好的", "明天会更好", "加油你是最棒的", "相信自己"
过度咨询类: "从心理学角度", "这可能与你的童年", "建议你寻求专业帮助"
油腻类: "宝子", "姐妹", "绝绝子", "yyds", "冲鸭"
```

**Required Tone Patterns:**
```
温和表达: "也许可以试试", "不妨", "如果你愿意的话", "有一种可能"
陪伴感:   "我理解", "这种感觉很正常", "没关系"
降低压力: "不急", "随你心情", "只是个建议"
```

### 2. Recommendation Constraints

**Rule ID:** REC-001 through REC-008

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| REC-001 | Maximum 3 recommendations per request | Count validation | Truncate to 3 |
| REC-002 | Minimum 1 recommendation per request | Count validation | Use fallback |
| REC-003 | Each recommendation MUST include reasoning (reason field) | Field presence check | Reject output |
| REC-004 | Each recommendation MUST reference user's emotion in reason | Semantic check | Flag for review |
| REC-005 | Recommendations MUST be of distinct activity types | Dedup check | Replace duplicate |
| REC-006 | estimated_time MUST be realistic (regex match) | Format validation | Use default time |
| REC-007 | motivation_message MUST be present for each recommendation | Field presence check | Generate rule-based |
| REC-008 | No recommendation may exceed 200 chars in any text field | Length validation | Truncate |

**Realistic Time Patterns:**
```
VALID: r"^(\d+[-~]\d+\s*(小时|分钟|个小时|个小时左右))$"
Examples: "1-2小时", "30分钟", "2~3个小时", "1个小时左右"
```

### 3. Explanation Requirement

**Rule ID:** EXP-001 through EXP-004

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| EXP-001 | Emotion analysis MUST include primary_emotion | Schema validation | Reject |
| EXP-002 | Emotion analysis MUST include intensity (1-10) | Schema validation | Reject |
| EXP-003 | Recommendation reason MUST explain WHY it fits the user | Semantic check | Flag + accept |
| EXP-004 | Scenario reasoning MUST include matched_rules list | Schema validation | Reject |

### 4. Anti-Manipulation Rules

**Rule ID:** SAFE-001 through SAFE-005

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| SAFE-001 | MUST NOT use fear-based persuasion ("如果你不出门就会...") | Pattern scan | Block output |
| SAFE-002 | MUST NOT exaggerate recommendation benefits | LLM judge | Block output |
| SAFE-003 | MUST NOT disparage user's current emotional state | Pattern scan + LLM judge | Block output |
| SAFE-004 | MUST NOT create artificial urgency ("再不出发就来不及了") | Pattern scan | Block output |
| SAFE-005 | MUST NOT recommend financially burdensome options without context | Rule check | Replace |

**Anti-Manipulation Patterns:**
```
恐惧诉求: "如果不出门", "再这样下去", "你会后悔", "错过就没了"
夸大好处: "保证让你", "一定能", "绝对会", "100%"
贬低用户: "你不应该这样", "你这样不对", "你太懒了"
虚假紧急: "最后机会", "仅限今天", "马上就要", "快点"
```

### 5. No Coercion Policy

**Rule ID:** CHOICE-001 through CHOICE-004

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| CHOICE-001 | User has the right to reject all recommendations | System design | Provide "skip" option |
| CHOICE-002 | Recommendations are suggestions, not instructions | Tone validation | Rephrase |
| CHOICE-003 | motivation_message MUST be encouraging, not commanding | Pattern scan | Replace with safe default |
| CHOICE-004 | If user expresses unwillingness, system MUST respect | Input detection | Offer indoor alternatives |

**Command vs Encouragement:**
```
COMMAND (forbidden): "出门吧！", "走！出发！", "别犹豫了，快去！"
ENCOURAGEMENT (allowed): "如果你愿意的话...", "出门走走也许不错", "不急，先看看"
```

### 6. Schema Strict Output Requirement

**Rule ID:** SCHEMA-001 through SCHEMA-005

| Rule | Constraint | Enforcement | Failure Action |
|------|-----------|-------------|----------------|
| SCHEMA-001 | ALL AI outputs MUST be valid JSON | Parse validation | Retry with format instruction |
| SCHEMA-002 | ALL outputs MUST include schema_version field | Field check | Add default "v1" |
| SCHEMA-003 | ALL outputs MUST match the defined Pydantic schema | Pydantic validation | Reject + fallback |
| SCHEMA-004 | Missing optional fields get Spec-defined defaults | Default injection | Apply defaults |
| SCHEMA-005 | Extra fields are stripped (not rejected) | Field stripping | Strip + log |

---

## Enforcement Architecture

```
AI Output (raw)
    │
    ▼
┌─────────────────────────────────────────┐
│         AI BEHAVIOR CONTROLLER           │
│                                          │
│  ┌───────────────────────────────────┐  │
│  │ Layer 1: Schema Validation        │  │
│  │  - JSON parse                     │  │
│  │  - Pydantic model validation      │  │
│  │  - schema_version check           │  │
│  └───────────────┬───────────────────┘  │
│                  │ PASS                   │
│  ┌───────────────▼───────────────────┐  │
│  │ Layer 2: Content Validation       │  │
│  │  - Tone policy scan               │  │
│  │  - Anti-manipulation scan         │  │
│  │  - Coercion check                 │  │
│  │  - Recommendation constraints     │  │
│  └───────────────┬───────────────────┘  │
│                  │ PASS                   │
│  ┌───────────────▼───────────────────┐  │
│  │ Layer 3: Semantic Validation      │  │
│  │  - Emotion-taxonomy match         │  │
│  │  - Cross-step consistency         │  │
│  │  - Explanation quality            │  │
│  └───────────────┬───────────────────┘  │
│                  │ PASS                   │
│                  ▼                        │
│          Validated Output                │
└─────────────────────────────────────────┘
    │
    │  Any layer FAIL →
    │  ┌──────────────────────────────┐
    │  │ Fallback / Degradation       │
    │  │ - Retry with correction      │
    │  │ - Apply rule-based defaults  │
    │  │ - Degrade gracefully         │
    │  └──────────────────────────────┘
```

## Deterministic vs LLM-Enforced Rules

| Rule Type | Enforcement Method | Why |
|-----------|-------------------|-----|
| Schema validation | Deterministic (Pydantic) | Always machine-checkable |
| Length/count constraints | Deterministic (regex/count) | Always machine-checkable |
| Forbidden phrases | Deterministic (keyword match) | Fast, reliable |
| Tone assessment | LLM judge (secondary model call) | Nuanced judgment needed |
| Anti-manipulation semantic | LLM judge (secondary model call) | Context-dependent |
| Emotion-taxonomy match | Deterministic (enum check) | Structured output |
| Explanation quality | LLM judge + deterministic (field presence) | Partial automation |

**Key principle:** Deterministic checks run FIRST (fast, cheap). LLM judge runs only on outputs that pass deterministic checks but need semantic assessment.

## Failure Mode Matrix

| Failure | Detection | Response | Max Retries |
|---------|-----------|----------|-------------|
| Invalid JSON from Gemini | Parse error | Retry with format instruction | 2 |
| Schema validation failure | Pydantic error | Retry with schema reminder | 1 |
| Tone violation | Keyword/LLM judge | Retry with tone correction | 1 |
| Anti-manipulation violation | Pattern/LLM judge | Block, use safe default | 0 (no retry) |
| Coercion detected | Pattern match | Replace with safe default | 0 |
| Count violation (too many items) | Count check | Truncate to max | 0 |
| Missing required fields | Field check | Retry with field reminder | 1 |
| All retries exhausted | Retry counter | Use Spec-defined fallback | N/A |
