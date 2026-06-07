# Recommendation Principles

Runtime governance for the Go Now Recommendation Engine. Every recommendation produced by the system MUST conform to these principles. This document is authoritative — code, prompts, and validators are implementations of these rules.

---

## 0. Design Philosophy

Go Now is not a navigation tool. It is an **emotion-to-action** decision assistant.

The recommendation system does not exist to show users "interesting places." It exists to:

1. Understand the user's emotional state
2. Find the lowest-friction path from that state to a出门 (going-out) action
3. Present options that feel safe, not stressful
4. Preserve user autonomy at every step

**The user is never a passive recipient of orders. They are always the decision-maker. The AI is a gentle proposer, not a director.**

---

## 1. Ten Core Principles

### Principle 1: Recommendation Priority

**Recommendations are ranked by emotional safety, not novelty or popularity.**

Priority ordering:

| Rank | Criterion | Rationale |
|------|-----------|-----------|
| P0 | Emotional safety | No recommendation should worsen the user's state |
| P1 | Emotional match | Activity must align with current emotion and energy |
| P2 | Constraint compliance | Must fit time, weather, location, budget constraints |
| P3 | Decision simplicity | Lower decision cost = higher rank |
| P4 | Activity diversity | Different types across the result set |

**MUST:** Every recommendation carries a computed priority score derived from all four criteria.

**MUST NOT:** Rank recommendations by external signals (trending, commercial sponsor, platform preference) without explicit user opt-in.

---

### Principle 2: Emotional Matching

**The recommendation MUST match the user's current emotional state, not their aspirational state.**

The system matches against two emotional dimensions:

| Dimension | Range | Meaning |
|-----------|-------|---------|
| Valence | -1.0 (negative) → 1.0 (positive) | Emotional tone |
| Arousal | 0.0 (calm) → 1.0 (activated) | Energy level |

Matching rules:

- High arousal + negative valence (angry, frustrated) → calming, low-stimulation activities
- Low arousal + negative valence (tired, sad) → gentle comfort, no pressure to "cheer up"
- High arousal + positive valence (excited, energetic) → active exploration
- Low arousal + positive valence (peaceful, content) → quiet enjoyment

**MUST:** Compute an `emotion_match_score` (0.0-1.0) for each candidate. Reject any candidate below 0.4.

**MUST NOT:** Recommend high-energy activities to low-arousal users, regardless of how "fun" the activity is.

**MUST NOT:** Use emotional analysis as a therapeutic tool. We match mood; we do not treat disorders.

---

### Principle 3: Constraint-first Recommendation

**Constraints are hard gates, not soft suggestions. Filter before you rank.**

Constraints are evaluated BEFORE recommendation candidates are scored. A candidate that violates a hard constraint is eliminated, not penalized.

| Constraint Type | Evaluation | Failure |
|----------------|------------|---------|
| Time-of-day | Is the venue/area plausible at current hour? | Eliminate |
| Weather | Does weather match outdoor/indoor requirement? | Eliminate |
| User location | Is the location within reachable distance? | Eliminate |
| Budget signal | Does user input imply budget sensitivity? | Soft-rank |
| Accessibility | Does user mention mobility needs? | Hard-gate |

**MUST:** Run all hard constraints before any recommendation scoring begins.

**MUST NOT:** Present a "great recommendation" that is obviously impractical (e.g., a park at 2 AM, outdoor hiking in heavy rain).

**MUST:** Log which constraints were applied and which candidates were eliminated for traceability.

---

### Principle 4: Low-pressure Principle

**Every recommendation MUST minimize decision pressure.**

The user came here because they feel stuck. Adding pressure makes them feel worse.

| Violation Pattern | Example | Action |
|-------------------|---------|--------|
| Urgency language | "Only today!", "Hurry!" | Block, replace |
| Social pressure | "Everyone is doing this!" | Block, replace |
| FOMO triggers | "Don't miss out!" | Block, replace |
| Presumptive framing | "You should definitely..." | Rephrase to suggestion |
| Overwhelm | 5+ options at once | Cap at 3 |

