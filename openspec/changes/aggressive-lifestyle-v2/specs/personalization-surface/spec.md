## ADDED Requirements

### Requirement: Recommendation context injection
The personalization surface SHALL inject the user's top preference signals into the recommendation prompt context when generating recommendations, enabling the LLM to reference historical patterns.

#### Scenario: Preference context in prompt
- **WHEN** a user with established preferences requests recommendations
- **THEN** the recommendation prompt includes a `{{user_preferences}}` section listing the top 3 preference signals with their values (e.g., "用户偏好: 安静咖啡馆 (0.8), 河边散步 (0.6), 独处空间 (0.5)")

#### Scenario: No preference context for cold-start
- **WHEN** a user has < 5 sessions
- **THEN** the `{{user_preferences}}` section is omitted from the prompt

### Requirement: Personalization in discovery feed
The personalization surface SHALL modulate the discovery feed ranking based on user preference signals, boosting places matching established preferences.

#### Scenario: Preference-weighted feed ranking
- **WHEN** the discovery feed generates nearby_places
- **THEN** places whose scene type matches the user's top preferences receive a `preference_boost` added to their ranking score, proportional to the preference signal value

#### Scenario: Feed diversity preservation
- **WHEN** preference boost is applied
- **THEN** at least 1 of the top 3 results SHALL be from outside the user's top preferences to prevent filter bubbles
