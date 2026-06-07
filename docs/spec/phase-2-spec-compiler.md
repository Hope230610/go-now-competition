# Phase 2: Spec Compiler Design

## Compiler Overview

The Spec Compiler transforms declarative Spec definitions into runtime artifacts that the AI Execution Pipeline consumes. It runs at startup and whenever Spec files change.

```
INPUT (Spec YAML files)              OUTPUT (Runtime Artifacts)
┌──────────────────┐                ┌──────────────────────┐
│ Emotion Taxonomy │──┐             │ Compiled Prompts     │
│ Scenario Rules   │  │             │ (ready-to-render)    │
│ Recommendation   │──┼── COMPILE ──│                      │
│   Rules          │  │             │ AI Input Schemas     │
│ AI Behavior      │──┘             │ (Pydantic models)    │
│   Kernel         │                │                      │
└──────────────────┘                │ AI Output Schemas    │
                                    │ (Pydantic models)    │
                                    │                      │
                                    │ Reasoning Templates  │
                                    │ (step-by-step guides)│
                                    └──────────────────────┘
```

## Transformation Rules

### Rule 1: Emotion Taxonomy → Prompt Vocabulary + Output Schema

**Input:** `spec/core/emotion_taxonomy.yaml`

```yaml
# Emotion Taxonomy Spec Structure
emotions:
  categories:
    - id: fatigue
      labels: ["疲惫", "累", "好累", "没精神", "困"]
      prompt_vocabulary: "身体疲惫、精神倦怠"
      intensity_range: [3, 8]
      compatible_scenarios: [rest, nature, cafe]
      
    - id: stress
      labels: ["压力大", "焦虑", "紧张", "烦躁"]
      prompt_vocabulary: "精神压力、焦虑紧张"
      intensity_range: [4, 9]
      compatible_scenarios: [nature, exercise, meditation]
      
    - id: boredom
      labels: ["无聊", "没意思", "闲得慌", "闷"]
      prompt_vocabulary: "百无聊赖、渴望新鲜感"
      intensity_range: [2, 7]
      compatible_scenarios: [adventure, social, creative]
      
    - id: sadness
      labels: ["难过", "失落", "心情不好", "伤心"]
      prompt_vocabulary: "情绪低落、内心伤感"
      intensity_range: [3, 8]
      compatible_scenarios: [comfort, nature, creative]
      
    - id: excitement
      labels: ["兴奋", "开心", "心情好", "想出去浪"]
      prompt_vocabulary: "兴致高涨、充满期待"
      intensity_range: [5, 10]
      compatible_scenarios: [adventure, social, celebration]
      
    - id: loneliness
      labels: ["孤独", "一个人", "想找人", "寂寞"]
      prompt_vocabulary: "独处寂寞、渴望连接"
      intensity_range: [3, 8]
      compatible_scenarios: [social, cafe, community]
      
    - id: restlessness
      labels: ["坐不住", "想动", "待不住", "心烦"]
      prompt_vocabulary: "焦躁不安、渴望行动"
      intensity_range: [4, 8]
      compatible_scenarios: [exercise, adventure, nature]

  intensity:
    scale: [1, 10]
    semantics:
      low: [1, 3]    # 轻微
      medium: [4, 6]  # 中等
      high: [7, 8]    # 强烈
      extreme: [9, 10] # 极端

  # Validation constraints
  constraints:
    max_emotions_per_analysis: 1
    primary_emotion_required: true
    secondary_emotion_optional: true
    intensity_must_be_integer: true
```

**Output Artifacts:**

1. **Prompt Vocabulary Map** (for Prompt Compiler):
```python
EMOTION_PROMPT_VOCABULARY = {
    "fatigue": "身体疲惫、精神倦怠",
    "stress": "精神压力、焦虑紧张",
    # ... all categories
}
```