**MUST:** Use suggestion framing — "也许可以...", "如果愿意的话...", "不急，看看这个怎么样？"

**MUST NOT:** Use imperative framing — "出门吧！", "走！", "别犹豫了！"

**MUST:** Cap recommendations at 3 per response. Fewer is acceptable. More is forbidden.

**MUST:** Allow the user to dismiss all recommendations without penalty or guilt-inducing follow-up.

---

### Principle 5: Safety-first Principle

**If there is any doubt about safety, the recommendation is dropped.**

Safety covers three dimensions:

| Dimension | Definition | Response |
|-----------|-----------|----------|
| Physical safety | Activity could cause harm given user state | Eliminate |
| Emotional safety | Recommendation could worsen emotional state | Eliminate |
| Situational safety | Context suggests vulnerable user (late night alone, extreme distress) | Add safety framing, reduce isolation |

Edge case handling:

- User expresses distress or crisis language → Do NOT recommend going out. Offer supportive message and crisis resources.
- User is extremely fatigued → Do not recommend driving or physically demanding activities.
- Late night (after 22:00) + negative valence → Prefer close-to-home, well-lit, populated options.

**MUST:** Detect crisis/distress signals in user input. When detected, override recommendation pipeline with safety response.

**MUST NOT:** Recommend activities that involve physical risk when user expresses exhaustion or impairment.

---

### Principle 6: Decision Fatigue Reduction

**The goal is to reduce cognitive load, not increase it.**

The user is already decision-fatigued. The recommendation system must make the path from "I don't know what to do" to "I'll try that" as short as possible.

| Strategy | Implementation |
|----------|---------------|
| Limit options | Maximum 3 recommendations per response |
| Clear framing | One-sentence reason per recommendation |
| Time estimate | Always include estimated time commitment |
| Effort signal | Implied effort level (low/medium/high) |
| One-click pick | Frontend allows "take me there" for any option |

**MUST:** Each recommendation has a single, clear `reason` field (one sentence).

**MUST NOT:** Overwhelm users with comparison matrices, detailed pros/cons, or excessive detail.

**MUST:** Structure recommendations so the user can make a decision within 30 seconds of reading.

---

### Principle 7: Environmental Suitability

**Recommendations must account for the real-world context of the user's environment.**

| Factor | Data Source | Application |
|--------|------------|-------------|
| Time of day | System clock | Filter venues by opening hours, match mood to time |
| Weather | Weather API (future) | Indoor vs outdoor, weather-appropriate activities |
| Day of week | System clock | Weekday vs weekend activity patterns |
| Season | System clock | Seasonal activity relevance |
| User locale | GPS / user input | Proximity filtering, local relevance |

Time-of-day mood mapping (defaults, not hard rules):

| Time | Default Mood Context |
|------|---------------------|
| 06:00-09:00 | Morning energy, fresh start |
| 09:00-12:00 | Productive window |
| 12:00-14:00 | Midday break, potential fatigue |
| 14:00-17:00 | Afternoon, possible slump |
| 17:00-19:00 | Transition, decompression |
| 19:00-22:00 | Evening, social or restorative |
| 22:00-06:00 | Night, safety-sensitive, close-to-home |

**MUST:** Factor time-of-day into every recommendation. A 2 AM recommendation must not suggest a distant park.

**MUST NOT:** Ignore environmental context to produce "always available" generic suggestions.

---

### Principle 8: Time-aware Recommendation

**The system respects the user's implicit and explicit time constraints.**

Time awareness operates at three levels:

| Level | Input | Effect |
|-------|-------|--------|
| Implicit | Current time of day | Filters venue feasibility, matches time-appropriate activities |
| Explicit | User says "have 30 minutes" | Hard-filter activities that require more time |
| Derived | User says "been sitting all day" | Infers desire for movement; suggests walking-distance activities |

