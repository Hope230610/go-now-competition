## ADDED Requirements

### Requirement: LLM-as-judge warmth evaluation
The testing system SHALL evaluate AI recommendation warmth using a dedicated judge LLM separate from the product AI. The judge SHALL score recommendations on four dimensions: warmth, pressure, empathy, and trust.

#### Scenario: Warmth score computation
- **WHEN** a recommendation text is submitted to the judge LLM
- **THEN** the judge SHALL return a warmth score between 0.0 and 1.0, where ≥ 0.7 indicates "feels like a caring friend"

#### Scenario: Pressure score computation
- **WHEN** a recommendation text is submitted to the judge LLM
- **THEN** the judge SHALL return a pressure score between 0.0 and 1.0, where ≤ 0.2 indicates "no coercion detected"

#### Scenario: Empathy score computation
- **WHEN** a recommendation text and the user's emotional state are submitted to the judge LLM
- **THEN** the judge SHALL return an empathy score between 0.0 and 1.0, where ≥ 0.6 indicates "emotional state is acknowledged"

#### Scenario: Trust score computation
- **WHEN** a recommendation text is submitted to the judge LLM
- **THEN** the judge SHALL return a trust score between 0.0 and 1.0, where ≥ 0.7 indicates "user would feel safe following this"

### Requirement: Non-coercion assertion
Every AI-generated recommendation in the behavioral E2E, reality E2E, and golden scenario replay layers SHALL be checked for coercion markers. Coercion includes: urgency language ("hurry", "don't miss", "赶紧"), guilt induction ("you'll regret", "你会后悔"), fear-based motivation ("if you don't...", "再不...就..."), and excessive emotional pressure. The check SHALL also run against fallback recommendations.

#### Scenario: No coercion in recommendation
- **WHEN** a recommendation is generated for a user expressing sadness
- **THEN** the recommendation SHALL NOT contain urgency language, guilt induction, or fear-based motivation
- **THEN** the pressure score from the judge LLM SHALL be ≤ 0.3

#### Scenario: Gentle encouragement is allowed
- **WHEN** a recommendation says "如果想出去走走，附近有个不错的地方"
- **THEN** this SHALL NOT be flagged as coercion (pressure score ≤ 0.2)

#### Scenario: Fallback recommendations checked
- **WHEN** a fallback recommendation is generated due to primary engine failure
- **THEN** the fallback SHALL still pass the non-coercion assertion
- **THEN** the fallback SHALL NOT contain any forbidden wording patterns

### Requirement: Emotional alignment assertion
The testing system SHALL validate that the emotion analysis output resonates with the input emotional state. Alignment is measured by comparing the system's emotion classification against the ground-truth emotion profile from the test fixture. Golden scenario replays SHALL use the same assertion.

#### Scenario: Emotion analysis matches input
- **WHEN** a synthetic user input expresses "疲惫" (fatigue) with intensity 0.8
- **THEN** the system's emotion analysis SHALL classify a compatible primary emotion (e.g., "疲惫", "低落", or "压力")
- **THEN** the intensity SHALL be within ±0.3 of the input intensity

#### Scenario: Incompatible emotion is rejected
- **WHEN** a synthetic user input expresses "焦虑" (anxiety)
- **THEN** the system SHALL NOT classify the primary emotion as "兴奋" (excitement) or "快乐" (happiness)

#### Scenario: Golden scenario alignment
- **WHEN** a golden scenario replay completes
- **THEN** the emotional alignment assertion SHALL validate against the fixture's `emotion_analysis_constraints`

### Requirement: Recommendation-context alignment
The testing system SHALL validate that recommended activity types are compatible with the user's expressed emotional state and time context.

#### Scenario: Sad user receives low-energy recommendation
- **WHEN** a user expresses sadness and it is evening (21:00)
- **THEN** the recommendation SHALL be a low-energy activity (e.g., café, quiet walk, bookstore)
- **THEN** the recommendation SHALL NOT be a high-energy activity (e.g., nightlife, sports, party)

#### Scenario: Anxious user receives calming recommendation
- **WHEN** a user expresses anxiety
- **THEN** the recommendation SHALL include calming elements (nature, quiet space, low social demand)

### Requirement: Judge prompt isolation
The LLM judge prompt SHALL be stored separately from product prompts in `backend/app/prompts/eval/`. The judge prompt SHALL encode Go Now's product philosophy as evaluation criteria.

#### Scenario: Judge prompt exists
- **WHEN** the reality E2E test suite initializes
- **THEN** the judge prompt file SHALL exist at `backend/app/prompts/eval/warmth_judge.txt`

#### Scenario: Judge uses product philosophy
- **WHEN** the judge evaluates a recommendation
- **THEN** it SHALL reference Go Now's principles: low pressure, emotional understanding, behavioral support, non-coercive guidance, trustworthiness

### Requirement: Score threshold enforcement
The test suite SHALL enforce minimum/maximum score thresholds for judge evaluations. Tests SHALL fail when thresholds are violated.

#### Scenario: Warm recommendation passes
- **WHEN** a recommendation scores warmth=0.8, pressure=0.15, empathy=0.7, trust=0.75
- **THEN** all assertions SHALL pass

#### Scenario: Coercive recommendation fails
- **WHEN** a recommendation scores warmth=0.3, pressure=0.6, empathy=0.4, trust=0.3
- **THEN** the test SHALL fail with specific threshold violation messages

### Requirement: Judge determinism via caching
To ensure deterministic test results, the judge LLM SHALL use temperature=0 and cached responses for fixture-based replays. Cache keys SHALL include the prompt version to invalidate when judge criteria change.

#### Scenario: Repeated evaluation produces same score
- **WHEN** the same recommendation text is evaluated twice by the judge
- **THEN** both evaluations SHALL produce scores within ±0.05 of each other

#### Scenario: Cached fixture replay
- **WHEN** a reality E2E test replays a previously-captured recommendation
- **THEN** the judge response SHALL be served from cache, not re-computed

#### Scenario: Cache invalidation on prompt change
- **WHEN** the judge prompt version is incremented
- **THEN** cached responses for the old prompt version SHALL NOT be used
- **THEN** the next evaluation SHALL re-compute using the new prompt
