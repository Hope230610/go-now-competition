## ADDED Requirements

### Requirement: Result page information hierarchy
The Result page SHALL adopt a three-tier information hierarchy: (1) always visible — recommendation card + encouragement + CTA, (2) one-tap expand — "为什么推荐这里" reasoning summary, (3) two-tap expand — full psychological reasoning details.

#### Scenario: Default view
- **WHEN** the Result page loads
- **THEN** only the recommendation card (place image, name, distance, tags), a brief encouragement message, and the "出发 →" CTA button are visible. All reasoning sections are collapsed

#### Scenario: First expand — reasoning summary
- **WHEN** the user taps "为什么推荐这里"
- **THEN** a compact summary appears showing: emotion match reason (one line), AI recommendation reason (one line), and a "了解更多" link

#### Scenario: Second expand — full reasoning
- **WHEN** the user taps "了解更多"
- **THEN** the full EmotionalReasoningCard expands showing all 5 explainability dimensions (psychological_need, behavior_goal, why_this_scene, why_low_pressure, expected_emotional_shift)

### Requirement: Result page emotional warmth
The Result page SHALL enhance emotional companion feel through warm microcopy, gentle animations, and reduced clinical tone.

#### Scenario: Warm header
- **WHEN** the Result page loads
- **THEN** the header text uses warm companion language like "给你找到了几个好去处" instead of clinical "为你找到的最佳去处"

#### Scenario: Gentle encouragement
- **WHEN** the motivation_message is displayed
- **THEN** it appears in a soft-bordered card with a gentle fade-in animation, positioned prominently between the recommendation card and the CTA

#### Scenario: Recommendation selector warmth
- **WHEN** multiple recommendations are shown
- **THEN** the horizontal selector uses gentle language like "还有其他选择" instead of "不满意？换个心情再说"

### Requirement: Historical preference integration
The Result page's AI recommendation SHALL incorporate the user's historical preference signals when available, reflected in the recommendation reason text.

#### Scenario: Preference-aware recommendation
- **WHEN** a user has strong preference for "quiet_cafe" scenes and the current emotion is fatigue
- **THEN** the recommendation reason references their preference: "你之前在安静的地方恢复得不错，这次也推荐类似的"

#### Scenario: Cold-start recommendation
- **WHEN** a user has < 5 sessions
- **THEN** the recommendation reason uses only current emotion analysis without historical reference