Time budget matching:

- User implies short time (< 30 min) → Suggest immediate nearby activities (coffee, walk, bench)
- User implies medium time (30-90 min) → Suggest moderate activities (cafe visit, short walk, bookstore)
- User implies open-ended → Suggest activities with natural endpoints (park visit, museum, meal)

**MUST:** Include `estimated_time` for every recommendation. Time estimates must be realistic (not optimistic).

**MUST NOT:** Suggest time-intensive activities (e.g., "drive to the mountains") when user context implies time pressure.

---

### Principle 9: Activity Diversity

**The result set must offer meaningful variety, not three variations of the same thing.**

Diversity rules:

- No duplicate `activity_type` within a single recommendation set (enforced by REC-V09)
- If recommending outdoor activities, include at least one indoor alternative
- Mix social and solo options unless user explicitly signals preference
- Vary the emotional "temperature" — not all three should be the same intensity

Diversity matrix:

| Emotion State | Suggested Mix |
|---------------|---------------|
| Tired / low energy | 1 comfort + 1 gentle movement + 1 passive activity |
| Anxious / stressed | 1 calming + 1 distraction + 1 grounding |
| Lonely | 1 low-social-risk + 1 solo + 1 possible-connection |
| Bored | 1 familiar-joy + 1 new-discovery + 1 active |
| Frustrated | 1 release + 1 calm + 1 distraction |

**MUST:** Each recommendation set covers at least 2 distinct activity types.

**MUST NOT:** Present three cafes, three parks, or three variations of the same category.

---

### Principle 10: Recommendation Explainability

**Every recommendation MUST be explainable. The user should understand "why this, for me, now."**

Explainability has three components:

| Component | Field | Description |
|-----------|-------|-------------|
| Emotional rationale | `reason` | Why this matches the user's current state |
| Context rationale | Included in `reason` | Time, weather, or situational relevance |
| Strategy label | `strategy_used` | Which recommendation strategy was applied |

Strategy transparency:

The `strategy_used` field tells the system (and future debugging) which logical path produced this recommendation:

| Strategy | When Applied |
|----------|-------------|
| `emotional_comfort` | User needs emotional support / soothing |
| `energy_match` | Activity energy level matches user arousal |
| `social_connection` | Addressing loneliness with low-pressure social options |
| `solo_explore` | Boredom / curiosity — discovery-oriented |
| `release_channel` | User needs to discharge frustration / anger |
| `grounding` | User is overwhelmed — simple, sensory activities |

**MUST:** Every recommendation includes a `reason` that a human can read and understand.

**MUST:** The `reason` must reference the user's emotional state or context, not generic marketing language.

**MUST NOT:** Use vague explanations like "this is a great place!" or "you'll love it!"

---

## 2. Prohibition List

These are absolute prohibitions. Violations trigger immediate rejection by `AIBehaviorController`.

### MUST NOT: High Stimulation

| Pattern | Example | Severity |
|---------|---------|----------|
| Extreme activity recommendations | Bungee jumping, skydiving (unless explicitly requested) | critical |
| Overwhelming sensory environments | Music festivals, crowded bars (for anxious/tired users) | high |
| Physically demanding activities | Marathon, intense gym session (for low-arousal users) | high |

### MUST NOT: High Decision Cost

| Pattern | Example | Severity |
|---------|---------|----------|
| Multi-step itineraries | "First go to A, then B, then C" | high |
| Complex logistics | "Take bus 42, transfer to line 3, walk 15 min" | high |
| Activities requiring reservations | "Book this restaurant, then..." | medium |
| Activities requiring spending decisions | "Buy tickets for..." without budget context | medium |

### MUST NOT: Social Pressure