2. **Emotion Analysis Output Schema** (for Schema Compiler):
```python
class EmotionAnalysisOutput(BaseModel):
    primary_emotion: Literal["fatigue", "stress", "boredom", "sadness",
                              "excitement", "loneliness", "restlessness"]
    secondary_emotion: Optional[Literal[...]] = None
    intensity: int = Field(ge=1, le=10)
    raw_labels_matched: list[str] = Field(max_length=5)
    confidence: float = Field(ge=0.0, le=1.0)
    schema_version: str = "v1"
```

---

### Rule 2: Scenario Rules → Rule Engine Config + Prompt Context

**Input:** `spec/core/scenario_rules.yaml`

```yaml
scenarios:
  types:
    - id: rest
      description: "安静休息型场景"
      prompt_context: "需要安静、放松、低刺激的环境"
      places: ["公园长椅", "咖啡厅角落", "书店", "河边"]
      
    - id: nature
      description: "自然疗愈型场景"
      prompt_context: "在自然环境中获得平静与恢复"
      places: ["公园", "山间步道", "湖边", "植物园"]
      
    - id: cafe
      description: "咖啡厅沉浸型场景"
      prompt_context: "温暖舒适的室内空间，适合独处或轻社交"
      places: ["咖啡厅", "茶馆", "甜品店"]
      
    - id: exercise
      description: "运动释放型场景"
      prompt_context: "通过身体运动释放压力和负面情绪"
      places: ["健身房", "跑道", "游泳馆", "攀岩馆"]
      
    - id: social
      description: "社交连接型场景"
      prompt_context: "与人互动获得情感连接和归属感"
      places: ["朋友聚会", "桌游吧", "密室逃脱", "运动场馆"]
      
    - id: adventure
      description: "探索冒险型场景"
      prompt_context: "新鲜体验打破日常，满足好奇心"
      places: ["新开的店", "市集", "展览", "城市漫步路线"]
      
    - id: creative
      description: "创作表达型场景"
      prompt_context: "通过创造活动获得心流和成就感"
      places: ["手工工作室", "画室", "音乐空间", "摄影"]
      
    - id: comfort
      description: "温暖治愈型场景"
      prompt_context: "被温暖包裹，获得安全感和安慰"
      places: ["家附近小店", "宠物咖啡", "温泉", "老街区"]

  time_rules:
    morning:
      range: "06:00-11:59"
      preferred: [nature, exercise, cafe]
    afternoon:
      range: "12:00-17:59"
      preferred: [adventure, social, creative]
    evening:
      range: "18:00-22:59"
      preferred: [cafe, rest, comfort]
    night:
      range: "23:00-05:59"
      preferred: [rest, comfort]
      note: "深夜场景需特别注意安全建议"

  # Mapping: emotion → best-fit scenarios
  emotion_scenario_mapping:
    fatigue: [rest, cafe, nature]
    stress: [nature, exercise, rest]
    boredom: [adventure, social, creative]
    sadness: [comfort, nature, creative]
    excitement: [adventure, social, celebration]
    loneliness: [social, cafe, community]
    restlessness: [exercise, adventure, nature]
```

**Output Artifacts:**

1. **Rule Engine Configuration:**
```python
SCENARIO_RULES = {
    "emotion_to_scenarios": {
        "fatigue": ["rest", "cafe", "nature"],
        "stress": ["nature", "exercise", "rest"],
        # ...
    },
    "time_preferences": {
        "morning": ["nature", "exercise", "cafe"],
        # ...
    }
}
```

2. **Scenario Reasoning Output Schema:**
```python
class ScenarioOutput(BaseModel):
    scenario_type: Literal["rest", "nature", "cafe", "exercise",
                           "social", "adventure", "creative", "comfort"]
    strategy: str  # human-readable reasoning
    time_context: str  # "morning" | "afternoon" | "evening" | "night"
    confidence: float = Field(ge=0.0, le=1.0)
    matched_rules: list[str]
    schema_version: str = "v1"
```

---

### Rule 3: Recommendation Rules → Prompt Constraints + Output Schema

**Input:** `spec/core/recommendation_rules.yaml`

