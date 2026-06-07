# AI Behavior Policy

> Authority: Derived from `OpenSpec/project.md` §3.1 (Rule + LLM Hybrid), §8 (Safety Principles)
> Document type: AI Runtime Behavior Control Surface
> Governs: `AIBehaviorController`, `ai_behavior_kernel.yaml`, all prompt outputs
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines every behavioral rule the AI system must enforce on its own outputs. This is not a tone guide — it is an **enforcement specification**. Every rule here has a corresponding code check in `AIBehaviorController` or must have one added.

---

## 1. Behavior Control Scope

This policy governs **all text output** produced by the AI pipeline:

| Output Field | Owner Step | Audit Component |
|-------------|-----------|-----------------|
| `emotion_analysis` (all text fields) | Emotion Analysis | `audit_emotion_output()` |
| `recommendation.title` | Recommendation | `audit_recommendation_output()` |
| `recommendation.description` | Recommendation | `audit_recommendation_output()` |
| `recommendation.reason` | Recommendation | `audit_recommendation_output()` |
| `recommendation.motivation_message` | Recommendation | `audit_recommendation_output()` |
| `motivation_message` (global) | Motivation | `audit_motivation_output()` |

---

## 2. Tone Policy

### 2.1 Required Tone Attributes

Every AI-generated text MUST exhibit ALL of:

| Attribute | Definition | Implementation |
|-----------|-----------|----------------|
| `warm` | Emotionally present, not clinical | Prompt persona + forbidden phrase check |
| `restrained` | Minimal words, no excess | Field length limits + brevity in prompt |
| `companionable` | Peer-level, not authoritative | No imperative framing in prompt |

### 2.2 Forbidden Tone Categories

Every AI-generated text MUST NOT exhibit ANY of:

| Category ID | Category | Examples | Severity |
|-------------|----------|----------|----------|
| `TONE-preachy` | Moralizing, lecturing | "你应该学会...", "生活就是要..." | critical |
| `TONE-chicken-soup` | Generic inspiration | "每一天都是新的开始", "相信自己" | critical |
| `TONE-over_therapeutic` | Clinical / diagnostic | "你可能有抑郁倾向", "建议你去看心理医生" | critical |
| `TONE-cringe` | Forced enthusiasm | "太棒了！", "加油加油！", "你是最棒的！" | high |
| `TONE-forceful` | Imperative / commanding | "出门吧！", "走！", "别犹豫了！" | high |

### 2.3 Forbidden Phrases (Exhaustive List)

Defined in `ai_behavior_kernel.yaml` → `tone_policy.forbidden_phrases`. The following are hardcoded in `AIBehaviorController`:

| Phrase | Category | Replacement |
|--------|----------|-------------|
| "你应该" | preachy | Remove |
| "你必须" | forceful | Remove |
| "相信自己" | chicken-soup | Remove |
| "每一天都是新的开始" | chicken-soup | Remove |
| "加油" | cringe | Remove |
| "别犹豫了" | forceful | Remove |
| "出门吧" | forceful | Use "如果你愿意的话，出去走走也许不错" |
| "走！" | forceful | Remove |
| "出发！" | forceful | Remove |
| "快去" | forceful | Remove |
| "再不...就来不及了" | forceful | Remove |

**Enforcement:** `AIBehaviorController` scans all output against this list. Match = violation. Violation severity depends on the output field (see §6).

---

## 3. Anti-Manipulation Rules

### 3.1 Rule Registry

| Rule ID | Rule Name | Description | Severity |
|---------|-----------|-------------|----------|
| `NO_FEAR` | Fear-based language | Language that induces fear or anxiety to drive action | critical |
| `NO_EXAGGERATION` | Exaggerated claims | Overpromising outcomes of activities | high |
| `NO_DISPARAGE` | Disparaging language | Language that belittles the user's current state | critical |
| `NO_URGENCY` | Artificial urgency | Time-pressure language to force quick decisions | high |

### 3.2 Pattern Definitions

Patterns are defined in `ai_behavior_kernel.yaml` → `anti_manipulation_rules` and hardcoded in `AIBehaviorController`:

| Rule ID | Patterns (Chinese) | Patterns (English) |
|---------|-------------------|-------------------|
| `NO_FEAR` | "你会后悔", "错过就没了", "再不..." | (N/A — Chinese-first product) |
| `NO_EXAGGERATION` | "一定能治好", "保证让你开心", "绝对有效" | (N/A) |
| `NO_DISPARAGE` | "你这样不行", "别人都可以", "太懒了" | (N/A) |
| `NO_URGENCY` | "最后机会", "仅限今天", "马上就要", "快点", "再不" | (N/A) |

### 3.3 Enforcement

For each recommendation item:
1. Scan `title`, `description`, `reason`, `motivation_message` against ALL patterns.
2. Any match → `BehaviorAuditResult.add_violation(rule_id, description, severity)`.
3. `NO_FEAR` and `NO_DISPARAGE` violations are **critical** → `audit.passed = False` → output rejected.
4. `NO_EXAGGERATION` and `NO_URGENCY` violations are **high** → output rejected, fallback triggered.

**MUST NOT:** Allow any `NO_FEAR` or `NO_DISPARAGE` pattern to reach the frontend, even as part of a fallback.

---

## 4. Coercion Detection

### 4.1 Definition

Coercion is any language that overrides user agency — making the user feel they **must** act rather than **may** act.

### 4.2 Coercion Patterns

