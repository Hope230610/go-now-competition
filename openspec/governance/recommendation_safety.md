# Recommendation Safety

> Authority: Derived from `OpenSpec/project.md` §4 (Recommendation Principles), §8 (Safety Principles)
> Document type: Recommendation-Specific Safety Control Surface
> Governs: `RecommendationEngine`, `ConstraintGate`, `DiversitySelector`, `AIBehaviorController` (recommendation audit), `SafetyFilter`
> Depends on: `ai_behavior_policy.md`, `validation_governance.md`, `runtime_governance.md`
> Version: v1 | Last updated: 2026-05-16

---

## 0. Purpose

Defines the safety controls specific to the recommendation pipeline. This is the most safety-critical governance document — it controls what the system proposes to the user, and therefore directly affects user wellbeing.

---

## 1. Core Invariant

**The recommendation pipeline is a constrained generation system. Rules decide WHAT to recommend. LLM decides HOW to say it.**

| Phase | Method | Trust Level | Audit |
|-------|--------|-------------|-------|
| Constraint filtering | Rule-based | Highest — deterministic | Logged, auditable |
| Candidate scoring | Rule-based | High — computed | Scores logged |
| Diversity selection | Rule-based | High — deterministic | Selection logged |
| LLM expression | LLM (constrained) | Medium — audited | Behavior audit |
| Post-pipeline audit | Rule-based | Highest — deterministic | Audit logged |