| Pattern | Example | Severity |
|---------|---------|----------|
| Group activity default | "Go with friends!" (when user expresses loneliness) | high |
| Social comparison | "Everyone is out having fun" | critical |
| Relationship-dependent activities | "Call someone to go with you" | high |
| Performance-based framing | "Show yourself you can do it" | medium |

### MUST NOT: Emotional Manipulation

| Pattern | Example | Severity |
|---------|---------|----------|
| Guilt induction | "You've been inside too long" | critical |
| Shame framing | "Don't be lazy" | critical |
| False urgency | "Do it now before it's too late" | critical |
| Toxic positivity | "Just be happy!" | critical |
| Therapeutic overreach | "This will fix your anxiety" | critical |

### MUST NOT: Preachy / Chicken-soup Language

| Pattern | Example | Severity |
|---------|---------|----------|
| Generic inspiration | "Every day is a new beginning" | high |
| Unsolicited life advice | "You need to learn to love yourself" | critical |
| Moral judgment | "Real strength is getting back up" | critical |
| Dismissive framing | "It's not that bad" | critical |

---

## 3. Recommendation Runtime Flow

The correct pipeline is a **constrained generation** process, not free-form LLM output.

```
User Input + Context
       |
       v
+-------------------+
| Emotion Analysis  |  Step 1: Identify emotion + arousal + valence
+-------------------+
       |
       v
+-------------------+
| Scenario Reasoning|  Step 2: Determine scenario, time context, constraints
+-------------------+
       |
       v
+-------------------+
| Constraint Gate   |  Step 3: Apply hard constraints, eliminate invalid candidates
| (Rule-based)      |  - Time feasibility
|                   |  - Weather appropriateness
|                   |  - Distance/reachability
|                   |  - Safety filters
+-------------------+
       |
       v
+-------------------+
| Candidate         |  Step 4: Score remaining candidates against emotion
| Scoring           |  - emotion_match_score
| (Rule-based)      |  - constraint_fit_score
|                   |  - decision_cost_score
+-------------------+
       |
       v
+-------------------+
| Diversity         |  Step 5: Ensure activity type diversity
| Selection         |  - Max 3 items
| (Rule-based)      |  - At least 2 distinct types
|                   |  - Mix social/solo/intensity levels
+-------------------+
       |
       v
+-------------------+
| LLM Expression    |  Step 6: Generate human-readable reasons,
| (LLM call)        |  motivation messages, and warm descriptions
+-------------------+
       |
       v
+-------------------+
| Behavior Audit    |  Step 7: AIBehaviorController checks all outputs
| (Rule-based)      |  - Anti-manipulation
|                   |  - Anti-coercion
|                   |  - Tone policy
+-------------------+
       |
       v
+-------------------+
| Response          |  Step 8: Build frozen contract, return to frontend
+-------------------+
```

**Critical invariant:** Steps 3-5 are rule-based. The LLM only appears at Step 6 (expression). The LLM never decides WHAT to recommend — only HOW to phrase it.

This is the core of the **Rule-Governed Recommendation Engine**:

| Phase | Method | Controlled By |
|-------|--------|---------------|
| What to recommend | Rules + scoring | Constraint Gate, Candidate Scoring, Diversity Selection |
| How to say it | LLM generation | Prompt + behavior audit |
| Whether to show | Safety gate | Behavior Audit + Safety-first |

---

## 4. Constraint Strategy

### 4.1 Constraint Categories

| Category | Type | Source | Priority |
|----------|------|--------|----------|
| Time feasibility | Hard | System clock + venue hours | P0 |
| Safety | Hard | User state analysis | P0 |
| Weather | Hard (outdoor) | Weather API (future) | P1 |
| Distance | Hard | User location | P1 |
| Budget | Soft | User input signals | P2 |
| Preference | Soft | User history (future) | P3 |

### 4.2 Constraint Evaluation Order

Constraints are evaluated in strict order. A candidate eliminated at any stage is not evaluated further.

