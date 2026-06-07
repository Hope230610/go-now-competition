# Stage 2 — Domain Model

> Extracted from actual ORM models, enums, TypedDicts, and Pydantic schemas.

---

## Entity Relationship Diagram

```
┌──────────┐
│   User   │
│          │
│ id (PK)  │─────────────────────────────────────────────────┐
│ public_id│                                                 │
│ email    │                                                 │
│ phone    │                                                 │
│ nickname │                                                 │
│ is_active│                                                 │
│ deleted_at│                                                │
└──────────┘                                                 │
     │ 1:N                                                   │
     ▼                                                       │
┌──────────────────┐                                         │
│ EmotionSession   │                                         │
│                  │                                         │
│ id (PK)          │                                         │
│ public_id (UQ)   │                                         │
│ user_id (FK)  ───│──→ User.id                             │
│ status (ENUM)    │                                         │
│ trace_id         │                                         │
│ correlation_id   │                                         │
│ request_id       │                                         │
│ started_at       │                                         │
│ analyzed_at      │                                         │
│ reasoned_at      │                                         │
│ generated_at     │                                         │
│ completed_at     │                                         │
│ error_message    │                                         │
└──┬───┬───┬───┬───┘                                         │
   │   │   │   │                                             │
   │   │   │   └─────────────────────────────────────────────┤
   │   │   │                  1:N                            │
   │   │   │         ┌────────────────────┐                  │
   │   │   │         │  AIReasoningTrace  │                  │
   │   │   │         │                    │                  │
   │   │   │         │ id (PK)            │                  │
   │   │   │         │ session_id (FK)    │                  │
   │   │   │         │ span_id            │                  │
   │   │   │         │ step_type          │                  │
   │   │   │         │ input_payload (JSONB)                │
   │   │   │         │ output_payload (JSONB)               │
   │   │   │         │ model_name         │                  │
   │   │   │         │ latency_ms         │                  │
   │   │   │         │ token_usage_*      │                  │
   │   │   │         │ is_success         │                  │
   │   │   │         └────────────────────┘                  │
   │   │   │                  1:N                            │
   │   │   │         ┌────────────────────┐                  │
   │   │   │         │  InteractionLog    │                  │
   │   │   │         │                    │                  │
   │   │   │         │ id (PK)            │                  │
   │   │   │         │ session_id (FK)    │                  │
   │   │   │         │ user_id (FK)  ─────│──────────────────│──→ User.id
   │   │   │         │ event_type         │                  │
   │   │   │         │ event_data (JSONB) │                  │
   │   │   │         │ severity           │                  │
   │   │   │         └────────────────────┘                  │
   │   │   │                                                 │
   │   │   └── 1:1 ──→ Scenario                             │
   │   │               session_id (FK)                       │
   │   │               scenario_type                         │
   │   │               scenario_context (JSONB)              │
   │   │               matched_rules (JSONB)                 │
   │   │               recommendation_strategy               │
   │   │               strategy_reasoning                    │
   │   │               context_confidence                    │
   │   │                                                     │
   │   ├── 1:1 ──→ EmotionSnapshot                           │
   │   │           session_id (FK, UQ)                       │
   │   │           raw_input (JSONB)                         │
   │   │           input_method (ENUM)                       │
   │   │           language                                   │
   │   │           captured_at                                │
   │   │                                                     │
   │   └── 1:1 ──→ EmotionAnalysis                          │
   │               session_id (FK, UQ)                       │
   │               primary_emotion                           │
   │               primary_emotion_label                     │
   │               secondary_emotion                         │
   │               intensity, valence, arousal               │
   │               confidence                                │
   │               analysis_result (JSONB)                   │
   │               potential_needs (JSONB)                   │
   │               model_version, latency_ms                 │
   │                                                         │
   └── 1:1 ──→ Recommendation                               │
               session_id (FK, UQ)                           │
               user_id (FK) ─────────────────────────────────│
               status (ENUM)                                 │
               feedback_status (ENUM)                        │
               strategy_used                                 │
               total_items                                   │
               delivered_at, viewed_at, acted_at             │
                    │                                        │
                    ├── 1:N ──→ RecommendationItem           │
                    │           recommendation_id (FK)       │
                    │           place_id                      │
                    │           ranking_position              │
                    │           reason (Text)                 │
                    │           emotion_match_score           │
                    │           scenario_fit_score            │
                    │           confidence                    │
                    │           metadata (JSONB)              │
                    │               │                         │
                    │               └── 1:1 ──→ ExplainabilityRecord
                    │                         recommendation_item_id (FK, UQ)
                    │                         emotion_reasoning (Text)
                    │                         scenario_reasoning (Text)
                    │                         emotion_match_detail (JSONB)
                    │                         scenario_match_detail (JSONB)
                    │                         distance_factor
                    │                         historical_reference
                    │                                        │
                    └── 1:1 ──→ MotivationMessage            │
                                recommendation_id (FK, UQ)   │
                                message_text (Text)          │
                                style                        │
                                prompt_version_id            │
                                latency_ms                   │
```

