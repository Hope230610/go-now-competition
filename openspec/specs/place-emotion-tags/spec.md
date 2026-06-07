## ADDED Requirements

### Requirement: Place contextual attributes
Each `PlaceEmotion` record SHALL include a `contextual_attrs` JSONB field containing validated atmosphere, crowd, setting, and noise attributes.

#### Scenario: Place with full contextual attributes
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "quiet", "crowd_level": "low", "setting": "indoor", "noise_level": "low"}`
- **THEN** the record is persisted and retrievable with all four attributes intact

#### Scenario: Place with partial contextual attributes
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "serene"}`
- **THEN** the record is persisted with only the provided attribute; unspecified attributes are `null`

#### Scenario: Invalid contextual attribute value
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "chaotic"}`
- **THEN** the system returns `422 Unprocessable Entity` with validation error indicating invalid atmosphere value

### Requirement: Contextual attribute allowed values
The system SHALL enforce the following allowed values for contextual attributes:
- `atmosphere`: `"quiet"`, `"lively"`, `"serene"`, `"energetic"`, `"cozy"`, `"modern"`
- `crowd_level`: `"empty"`, `"low"`, `"moderate"`, `"busy"`, `"packed"`
- `setting`: `"indoor"`, `"outdoor"`, `"semi-outdoor"`
- `noise_level`: `"silent"`, `"low"`, `"moderate"`, `"loud"`

#### Scenario: All allowed values accepted
- **WHEN** any valid combination of contextual attributes is submitted
- **THEN** the system accepts and persists the record

#### Scenario: Unknown attribute key rejected
- **WHEN** a request includes `{"unknown_field": "value"}`
- **THEN** the system returns `422 Unprocessable Entity`

### Requirement: Contextual attributes in emotion-to-place matching
The emotion-to-place matching step SHALL consider `contextual_attrs` when computing PlaceEmotion weights. Mismatches between user's stated context preference and place attributes SHALL reduce the match weight.

#### Scenario: Context match boosts weight
- **WHEN** a user's scenario context indicates "quiet" preference and a place has `contextual_attrs.atmosphere = "quiet"`
- **THEN** the effective match weight is the base weight with a +0.05 contextual boost

#### Scenario: Context mismatch reduces weight
- **WHEN** a user's scenario context indicates "quiet" preference and a place has `contextual_attrs.atmosphere = "lively"`
- **THEN** the effective match weight is the base weight with a -0.10 contextual penalty

#### Scenario: No contextual attributes available
- **WHEN** a PlaceEmotion has null or empty `contextual_attrs`
- **THEN** the base weight is used without adjustment (no penalty, no boost)

### Requirement: Dynamic tag updates from feedback
The system SHALL support updating `PlaceEmotion.contextual_attrs` based on accumulated user feedback signals. Updates SHALL be additive — new feedback values supplement existing attributes, never overwrite unrelated ones.

#### Scenario: Feedback-driven tag update
- **WHEN** multiple users submit feedback indicating a place is "crowded" and the current `crowd_level` is `"low"`
- **THEN** the system may update `crowd_level` to `"moderate"` based on feedback aggregation rules

#### Scenario: Conflicting feedback handled by recency
- **WHEN** recent feedback suggests "busy" but older feedback suggests "quiet"
- **THEN** the system weights recent feedback more heavily (recency-weighted average)

### Requirement: Place tag management API
The system SHALL expose `PATCH /api/v1/places/{place_id}/tags` to update contextual attributes for a place's emotion associations. The endpoint SHALL validate attribute values against the allowed enum sets before persistence.

#### Scenario: Successful tag update
- **WHEN** an admin request patches contextual_attrs with valid values
- **THEN** the system updates the PlaceEmotion record and returns `200 OK` with the updated attributes

#### Scenario: Tag update on non-existent place
- **WHEN** a tag update targets a place_id that does not exist
- **THEN** the system returns `404 Not Found`

#### Scenario: Tag update on place without PlaceEmotion
- **WHEN** a tag update targets a place_id that exists but has no PlaceEmotion records
- **THEN** the system returns `404 Not Found` (no emotion association to tag)

#### Scenario: Tag update with invalid attribute value
- **WHEN** a tag update includes `atmosphere: "chaotic"` which is not in the allowed values
- **THEN** the system returns `422 Unprocessable Entity` with validation error

---

### Requirement: 8-dimension PlaceEmotionTag enum

An 8-dimension emotion tag system SHALL provide fine-grained emotional semantics for POIs.

```python
class PlaceEmotionTag(str, Enum):
    QUIET = "quiet"              # 安静、低刺激
    SOCIAL = "social"            # 社交、有人际互动
    RECOVERY = "recovery"        # 恢复性、治愈感
    EXPLORATION = "exploration"  # 探索、发现新事物
    ROMANTIC = "romantic"        # 浪漫、私密
    CREATIVE = "creative"        # 创意、艺术感
    NATURE = "nature"            # 自然、户外
    FOODIE = "foodie"            # 美食、味觉享受