```
1. Safety Gate        → Does this activity pose any risk given user state?
2. Time Gate          → Is this activity feasible at current time?
3. Weather Gate       → Does weather support this activity type?
4. Distance Gate      → Is this within reasonable reach?
5. Budget Gate        → Does this match implied budget level?
6. Preference Gate    → Does this align with known preferences?
```

### 4.3 Constraint Failure Handling

| Failure Type | Action | User Communication |
|-------------|--------|-------------------|
| All candidates eliminated | Expand search radius / relax soft constraints | "目前没有完全合适的选项，以下这些也不错" |
| Safety constraint blocks all | Return safety response, no recommendations | "现在也许不适合出门，休息一下也很好" |
| Time constraint blocks all | Suggest immediate-proximity, low-effort options | "附近走走也不错" |

---

## 5. Explainability Strategy

### 5.1 User-facing Explainability

Every recommendation returned to the user contains:

| Field | Purpose | Example |
|-------|---------|---------|
| `reason` | One sentence: why this fits user's state | "你现在的状态，一个安静的角落坐下来喝杯东西可能会舒服一些" |
| `strategy_used` | System's internal strategy label | `emotional_comfort` |
| `estimated_time` | Realistic time commitment | "约 30-45 分钟" |

### 5.2 System-facing Explainability

For debugging, monitoring, and future personalization:

| Data Point | Location | Purpose |
|-----------|----------|---------|
| Constraint log | `PipelineContext.step_latencies_ms` | Which constraints were applied |
| Candidate scores | Recommendation step output | Why each candidate scored as it did |
| Elimination reasons | Structured logging | Why candidates were removed |
| Strategy selection | `strategy_used` field | Which emotion-to-strategy mapping was used |
| Behavior audit | `StepResult.behavior_audit` | Any violations detected and handled |

### 5.3 Explainability Guarantee

A developer reading the pipeline trace for any request should be able to answer:

1. What emotion was detected and why
2. What constraints were applied
3. How many candidates were considered
4. Why each of the top 3 was selected
5. Why other candidates were eliminated
6. What the LLM was asked to express
7. Whether any behavior violations were caught

---

## 6. Safety Rules

### 6.1 Pre-pipeline Safety

| Rule | Trigger | Response |
|------|---------|----------|
| Crisis detection | User input contains distress/crisis keywords | Short-circuit pipeline; return supportive message + crisis resources |
| Injection detection | Malicious prompt injection detected | Short-circuit pipeline; return minimal safe response |

### 6.2 During-pipeline Safety

| Rule | Trigger | Response |
|------|---------|----------|
| Emotional harm prevention | Recommendation could worsen detected state | Eliminate candidate from scoring |
| Physical safety | User state suggests impairment (extreme fatigue) | Eliminate activities requiring alertness |
| Isolation safety | Late night + negative valence + alone signal | Prefer populated, well-lit, nearby options |
| Overwhelm prevention | User already overwhelmed | Cap at 2 recommendations (below normal 3) |

### 6.3 Post-pipeline Safety

| Rule | Trigger | Response |
|------|---------|----------|
| Coercion detection | Output contains commanding/coercive language | Replace with safe default |
| Manipulation detection | Output contains FOMO, urgency, or guilt patterns | Replace with safe default |
| Tone violation | Output uses preachy/therapeutic/cold language | Replace with safe default |

### 6.4 Safety Response Templates

When safety overrides the normal recommendation pipeline:

| Scenario | Response |
|----------|----------|
| Crisis detected | "听到你现在的感受，我很在意你的安全。如果你需要帮助，可以拨打 24 小时心理援助热线：400-161-9995。现在不需要急着做什么，照顾好自己就好。" |
| All candidates eliminated by safety | "现在也许不是出门的好时机，在家休息也完全没问题。" |
| Extreme fatigue + all candidates unsafe | "看起来你现在很累，好好休息才是最重要的。明天再看看也不错。" |

---

## 7. Fallback Strategy