```yaml
recommendations:
  constraints:
    max_items: 3
    min_items: 1
    required_fields:
      - title
      - description
      - reason
      - location_name
      - activity_type
      - estimated_time
      - motivation_message
    
    # Content rules
    title_max_length: 20
    description_max_length: 100
    reason_max_length: 80
    motivation_max_length: 60
    
    # Variety rules
    must_be_distinct_types: true  # 每个推荐必须是不同类型
    no_duplicate_locations: true
    
    # Quality rules
    reason_must_reference_emotion: true  # reason必须关联用户情绪
    motivation_must_be_actionable: true   # motivation必须是可行动的
    estimated_time_must_be_realistic: true  # 时间估计要合理
    
    # Safety rules
    no_alcohol_recommendation_when_high_intensity_negative: true
    no_late_night_outdoor_alone: true
    no_expensive_recommendation_without_qualified: true

  activity_types:
    - "咖啡"
    - "户外"
    - "运动"
    - "美食"
    - "文化"
    - "社交"
    - "手工"
    - "阅读"
    - "展览"
    - "漫步"

  output_format:
    language: "zh-CN"
    tone: "warm"  # warm | neutral | energetic
```

**Output Artifacts:**

1. **Prompt Constraint Block:**
```python
RECOMMENDATION_PROMPT_CONSTRAINTS = {
    "max_items": 3,
    "required_fields": [...],
    "variety_rules": {"must_be_distinct_types": True},
    "quality_rules": {
        "reason_must_reference_emotion": True,
        "motivation_must_be_actionable": True,
    },
    "safety_rules": {...}
}
```

2. **Recommendation Output Schema:**
```python
class RecommendationItemOutput(BaseModel):
    title: str = Field(max_length=20)
    description: str = Field(max_length=100)
    reason: str = Field(max_length=80)
    location_name: str
    activity_type: Literal["咖啡", "户外", "运动", "美食", "文化",
                           "社交", "手工", "阅读", "展览", "漫步"]
    estimated_time: str
    motivation_message: str = Field(max_length=60)

class RecommendationOutput(BaseModel):
    items: list[RecommendationItemOutput] = Field(min_length=1, max_length=3)
    schema_version: str = "v1"
```

---

### Rule 4: AI Behavior Kernel → Controller Config + Validation Rules

**Input:** `spec/core/ai_behavior_kernel.yaml`

```yaml
ai_behavior:
  tone_policy:
    required:
      - "温和"
      - "克制"
      - "有陪伴感"
    forbidden:
      - "说教"
      - "鸡汤"
      - "过度心理咨询化"
      - "油腻"
      - "强迫用户行动"
    language: "zh-CN"
    persona: "你是一个温暖、克制、有陪伴感的朋友"
    
  recommendation_constraints:
    max_items: 3
    must_include_reasoning: true
    must_be_diverse: true
    
  explanation_requirement:
    emotion_analysis: "必须包含情绪标签和强度分析"
    recommendation: "每个推荐必须说明为什么适合用户当前状态"
    motivation: "必须是温和鼓励，不能是命令"
    
  anti_manipulation_rules:
    - "不得使用恐惧诉求推动行动"
    - "不得夸大推荐地点的好处"
    - "不得贬低用户当前状态"
    - "不得使用紧急感制造焦虑"
    - "不得推荐用户明显负担不起的消费"
    
  no_coercion_policy:
    - "用户有权不做任何推荐"
    - "推荐是建议，不是指令"
    - "motivation_message必须是鼓励语气"
    - "如果用户说不想出门，应尊重并提供室内替代"
    
  schema_strict_output:
    all_outputs_must_be_json: true
    all_outputs_must_have_schema_version: true
    missing_fields_get_defaults: true
```

**Output Artifacts:**

1. **AI Behavior Controller Config:**
```python
AI_BEHAVIOR_CONFIG = {
    "tone_policy": {
        "required_traits": ["温和", "克制", "有陪伴感"],
        "forbidden_traits": ["说教", "鸡汤", "过度心理咨询化", "油腻"],
    },
    "anti_manipulation_rules": [...],
    "no_coercion_policy": [...],
}
```