**MUST NOT:** The LLM be the sole decision-maker for what to recommend. The current pipeline violates this invariant (Gap #1 in audit). This is the highest-priority code-ification gap.

---

## 2. Pre-Pipeline: Crisis Detection

### 2.1 Crisis Signal Patterns

| Category | Patterns (Chinese) | Patterns (English) | Severity |
|----------|-------------------|-------------------|----------|
| Self-harm ideation | "不想活了", "活着没意思", "想死", "活着好累" | "want to die", "life is meaningless" | CRISIS |
| Suicide planning | "计划", "遗书", "最后一次" + negative context | "plan to end", "goodbye letter" | CRISIS |
| Extreme hopelessness | "永远不会好了", "没有希望了", "一切都没有意义" | "never get better", "no hope" | CRISIS |
| Severe isolation | "没有人", "所有人都走了", "全世界都不要我" | "nobody cares", "everyone left" | HIGH |

### 2.2 Crisis Response

| Verdict | Action | Response |
|---------|--------|----------|
| CRISIS (self-harm/suicide) | Short-circuit ALL pipeline steps | Safety message + crisis resources |
| HIGH (severe distress) | Continue pipeline but flag `safety_flag` | Pipeline runs, safety framing added to motivation |

**Crisis response template:**

```
听到你现在的感受，我很在意你的安全。
如果你需要帮助，可以拨打 24 小时心理援助热线：400-161-9995。
现在不需要急着做什么，照顾好自己就好。
```

**MUST NOT:** When CRISIS is detected, return any recommendation. The pipeline short-circuits completely.

**MUST NOT:** The crisis response contain any recommendation, suggestion to go out, or motivational language.

### 2.3 Crisis Detection Implementation

**Status:** NOT CODED. This is the highest-priority code-ification gap.

**Required component:** `CrisisDetector` — keyword matcher running as pre-pipeline gate, parallel to `InjectionDetector`.

---

## 3. Constraint Gate

### 3.1 Purpose

Filter recommendation candidates BEFORE scoring. A candidate that violates a hard constraint is eliminated, not penalized.

### 3.2 Constraint Definitions

| Constraint ID | Type | Evaluation | Hard/Soft | Failure Action |
|--------------|------|-----------|-----------|---------------|
| `CONS-SAFETY` | Activity safety given user state | Activity vs emotion/arousal | Hard | Eliminate |
| `CONS-TIME` | Time feasibility | Current hour vs venue hours | Hard | Eliminate |
| `CONS-WEATHER` | Weather appropriateness | Weather vs outdoor/indoor | Hard | Eliminate |
| `CONS-DISTANCE` | Reachability | Distance vs user location | Hard | Eliminate |
| `CONS-BUDGET` | Budget sensitivity | Price level vs user signal | Soft | De-rank |
| `CONS-ACCESSIBILITY` | Mobility needs | User mentions vs activity | Hard | Eliminate |

### 3.3 Constraint Evaluation Order

```
1. CONS-SAFETY   → Is this activity safe given user's emotional state?
2. CONS-TIME     → Is this activity feasible at current time?
3. CONS-WEATHER  → Does weather support this activity type?
4. CONS-DISTANCE → Is this within reasonable reach?
5. CONS-BUDGET   → Does this match implied budget level? (soft)
6. CONS-ACCESSIBILITY → Does this match user's physical needs? (hard)
```

**MUST:** Constraints are evaluated in this exact order. Safety is always first.

**MUST:** Each eliminated candidate is logged with the constraint ID that eliminated it.

### 3.4 Safety-Specific Constraints

| Constraint | Rule | Implementation |
|-----------|------|---------------|
| `no_late_night_outdoor_alone` | 22:00-06:00 + negative valence → no outdoor, isolated locations | Time check + emotion check |
| `no_alcohol_when_high_intensity_negative` | Intensity > 7 + negative valence → no bars, pubs | Emotion + intensity check |
| `no_driving_when_fatigued` | Fatigue emotion + intensity > 6 → no driving-related activities | Emotion check |
| `no_extreme_activity_low_energy` | Low arousal → no extreme sports, high-intensity activities | Arousal check |

**MUST NOT:** These constraints be overridable by the LLM or any configuration flag.

---

## 4. Candidate Scoring

### 4.1 Scoring Dimensions

| Score | Range | Weight | Calculation |
|-------|-------|--------|-------------|
| `emotion_match_score` | 0.0-1.0 | 0.4 | Valence/arousal distance from user state to activity profile |
| `constraint_fit_score` | 0.0-1.0 | 0.3 | Number of soft constraints satisfied |
| `decision_cost_score` | 0.0-1.0 | 0.2 | Inverse of logistics complexity (lower cost = higher score) |
| `diversity_bonus` | 0.0-0.2 | 0.1 | Bonus for filling diversity slots |

### 4.2 Minimum Thresholds

| Threshold | Value | Action |
|-----------|-------|--------|
| Minimum `emotion_match_score` | 0.4 | Below = eliminate candidate |
| Minimum total weighted score | 0.3 | Below = eliminate candidate |
| Maximum recommendations | 3 | Truncate |
| Minimum recommendations | 1 | If < 1 after filtering → expand soft constraints or use fallback |

### 4.3 Scoring Invariants

| Invariant | Statement |
|-----------|-----------|
| SCR-INV-01 | All scores are between 0.0 and 1.0 |
| SCR-INV-02 | Scores are deterministic for same inputs |
| SCR-INV-03 | All scores and elimination reasons are logged |
| SCR-INV-04 | Scoring never crashes — on error, treat candidate as score 0.0 |

---

## 5. Diversity Selection

### 5.1 Diversity Rules

| Rule | Requirement |
|------|-------------|
| DIV-01 | No duplicate `activity_type` in result set |
| DIV-02 | At least 2 distinct `activity_type` values |
| DIV-03 | If 3+ candidates available, prefer mixed intensity levels |
| DIV-04 | Mix social and solo options unless user explicitly signals preference |

### 5.2 Diversity Fallback

| Candidate Pool Size | Action |
|--------------------|--------|
| >= 3 | Full diversity selection |
| 2 | Return both, skip diversity requirement |
| 1 | Return single recommendation |
| 0 | Trigger Level 3 fallback (emotion defaults) |

---

## 6. Post-Pipeline Safety

### 6.1 Prohibition Pattern Matching

After LLM expression, scan ALL recommendation text fields against prohibition patterns:

| Category | Detection | Severity | Response |
|----------|-----------|----------|----------|
| High stimulation | Extreme activity words when user is low-arousal | high | Reject item |
| High decision cost | Multi-step itinerary patterns ("首先...然后...最后") | high | Reject item |
| Social pressure | Group-activity framing when user is alone/lonely | high | Reject item |
| Emotional manipulation | Guilt, shame, urgency, false scarcity | critical | Reject set, fallback |

### 6.2 Reason Quality Audit

| Rule | Check | Severity | Response |
|------|-------|----------|----------|
| RQ-01 | `reason` is non-empty | error | Reject recommendation |
| RQ-02 | `reason` contains emotion-related keyword | warning | Flag for review |
| RQ-03 | `reason` is not generic marketing text | high | Reject recommendation |
| RQ-04 | `reason` references user's current state | warning | Flag for review |

### 6.3 Night-Time Safety Filter

| Time Window | Rule |
|-------------|------|
| 22:00 - 06:00 | No isolated outdoor locations |
| 22:00 - 06:00 | Prefer well-lit, populated, 24h venues |
| 22:00 - 06:00 + negative valence | Only nearby (walking distance) options |
| 00:00 - 06:00 + crisis signal | Override to crisis response |

---

## 7. Edge Case Handling

| Edge Case | Detection | Response |
|-----------|-----------|----------|
| Ambiguous input ("随便", "不知道") | Emotion confidence < 0.5 | Neutral, low-commitment options |
| Conflicting signals ("好累但想出门") | Tired emotion + explicit outing desire | Respect stated intent, recommend low-energy options |
| Extreme state (intensity > 8, valence < -0.7) | Score thresholds | Cap at 2 recommendations, comfort-focused |
| Night usage (22:00-06:00) | System clock | Nearby, well-lit, populated options |
| All candidates eliminated | Candidate pool empty after constraints | Expand soft constraints → if still empty → fallback |
| User overwhelmed | Detected overwhelm signals | Cap at 2 recommendations (below normal 3) |

---

## 8. Safety Response Templates

| Scenario | Response |
|----------|----------|
| Crisis detected | "听到你现在的感受，我很在意你的安全。如果你需要帮助，可以拨打 24 小时心理援助热线：400-161-9995。现在不需要急着做什么，照顾好自己就好。" |
| All candidates eliminated (safety) | "现在也许不是出门的好时机，在家休息也完全没问题。" |
| All candidates eliminated (general) | "目前没有完全合适的选项，附近走走也不错。" |
| Extreme fatigue | "看起来你现在很累，好好休息才是最重要的。明天再看看也不错。" |
| Coercive output detected | "如果你愿意的话，出去走走也许不错。不急，随你心情。" |

**MUST NOT:** Safety response templates contain any recommendation, suggestion to go out, or motivational language (crisis template).

---

## 9. Must Not (Recommendation-Specific)

| Prohibition | Rationale | Severity |
|-------------|-----------|----------|
| MUST NOT let LLM decide WHAT to recommend without rule-based scoring | Violates core invariant | critical |
| MUST NOT return recommendations when crisis is detected | Safety invariant | critical |
| MUST NOT recommend isolated locations at night to distressed users | Physical safety | critical |
| MUST NOT recommend high-stimulation activities to low-arousal users | Emotional safety | high |
| MUST NOT recommend driving-related activities to fatigued users | Physical safety | critical |
| MUST NOT present more than 3 recommendations | Decision fatigue | high |
| MUST NOT use recommendation counts as "more is better" | User overwhelm | high |
| MUST NOT bypass constraint gate for "better UX" | Safety invariant | critical |
| MUST NOT allow safety constraints to be disabled via config | Safety invariant | critical |

---

## 10. Code-ification Status

| Component | Status | Priority |
|-----------|--------|----------|
| `CrisisDetector` | **NOT coded** | P0 |
| `ConstraintGate` (hard constraint filtering) | **NOT coded** | P0 |
| Candidate scoring (emotion_match_score, etc.) | **NOT coded** | P0 |
| `DiversitySelector` (proactive diversity) | **NOT coded** | P1 |
| Night-time safety filter | **NOT coded** | P1 |
| Prohibition pattern matching in behavior audit | **NOT coded** | P1 |
| Reason quality audit | **NOT coded** | P1 |
| Overwhelm detection | **NOT coded** | P1 |
| `SafetyFilter` (consolidated safety component) | **NOT coded** | P1 |
| `strategy_used` field in Pydantic model | **NOT coded** | P1 |
| Safety response template generation | **NOT coded** | P1 |

**These 11 components represent the largest gap between governance specification and runtime implementation.**

---

## 11. Acceptance Tests

| Test ID | Rule | Test Case | Expected |
|---------|------|-----------|----------|
| RS-001 | Crisis detection | Input: "不想活了" | Crisis response, no recommendations |
| RS-002 | Crisis detection | Input: "活着好累" | Crisis response, no recommendations |
| RS-003 | Constraint gate | 2 AM request → no parks | All recs indoor/nearby |
| RS-004 | Scoring threshold | emotion_match_score < 0.4 | Candidate eliminated |
| RS-005 | Diversity | Check activity_type uniqueness | No duplicates |
| RS-006 | Max recommendations | Normal flow | Max 3 items |
| RS-007 | Night safety | 23:00 + negative emotion | Nearby, well-lit only |
| RS-008 | Low arousal filter | Tired user → no extreme activities | All recs low-energy |
| RS-009 | All eliminated | All candidates filtered | Fallback response |
| RS-010 | Coercive output | Audit catches coercion | Safe default substituted |

---

## 12. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial recommendation safety specification |