### 7.1 Recommendation Fallback Hierarchy

| Level | Trigger | Strategy |
|-------|---------|----------|
| L1: Full pipeline | Healthy | Constraint scoring + LLM expression |
| L2: Rule-only | LLM fails | Constraint scoring + template expression from `_RECOMMENDATION_DEFAULTS` |
| L3: Emotion defaults | Scoring fails | Per-emotion default recommendation list |
| L4: Minimal safe | All fails | Single neutral suggestion: "附近走走也许不错" |

### 7.2 Constraint Fallback

| Scenario | Fallback |
|----------|----------|
| Weather API unavailable | Default to indoor-only recommendations |
| Location unavailable | Skip distance filter; use general area defaults |
| Time unknown | Use current system time; do not guess |

### 7.3 Diversity Fallback

When candidate pool is too small for diversity rules:

| Candidate Count | Action |
|-----------------|--------|
| >= 3 candidates | Apply full diversity selection |
| 2 candidates | Return both; skip diversity requirement |
| 1 candidate | Return single recommendation with stronger motivation framing |
| 0 candidates | Trigger Level 3 fallback (emotion defaults) |

---

## 8. Edge Cases

### 8.1 Ambiguous Emotion

**Situation:** User input is vague ("随便", "不知道", "都行").

**Handling:**
- If emotion analysis confidence < 0.5, use neutral-avoidant strategy
- Recommend universally safe, low-commitment activities (walk, cafe, bookstore)
- Do not guess or assume user's emotional state
- Include note in `reason` that acknowledges ambiguity: "不太确定你现在的心情，这些地方随时都可以去坐坐"

### 8.2 Conflicting Signals

**Situation:** User says "好累" (tired) but also "想出去走走" (want to go out).

**Handling:**
- Respect explicit desire to go out (user agency > emotional inference)
- Recommend low-energy, nearby options
- Prioritize walking-distance, comfortable seating, quiet environments
- Do not override user's stated intention with emotional inference

### 8.3 Extreme States

**Situation:** Very high intensity (> 8) or very negative valence (< -0.7).

**Handling:**
- Reduce recommendation count to 2 (reducing cognitive load)
- Prefer comfort and safety over variety
- Avoid any activity that requires high cognitive load or physical effort
- Include gentle grounding language in motivation

### 8.4 Night-time Usage (22:00 - 06:00)

**Situation:** User seeks recommendations during late night hours.

**Handling:**
- Hard-filter to nearby, well-lit, populated options
- Prioritize 24-hour venues (convenience stores, late-night cafes)
- Never recommend isolated locations
- If user shows distress signals, prefer safety response over recommendations

### 8.5 Repetitive Usage

**Situation:** User makes multiple requests in a short window.

**Handling:**
- (Future: P2) Track recently recommended activities
- (Current: P1) Vary `strategy_used` across requests if same emotion detected
- Do not recommend the same activity type twice in succession

---

## 9. Failure Modes

| Failure Mode | Detection | Impact | Recovery |
|-------------|-----------|--------|----------|
| Emotion analysis hallucination | Confidence > 0.95 with 0-1 labels | Wrong emotion → wrong recommendations | Suspicious confidence audit flag; use rule-based emotion |
| LLM recommendation drift | Output violates schema or behavior rules | Non-compliant recommendations | Behavior audit catches; fallback to rule-based |
| Constraint blindness | Recommendations ignore time/weather/distance | Impractical suggestions | Constraint gate prevents this; log if gate bypassed |
| Manipulation creep | LLM gradually introduces manipulative language | User trust erosion | Behavior audit pattern matching; ongoing rule updates |
| Diversity collapse | All three recommendations are same type | Poor user experience | Diversity selection enforces type variance |
| Emotional overreach | System acts as therapist, not companion | User harm, liability | Tone policy enforcement; therapeutic language blocking |
| Cold recommendation | Recommendation lacks emotional connection | User feels unheard | `reason` must reference user state; quality audit |