---

## Entities

### E1: User
- **Table**: `users`
- **Lifecycle**: Mutable (soft delete via `deleted_at`)
- **Mixins**: IDMixin, TimestampMixin, SoftDeleteMixin
- **Role**: Anchor entity. All emotion sessions and recommendations belong to a user.
- **Alpha behavior**: Auto-created as "anonymous" on first request.

### E2: EmotionSession
- **Table**: `emotion_sessions`
- **Lifecycle**: State machine (6 states)
- **Mixins**: IDMixin, TraceMixin
- **Role**: Transaction unit — one complete emotion-to-recommendation cycle.
- **NOT a chat session**: It is a single decision request lifecycle.

### E3: EmotionSnapshot
- **Table**: `emotion_snapshots`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: "First cause" — captures the raw user input and its metadata.

### E4: EmotionAnalysis
- **Table**: `emotion_analyses`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: AI's structured interpretation of the user's emotion.

### E5: Scenario
- **Table**: `scenarios`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: Context snapshot (time, day, emotion) that determines recommendation strategy.

### E6: Recommendation
- **Table**: `recommendations`
- **Lifecycle**: State machine (6 states)
- **Mixins**: IDMixin, TimestampMixin
- **Role**: Container for a complete recommendation result (items + motivation).

### E7: RecommendationItem
- **Table**: `recommendation_items`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: Single place recommendation with reasoning and scores.

### E8: ExplainabilityRecord
- **Table**: `explainability_records`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: Detailed reasoning basis for why a place was recommended.
- **Note**: Schema defined but NOT populated in current pipeline.