class PlaceEmotionProfile(BaseModel):
    tags: dict[PlaceEmotionTag, float]  # tag → weight [0.0, 1.0]
```

#### Scenario: PlaceEmotionProfile with all 8 tags
- **WHEN** a PlaceEmotionProfile is created for a quiet cafe
- **THEN** tags include QUIET=0.90, SOCIAL=0.20, RECOVERY=0.80, EXPLORATION=0.30, NATURE=0.10, FOODIE=0.40, CREATIVE=0.30, and ROMANTIC is derived as 0.5*quiet + 0.5*(1-social)

#### Scenario: All tag values bounded
- **WHEN** any PlaceEmotionProfile is constructed
- **THEN** all tag values MUST be in [0.0, 1.0]

### Requirement: SceneProfile extension with nature/foodie/creative dimensions

The existing `SceneProfile` dataclass SHALL be extended with 3 new optional fields (default 0.5) to support the full 8-dimension tag system.

```python
@dataclass(frozen=True)
class SceneProfile:
    quiet_score: float
    recovery_score: float
    social_score: float
    novelty_score: float
    energy_score: float
    # 新增
    nature_score: float = 0.5
    foodie_score: float = 0.5
    creative_score: float = 0.5
```

#### Mapping from SceneProfile to PlaceEmotionTag

| SceneProfile field | EmotionTag | Mapping |
|--------------------|------------|---------|
| quiet_score | QUIET | direct |
| social_score | SOCIAL | direct |
| recovery_score | RECOVERY | direct |
| novelty_score | EXPLORATION | direct |
| energy_score (inverted) | QUIET (implicit) | 1.0 - energy |
| nature_score (new) | NATURE | direct |
| foodie_score (new) | FOODIE | direct |
| creative_score (new) | CREATIVE | direct |
| (derived from social + quiet) | ROMANTIC | 0.5*quiet + 0.5*(1-social) |

#### Scenario: Backward compatibility
- **WHEN** existing code constructs a SceneProfile with only 5 positional arguments
- **THEN** the 3 new fields default to 0.5 and no error is raised

#### Scenario: Unknown scene type defaults
- **WHEN** an unregistered scene type is encountered
- **THEN** nature_score, foodie_score, and creative_score all default to 0.5

### Requirement: Updated weights for 12 scene types

All 12 registered scene types SHALL have explicitly defined values for the new dimensions.

| Scene | quiet | social | recovery | exploration | nature | foodie | creative |
|-------|-------|--------|----------|-------------|--------|--------|----------|
| quiet_cafe | 0.90 | 0.20 | 0.80 | 0.30 | 0.10 | 0.40 | 0.30 |
| park_bench | 0.85 | 0.15 | 0.85 | 0.20 | 0.90 | 0.05 | 0.10 |
| nature_trail | 0.80 | 0.10 | 0.85 | 0.55 | 0.95 | 0.05 | 0.10 |
| art_space | 0.50 | 0.50 | 0.40 | 0.85 | 0.10 | 0.20 | 0.90 |
| market | 0.15 | 0.80 | 0.20 | 0.85 | 0.10 | 0.85 | 0.30 |

#### Scenario: quiet_cafe emotion tags
- **WHEN** emotion tags are computed for a quiet_cafe scene
- **THEN** quiet=0.90, social=0.20, recovery=0.80, foodie=0.40

#### Scenario: park_bench emotion tags
- **WHEN** emotion tags are computed for a park_bench scene
- **THEN** nature=0.90, foodie=0.05

#### Scenario: market emotion tags
- **WHEN** emotion tags are computed for a market scene
- **THEN** foodie=0.85, social=0.80, quiet=0.15

### Requirement: Emotion tags in route planning and scoring

Emotion tags SHALL be injected into the Route Planner Agent prompt and used by the Route Scorer for refined scene-affinity computation.

#### Scenario: Prompt injection for route planning
- **WHEN** the Route Planner Agent generates candidate routes
- **THEN** each candidate POI's emotion tags are included in the LLM prompt to convey nuances like "this cafe is quiet/recovery-oriented" vs "that cafe is social-oriented"

#### Scenario: Recovery value scoring refinement
- **WHEN** `_score_recovery_value()` computes recovery affinity for a stop
- **THEN** emotion tags provide fine-grained scene affinity beyond the 5 original SceneProfile dimensions