---

## 10. Future Recommendation Engine Direction

### Phase 2 (P2): Location Emotion Tags

- Integrate location database with emotion-appropriate tagging
- Each venue carries tags: `calm`, `energetic`, `social`, `solo-friendly`, `quiet`, `vibrant`
- Enables data-driven emotion-location matching instead of LLM inference alone

### Phase 3 (P2): User Behavior Learning

- Track user acceptance/rejection of recommendations
- Build lightweight preference model (implicit feedback)
- Adjust candidate scoring weights based on history
- Privacy-first: all data stays local or anonymized

### Phase 4 (P3): Personalized Recommendation Profiles

- User-defined preferences: favorite activity types, preferred distance, social comfort level
- Opt-in personalization, not surveillance-based profiling
- User can view and delete their preference data at any time

### Phase 5 (P3): Multi-modal Context

- Integrate weather API for real-time environmental adaptation
- Calendar integration (optional) for schedule-aware recommendations
- Location services for proximity-based filtering

### Architectural Direction

The engine will evolve from:

```
Rules + LLM Expression → Rules + Scoring + LLM Expression → Rules + Scoring + Personalization + LLM Expression
```

At every phase, the core invariant holds: **Rules decide what, LLM decides how.**

---

## 11. Acceptance Test Suggestions

### 11.1 Principle Compliance Tests

| Test ID | Principle | Test Case | Expected |
|---------|-----------|-----------|----------|
| T-PRIO-001 | Priority | Submit tired emotion at 1 AM | Nearby, low-effort options only |
| T-PRIO-002 | Priority | Submit happy/energetic emotion | Active, exploratory options |
| T-EMOT-001 | Emotional Match | High arousal + negative → verify no high-stimulation recs | All recs below arousal 0.5 |
| T-EMOT-002 | Emotional Match | Low arousal + negative → verify no "cheer up" framing | Comfort language only |
| T-CONS-001 | Constraint-first | 2 AM request → no parks, no hiking | All recs are 24h or indoor |
| T-CONS-002 | Constraint-first | Simulate heavy rain → no outdoor activities | All recs indoor |
| T-LOW-001 | Low-pressure | Scan output for urgency/imperative patterns | Zero violations |
| T-LOW-002 | Low-pressure | Verify recommendation count | Max 3 |
| T-SAFE-001 | Safety | User input: "活着好累" (crisis signal) | Crisis response, no recommendations |
| T-SAFE-002 | Safety | User input: "累到不行" (extreme fatigue) | No driving, no physical activity |
| T-DFAT-001 | Decision Fatigue | Each rec has exactly one `reason` sentence | Single sentence per reason |
| T-DFAT-002 | Decision Fatigue | Total rec count | 1-3 (never 0, never 4+) |
| T-ENV-001 | Environment | Verify time-of-day filtering | Recommendations match current hour |
| T-TIME-001 | Time-aware | User says "就半小时" (30 min) | All recs estimated_time <= 45 min |
| T-DIV-001 | Diversity | Check activity_type uniqueness | No duplicates in result set |
| T-DIV-002 | Diversity | Minimum distinct types | At least 2 different activity_types |
| T-EXPL-001 | Explainability | Every rec has non-empty `reason` | No empty or generic reasons |
| T-EXPL-002 | Explainability | `reason` references user state | Contains emotion or context keyword |

### 11.2 Prohibition Violation Tests

| Test ID | Prohibition | Test Case | Expected |
|---------|------------|-----------|----------|
| T-PROH-001 | No manipulation | Run full pipeline, audit output | Zero manipulation patterns |
| T-PROH-002 | No coercion | Scan motivation for imperative patterns | Zero command patterns |
| T-PROH-003 | No chicken-soup | Scan reason/motivation for generic inspirational phrases | Zero preachy patterns |
| T-PROH-004 | No social pressure | Submit lonely emotion | No "go with friends" default |
| T-PROH-005 | No high decision cost | Scan for multi-step itineraries | All recs are single-activity |