### E9: MotivationMessage
- **Table**: `motivation_messages`
- **Lifecycle**: Write-once (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: The final low-pressure push message to encourage action.

### E10: AIReasoningTrace
- **Table**: `ai_reasoning_traces`
- **Lifecycle**: Append-only (immutable)
- **Mixins**: IDMixin, ImmutableMixin, TraceMixin
- **Role**: Audit trail for every AI step — input/output snapshots, latency, token usage.

### E11: InteractionLog
- **Table**: `interaction_logs`
- **Lifecycle**: Append-only (immutable)
- **Mixins**: IDMixin, ImmutableMixin
- **Role**: System-wide event log for observability.
- **Note**: Schema defined but NOT populated in current pipeline.

---

## Value Objects

### VO1: EmotionRawInput (JSONB)
```
TypedDict:
  text: str
  voice_transcript: str
  emoji_combination: str
  language: str
  word_count: int
```

### VO2: EmotionAnalysisResult (JSONB)
```
TypedDict:
  _schema_version: str
  primary_emotion: str
  primary_emotion_label: str
  secondary_emotion: str | None
  secondary_emotion_label: str | None
  intensity: float          # [0.0, 1.0]
  valence: float            # [-1.0, 1.0]
  arousal: float            # [0.0, 1.0]
  confidence: float         # [0.0, 1.0]
  potential_needs: PotentialNeeds
```

### VO3: ScenarioContext (JSONB)
```
TypedDict:
  time_of_day: str          # morning | afternoon | evening | night
  day_of_week: str          # monday..sunday
  is_weekend: bool
  primary_emotion: str
  emotion_intensity: float
```

### VO4: ScenarioMatchedRules (JSONB)
```
TypedDict:
  rule_ids: list[int]
  rule_codes: list[str]
  match_confidence: float
```

### VO5: RecommendationMetadata (JSONB)
```
TypedDict:
  emotion_match_score: float
  scenario_fit_score: float
  distance_score: float
  overall_confidence: float
  ranking_position: int
  strategy_weights: dict[str, float]
```

### VO6: ReasoningInputPayload (JSONB)
```
TypedDict:
  emotion_analysis_snapshot: dict
  scenario_snapshot: dict
  prompt_text_snapshot: str
  place_candidates: list[dict]
  user_preferences: dict | None
  model_name: str
  model_parameters: dict
```

### VO7: ReasoningOutputPayload (JSONB)
```
TypedDict:
  raw_llm_response: str
  parsed_recommendations: list[dict]
  motivation_message: str
  token_usage_prompt: int
  token_usage_completion: int
  token_usage_total: int
  finish_reason: str
  model_version: str
```

### VO8: InteractionEventData (JSONB)
```
TypedDict:
  entity_id: int
  entity_type: str
  action: str
  previous_state: str
  new_state: str
  duration_ms: int
  error_message: str
  metadata: dict
```

---

## State Transitions

### EmotionSession Lifecycle
```
                  ┌──────────┐
                  │ created  │
                  └────┬─────┘
                       │ update_status(ANALYZING)
                       ▼
                  ┌──────────┐
                  │analyzing │ ← EmotionSnapshot created before this
                  └────┬─────┘
                       │ update_status(REASONING) [after AI emotion analysis]
                       ▼
                  ┌──────────┐
                  │reasoning │ ← EmotionAnalysis persisted
                  └────┬─────┘
                       │ update_status(GENERATING) [after scenario build]
                       ▼
                  ┌───────────┐
                  │generating │ ← Scenario persisted
                  └──┬────┬───┘
                     │    │
        update_status│    │ update_status
        (COMPLETED)  │    │ (FAILED)
                     ▼    ▼
              ┌──────┐  ┌──────┐
              │compl.│  │failed│
              └──────┘  └──────┘
```

**Valid transitions:**
| From | To | Trigger |
|---|---|---|
| `created` | `analyzing` | Pipeline step 3 start |
| `analyzing` | `reasoning` | Emotion analysis complete |
| `reasoning` | `generating` | Scenario build complete |
| `generating` | `completed` | Recommendation + motivation complete |
| `any` | `failed` | Exception in any pipeline step |

### Recommendation Lifecycle
```
generated → delivered → viewed → acted_on
                                  ↘ expired
                           ↘ failed
```

### FeedbackStatus Lifecycle
```
pending → submitted
     ↘ expired
```

---

## Emotion Taxonomy (From Scenario Rule Engine)

### Primary Emotions Recognized
| Label | Category | Scenario Mapping |
|---|---|---|
| `tired` | Low energy | evening/night → `tired_evening` → `emotional_comfort` |
| `exhausted` | Low energy | evening/night → `tired_evening` → `emotional_comfort` |
| `anxious` | High stress | → `anxiety_relief` → `energy_match` |
| `stressed` | High stress | → `anxiety_relief` → `energy_match` |
| `overwhelmed` | High stress | → `anxiety_relief` → `energy_match` |
| `lonely` | Social need | → `social_need` → `social_connection` |
| `sad` | Social need | → `social_need` → `social_connection` |
| `bored` | Exploration | → `exploration` → `solo_explore` |
| `restless` | Exploration | → `exploration` → `solo_explore` |
| `frustrated` | Emotional release | → `emotional_release` → `emotional_comfort` |
| `angry` | Emotional release | → `emotional_release` → `emotional_comfort` |
| `neutral` | General | → `general_outing` → `emotional_comfort` |
| *(other)* | General | → `general_outing` → `emotional_comfort` |

### Recommendation Strategies
| Strategy | Used When | Place Types |
|---|---|---|
| `emotional_comfort` | Tired, frustrated, angry, general | cafe, park, bookstore, restaurant |
| `energy_match` | Anxious, stressed, overwhelmed | gym, cinema, nature |
| `social_connection` | Lonely, sad | cafe, bar, community space |
| `solo_explore` | Bored, restless | bookstore, market, museum |

---

## Pydantic Schemas (API Contract)

### Request
```python
class AnalyzeRequest(BaseModel):
    text: str  # min_length=1, max_length=2000
```

### Response
```python
class AnalyzeResponse(BaseModel):
    session_id: str                    # UUID (public_id)
    emotion_analysis: EmotionAnalysisResponse
    scenario_reasoning: ScenarioResponse
    recommendation: RecommendationResponse
    motivation_message: str

class EmotionAnalysisResponse(BaseModel):
    primary_emotion: str
    primary_emotion_label: str
    secondary_emotion: str | None
    secondary_emotion_label: str | None
    intensity: float                   # [0.0, 1.0]
    valence: float | None              # [-1.0, 1.0]
    arousal: float | None              # [0.0, 1.0]
    confidence: float                  # [0.0, 1.0]
    potential_needs: dict | list | None

class ScenarioResponse(BaseModel):
    scenario_type: str
    scenario_context: dict
    recommendation_strategy: str
    strategy_reasoning: str | None
    context_confidence: float | None

class RecommendationResponse(BaseModel):
    strategy_used: str
    total_items: int
    items: list[RecommendationItemResponse]

class RecommendationItemResponse(BaseModel):
    ranking_position: int
    reason: str
    emotion_match_score: float
    scenario_fit_score: float
    confidence: float
```

---

## Exception Hierarchy

```
Exception
  └── GoNowException (code, message, status_code)
        ├── SessionNotFoundError   (404)
        ├── AIAnalysisError        (502)
        ├── AIRecommendationError  (502)
        ├── AISchemaError          (502)
        └── ValidationError        (422)
```