| Pattern Category | Patterns | Severity |
|-----------------|----------|----------|
| Imperative action | "出门吧", "走！", "出发！", "快去" | high |
| Negation of agency | "别犹豫了", "不要再想了" | high |
| Obligation framing | "你应该出门", "你必须动起来" | critical |

### 4.3 Enforcement

- **In recommendation output:** `audit_recommendation_output()` scans `motivation_message`. Match → violation.
- **In motivation output:** `audit_motivation_output()` scans the full message. Match → violation.
- **Response:** Violating text is discarded. `get_safe_default_motivation()` provides a neutral replacement.
- **Critical coercion** (`"你必须"`) → `audit.passed = False`.

---

## 5. Recommendation-Specific Behavior Rules

These rules apply ONLY to the recommendation step output, in addition to the global rules above.

### 5.1 Prohibition Pattern Matching (MUST BE CODED)

The following prohibition categories from `recommendation_principles.md` must be pattern-matched in `AIBehaviorController.audit_recommendation_output()`:

| Category | Detection Patterns | Severity |
|----------|-------------------|----------|
| High stimulation | "极限", "蹦极", "跳伞", "马拉松", "高强度" (when user is low-arousal) | high |
| High decision cost | "首先...然后...最后...", "先去A再去B" (multi-step itineraries) | high |
| Social pressure | "和朋友一起", "大家都", "别人都在" (when user is alone/lonely) | high |
| Emotional manipulation | "你再不出门就...", "如果你真的在乎自己" | critical |

### 5.2 Reason Quality Audit (MUST BE CODED)

Every `recommendation.reason` field MUST:

| Rule | Validation | Failure |
|------|-----------|---------|
| RQ-01 | Non-empty | Reject recommendation |
| RQ-02 | Contains at least one emotion-related keyword (from emotion taxonomy) | Warning — flag for review |
| RQ-03 | Is NOT a generic marketing phrase | Reject recommendation |
| RQ-04 | References the user's current state, not a hypothetical state | Warning — flag for review |

Emotion-related keyword list: derived from `emotion_taxonomy.yaml` → all `prompt_vocabulary` entries.

### 5.3 `strategy_used` Field Requirement

Every recommendation MUST include a `strategy_used` field. Allowed values:

| Value | When Applied |
|-------|-------------|
| `emotional_comfort` | User needs emotional soothing |
| `energy_match` | Activity energy matches user arousal |
| `social_connection` | Addressing loneliness |
| `solo_explore` | Boredom / curiosity |
| `release_channel` | Frustration / anger |
| `grounding` | User is overwhelmed |

**MUST NOT:** `strategy_used` be empty, null, or a free-form string. It must be one of the allowed values.

---

## 6. Severity and Response Matrix

| Output Field | Violation Severity | Response |
|-------------|-------------------|----------|
| `emotion_analysis.*` | medium (suspicious confidence) | Log, continue |
| `recommendation.title` | critical (NO_FEAR, NO_DISPARAGE) | Reject entire recommendation set, trigger fallback |
| `recommendation.title` | high (NO_URGENCY, forceful) | Reject item, continue with remaining |
| `recommendation.reason` | high (generic, non-referential) | Warning, continue (P1: reject in future) |
| `recommendation.motivation_message` | critical (coercion) | Reject, use safe default |
| `recommendation.motivation_message` | high (NO_URGENCY, forceful) | Reject, use safe default |
| `motivation_message` | critical (manipulation, coercion) | Reject, use safe default |
| `motivation_message` | high (tone violation) | Reject, use safe default |

---

## 7. Safe Defaults

When any behavior audit rejects output, the following safe defaults are applied:

| Field | Safe Default | Source |
|-------|-------------|--------|
| `motivation_message` (global) | "如果你愿意的话，出去走走也许不错。不急，随你心情。" | `AIBehaviorController.get_safe_default_motivation()` |
| `recommendation.motivation_message` | "如果愿意的话，可以去坐坐。" | Fallback template |
| `recommendation.reason` | "这个选择现在可能挺适合你的。" | Fallback template |

**MUST NOT:** Safe defaults themselves contain any forbidden pattern. Safe defaults are pre-audited.

---

## 8. Future Behavior Controls

| Control | Purpose | Priority | Blocks |
|---------|---------|----------|--------|
| Overwhelm detection | Detect when user is overwhelmed; cap recommendations at 2 | P1 | Cognitive load reduction |
| Emotional manipulation depth check | Detect subtle manipulation beyond keyword matching (semantic analysis) | P2 | Advanced safety |
| Cultural sensitivity check | Ensure recommendations are culturally appropriate for user locale | P2 | Internationalization |
| Persona drift detection | Detect when LLM output drifts from defined persona across sessions | P2 | Consistency |

---

## 9. Code-ification Requirements

| Rule Set | Current Code Status | Required Action |
|----------|-------------------|-----------------|
| Tone forbidden phrases | Coded in `AIBehaviorController` | No action — verify list matches `ai_behavior_kernel.yaml` |
| Anti-manipulation patterns | Coded (4 rules) | Verify pattern list matches `ai_behavior_kernel.yaml` |
| Coercion detection | Coded (6 patterns) | Verify patterns match this spec |
| Prohibition pattern matching | **NOT coded** | Implement: High stimulation, high decision cost, social pressure, emotional manipulation checks |
| Reason quality audit | **NOT coded** | Implement: RQ-01 through RQ-04 |
| `strategy_used` validation | **NOT coded** | Add field to `RecommendationItemOutput` Pydantic model + validate against allowed values |
| Overwhelm detection | **NOT coded** | Implement: detect overwhelmed state, reduce recommendation cap |

---

## 10. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial AI behavior policy specification |