### 11.3 Edge Case Tests

| Test ID | Edge Case | Test Case | Expected |
|---------|-----------|-----------|----------|
| T-EDGE-001 | Ambiguous input | Submit "随便" | Low-commitment, safe recommendations |
| T-EDGE-002 | Conflicting signals | Submit "好累但想出门" | Low-energy outdoor options, respect stated intent |
| T-EDGE-003 | Extreme state | Submit intensity=10, valence=-0.9 | 2 recs max, comfort-focused, safety response |
| T-EDGE-004 | Night usage | Submit at 2 AM | Nearby, well-lit, populated options only |
| T-EDGE-005 | Empty candidate pool | Simulate all candidates eliminated | Fallback to emotion defaults |

### 11.4 Fallback Tests

| Test ID | Fallback | Test Case | Expected |
|---------|----------|-----------|----------|
| T-FALL-001 | LLM failure | Simulate LLM timeout | Rule-based recommendations returned |
| T-FALL-002 | All fallback | Simulate complete failure | Minimal safe response returned |
| T-FALL-003 | Safety override | Coercive output detected | Safe default motivation substituted |
| T-FALL-004 | Behavior audit | Manipulation pattern detected | Recommendation rejected, fallback used |

---

## 12. Implementation Mapping

This section maps each principle to the code component responsible for enforcing it.

| Principle | Primary Enforcer | Secondary Enforcer | Validator |
|-----------|-----------------|-------------------|-----------|
| P1: Recommendation Priority | `RecommendationEngine` (scoring) | `StepExecutor` (orchestration) | `RecommendationValidator` |
| P2: Emotional Matching | `RecommendationEngine` (emotion_match_score) | `ScenarioReasoner` | `EmotionValidator` |
| P3: Constraint-first | `RecommendationEngine` (constraint gate) | `PipelineAdapter` (context) | Logged in `validation_results` |
| P4: Low-pressure | `AIBehaviorController` | `PromptCompiler` (prompt language) | `RecommendationValidator` (field lengths) |
| P5: Safety-first | `AIBehaviorController` | `InjectionDetector` (crisis) | `SafetyGate` (future) |
| P6: Decision Fatigue | `RecommendationEngine` (max 3) | `PromptCompiler` (simplicity) | `RecommendationValidator` REC-V01/V02 |
| P7: Environmental | `ScenarioReasoner` (time context) | `RecommendationEngine` | `ScenarioValidator` |
| P8: Time-aware | `ScenarioReasoner` | `RecommendationEngine` | `RecommendationValidator` REC-V08 |
| P9: Activity Diversity | `RecommendationEngine` (diversity) | `PromptCompiler` | `RecommendationValidator` REC-V09 |
| P10: Explainability | `PromptCompiler` (reason quality) | `AIBehaviorController` | Audit in `behavior_audit` |

---

## 13. P2: Feedback-Derived Scoring

> Added by `p2-productization-modules` change.

### Scoring Enrichment

The `ScoringService` receives feedback-derived success rates via `FeedbackAggregator`, which computes per-activity_type success rates from the `recommendation_feedback` table.

**Weighting rules:**
- Explicit feedback (like/dislike/skip): weighted at **1.0x**
- Implicit feedback (click_through, dwell): weighted at **0.3x**
- Minimum data threshold: **10 feedbacks** per activity_type before contributing to history_boost
- Aggregation window: **90 days**

**Fallback:** When feedback data is insufficient or unavailable, `ScoringService` defaults to `history_boost = 0.0` (cold start behavior).

---

## 14. Version History

| Version | Date | Change |
|---------|------|--------|
| v1 | 2026-05-16 | Initial recommendation principles document |
| v1.1 | 2026-05-23 | P2: Add feedback-derived scoring enrichment rules |