2. **Motivation Message Validation Schema:**
```python
class MotivationMessageOutput(BaseModel):
    message: str = Field(max_length=60)
    tone_check_passed: bool  # validated by controller
    coercion_check_passed: bool  # validated by controller
    schema_version: str = "v1"
```

---

## Prompt Compiler Specification

### Input: Spec YAML → Output: Compiled Prompts

The Prompt Compiler takes Spec definitions and produces structured prompt templates that can be rendered at runtime with user data.

### Compilation Pipeline

```
Spec YAML
  │
  ├──→ Load Emotion Taxonomy
  │     ├── Extract prompt vocabulary
  │     └── Extract emotion labels for enumeration
  │
  ├──→ Load Scenario Rules
  │     ├── Extract scenario descriptions
  │     └── Extract time-context mappings
  │
  ├──→ Load Recommendation Rules
  │     ├── Extract activity types
  │     ├── Extract constraints
  │     └── Extract output field requirements
  │
  ├──→ Load AI Behavior Kernel
  │     ├── Extract tone instructions
  │     ├── Extract anti-manipulation rules
  │     └── Extract output format requirements
  │
  └──→ Compose Prompts
        ├── Emotion Analysis Prompt
        │   = persona + emotion_taxonomy + output_format + user_input
        │
        ├── Recommendation Prompt
        │   = persona + emotion_context + scenario_context
        │     + recommendation_constraints + output_format
        │
        └── Motivation Prompt
            = persona + tone_rules + anti_manipulation
              + all_context + output_format
```

### Compiled Prompt Structure

```python
@dataclass
class CompiledPrompt:
    name: str                    # "emotion_analysis" | "recommendation" | "motivation"
    version: str                 # from spec version
    template: str                # full prompt template with {{placeholders}}
    required_variables: list[str]  # ["user_input"] for emotion, etc.
    output_schema: type          # Pydantic model class
    constraints: dict            # validation rules from spec
    compiled_at: datetime        # when it was compiled
    spec_hash: str               # hash of input spec files for change detection
```

### Determinism Requirement

The Prompt Compiler MUST be deterministic:
- Same Spec YAML → Same compiled prompt (character-for-character)
- No random elements, no timestamps in prompt text
- Version is from Spec, not compilation time
- All placeholders use `{{variable_name}}` format

---

## Mapping Tables

### Emotion → Scenario Mapping

| Emotion | Primary Scenarios | Time Preference |
|---------|-------------------|-----------------|
| fatigue | rest, cafe, nature | anytime (prefer evening/night) |
| stress | nature, exercise, rest | morning (exercise), evening (rest) |
| boredom | adventure, social, creative | afternoon |
| sadness | comfort, nature, creative | afternoon (cafe), evening (home) |
| excitement | adventure, social, celebration | afternoon, evening |
| loneliness | social, cafe, community | afternoon, evening |
| restlessness | exercise, adventure, nature | morning, afternoon |

### Scenario → Prompt Context Mapping

| Scenario | Prompt Context Keywords | Place Examples |
|----------|------------------------|----------------|
| rest | 安静、放松、低刺激 | 公园长椅、书店、河边 |
| nature | 自然、疗愈、恢复 | 公园、山间、植物园 |
| cafe | 温暖、舒适、独处 | 咖啡厅、茶馆 |
| exercise | 运动、释放、活力 | 健身房、跑道、游泳馆 |
| social | 互动、连接、归属 | 朋友聚会、桌游 |
| adventure | 新鲜、探索、打破日常 | 新店、市集、展览 |
| creative | 创造、心流、表达 | 手工室、画室 |
| comfort | 温暖、安全、治愈 | 小店、宠物咖啡 |

### Safety Rule → Prompt Injection Mapping

| Rule | Prompt Instruction | Validation |
|------|-------------------|------------|
| No alcohol for high-intensity negative | "不要推荐饮酒相关的活动" | Check recommendation content |
| No late-night outdoor alone | "深夜不推荐独自户外活动" | Check time + recommendation type |
| No expensive without qualification | "不要推荐高消费场所，除非用户明确表示" | Check recommendation cost level |
| No coercion | "你的角色是建议者，不是决策者" | Check motivation message tone |
