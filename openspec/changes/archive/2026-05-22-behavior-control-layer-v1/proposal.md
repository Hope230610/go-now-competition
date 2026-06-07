# Proposal: Behavior Control Layer v1

> 将 Go Now 从「推荐系统」升级为「行为干预系统」

---

## 1. 问题陈述

当前系统存在一个根本性的假设缺陷：

```
当前假设：每个用户请求都应产生一个推荐。
实际问题：对于 frozen 状态的用户，系统反复生成无法转化的推荐，
         训练用户忽略系统输出，损害长期信任。
```

行为数据（`UserBehaviorState`）已经存在，但仅用于：
- 计算状态标签（frozen/resistant/activated/...）
- 注入 motivation prompt 的文本上下文

**这些信号从未用于控制 pipeline 的执行路径。**

### 核心转变

```
当前：Emotion → Scenario → Recommendation → Motivation
                   （所有用户走相同路径）

目标：Emotion → Behavior Assessment → Policy Decision → Branching Response
                   （不同行为状态走不同路径）
```

---

## 2. 系统架构总览

### 2.1 端到端数据流

```
┌──────────────────────────────────────────────────────────────────────┐
│                        Behavior Control Layer v1                     │
│                                                                      │
│  ┌─────────┐    ┌──────────┐    ┌──────────┐    ┌────────────────┐  │
│  │  User   │───▶│ Emotion  │───▶│ Behavior │───▶│ Policy Engine  │  │
│  │  Input  │    │ Analysis │    │ Prob.    │    │                │  │
│  └─────────┘    │ (Step 1) │    │ Estimator│    └───┬────┬───┬──┘  │
│                 └──────────┘    │ (NEW)    │        │    │   │      │
│                                 └──────────┘        │    │   │      │
│                                                     ▼    ▼   ▼      │
│                                           ┌────────┐ ┌──┐ ┌──────┐  │
│                                           │gentle  │ │  │ │no_   │  │
│                                           │_push   │ │..│ │action│  │
│                                           └───┬────┘ └┬─┘ └──┬───┘  │
│                                               │       │      │      │
│                                               ▼       ▼      ▼      │
│                                    ┌──────────────────────────────┐ │
│                                    │   Intervention Strength      │ │
│                                    │   Calibration (Intervention  │ │
│                                    │   Dial)                      │ │
│                                    └──────────────┬───────────────┘ │
│                                                   │                 │
│                                                   ▼                 │
│                              ┌──────────────────────────────────┐   │
│                              │     Execution Branch             │   │
│                              │                                  │   │
│                              │  Full Path:                      │   │
│                              │    Scenario → Archetype →        │   │
│                              │    Expression → Motivation       │   │
│                              │                                  │   │
│                              │  Light Path:                     │   │
│                              │    Empathy Expression →          │   │
│                              │    Soft Acknowledgment           │   │
│                              │                                  │   │
│                              │  Silent Path:                    │   │
│                              │    Presence Anchor only          │   │
│                              └──────────────────────────────────┘   │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │              Multi-Policy Experiment Engine                   │    │
│  │  (Policy variant assignment → outcome tracking → analysis)   │    │
│  └──────────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.2 Pipeline 路径分支图

```
输入: User Text
  │
  ▼
[Pre-flight] Injection Detection → Crisis Detection
  │                                   │ (CRISIS) → 直接返回热线
  ▼
[Step 1] Emotion Analysis (LLM)
  │
  ▼
[Step 1.5] Cognitive Resolution
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│  [Step 2.0] Behavior Probability Estimator  ◀── NEW INSERTION   │
│                                                                 │
│  Input: EmotionAnalysis + UserBehaviorState + Context           │
│  Output: BehaviorProbability {                                  │
│    p_go_out: float,          // 0.0-1.0                        │
│    p_stay_home: float,       // 0.0-1.0                        │
│    p_delay_action: float,    // 0.0-1.0                        │
│    confidence: float,        // 信号可信度                       │
│    signal_quality: str,      // "cold_start" | "low" | "high"  │
│  }                                                              │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│  [Step 2.1] Policy Engine  ◀── NEW                              │
│                                                                 │
│  Input: BehaviorProbability + UserBehaviorState + Experiment    │
│  Output: PolicyDecision {                                       │
│    policy: str,               // intervention policy name       │
│    strength: float,           // 0.0-1.0 (Intervention Dial)    │
│    reasoning: str,            // decision rationale (for trace) │
│    policy_source: str,        // "rule" | "experiment"          │
│  }                                                              │
│                                                                 │
│  Policy Table:                                                  │
│  ┌────────────────┬──────────────────────────────────────────┐  │
│  │ State          │ Default Policy                           │  │
│  ├────────────────┼──────────────────────────────────────────┤  │
│  │ frozen         │ empathy_only (strength: 0.3)            │  │
│  │ frozen+good    │ gentle_push (strength: 0.5)             │  │
│  │ resistant      │ memory_reinforce (strength: 0.6)        │  │
│  │ resistant+mom↑ │ neutral_suggestion (strength: 0.7)      │  │
│  │ activated      │ direct_suggestion (strength: 0.8)       │  │
│  │ exploratory    │ adventure_prompt (strength: 0.7)        │  │
│  │ overloaded     │ reduce_density (strength: 0.4)          │  │
│  │ recovering     │ milestone_acknowledge (strength: 0.6)   │  │
│  └────────────────┴──────────────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
                ┌───────────┴────────────┐
                │                        │
        Policy ≠ no_action       Policy = no_action
                │                        │
                ▼                        ▼
┌──────────────────────────┐  ┌────────────────────────┐
│ [Step 2.5+] Full Path    │  │ Silent Path            │
│                          │  │                        │
│ Constraint Gate          │  │ Presence Anchor only:  │
│ Archetype Selection      │  │  "今天好好休息。"      │
│ Scoring Rerank           │  │                        │
│ (policy-conditioned)     │  │ Skip: Scenario,        │
│                          │  │ Archetype, Expression, │
│ [Step 3] Expression Gen  │  │ Scoring, Place Lookup  │
│ (policy-conditioned)     │  │                        │
│                          │  │ Record: policy,        │
│ [Step 4] Motivation Gen  │  │ probability, strength  │
│ (policy-conditioned)     │  └────────────────────────┘
└──────────────────────────┘
```

---

## 3. 模块清单与依赖关系

### 3.1 新增模块

| 模块 | 路径 | 职责 | 依赖 |
|------|------|------|------|
| BehaviorProbabilityEstimator | `app/services/behavior/probability_estimator.py` | 计算 P(go_out), P(stay_home), P(delay_action) | UserBehaviorState, EmotionAnalysisOutput |
| PolicyEngine | `app/services/behavior/policy_engine.py` | 根据概率+状态选择干预策略 | BehaviorProbability, UserBehaviorState, ExperimentVariant |
| PolicyRegistry | `app/services/behavior/policy_registry.py` | 策略定义、状态→策略映射表、强度参数 | 无外部依赖 |
| InterventionDial | `app/services/behavior/intervention_dial.py` | 根据策略+上下文校准干预强度 | PolicyDecision, PipelineContext |
| BehaviorPolicyAudit | `app/services/behavior/policy_audit.py` | 策略决策的可解释性追踪 | PolicyDecision, BehaviorProbability |
| BehaviorProbability | `app/schemas/behavior.py` | Pydantic schema: BehaviorProbability, PolicyDecision, InterventionProfile | 无 |
| UserBehaviorPolicyLog | `app/models/behavior/behavior_policy_log.py` | 每次请求的策略决策记录表 | Base |
| PolicyExperimentConfig | 扩展现有 `ExperimentConfig` | 多策略实验配置 | ExperimentConfig |

### 3.2 改造模块

| 模块 | 改造内容 | 影响范围 |
|------|---------|---------|
| `SpecBoundAIPipeline` | 插入 Step 2.0 (概率估算) + Step 2.1 (策略选择)，重构 Step 2.5-4 为条件分支 | pipeline 执行路径 |
| `PipelineContext` | 新增字段: `behavior_probability`, `policy_decision`, `intervention_profile` | 所有读取 context 的模块 |
| `PipelineResult` | 新增字段: `intervention_policy`, `policy_reasoning` | API response |
| `PipelineAdapter` | 传递 experiment variant 给 pipeline，记录策略决策 | session flow |
| `ScoringService` | 根据 `intervention_profile.strength` 调整权重 | scoring |
| `_wrap_expression_llm` | 注入 policy 类型和强度到 prompt | expression generation |
| `_wrap_motivation_llm` | 注入 policy + intervention strength 到 prompt | motivation generation |
| `AnalyzeResponse` | 新增 `intervention_policy` + `intervention_strength` 字段 | API schema |
| `ExperimentService` | 支持多策略 variant (非二元) | experiment |
| `UserBehaviorState` | 新增 `last_policy` 字段 | behavior model |
| `BehaviorAggregator` | 新增 `compute_fatigue_level()`, `compute_recency_decay()` | behavior computation |

### 3.3 不变模块

| 模块 | 原因 |
|------|------|
| CrisisDetector | 安全层独立于行为层 |
| InjectionDetector | 安全层独立于行为层 |
| EmotionAnalysis Step | 情绪分析在行为评估之前，无需修改 |
| CognitiveResolution Step | 认知解析独立 |
| PlaceLookup / NearbySearch | 地点查询在行为评估之后，不受影响 |
| Identity system | 身份系统独立 |
| MemoryService | 记忆读取独立，仅被新模块调用 |

---

## 4. 核心模块设计

### 4.1 BehaviorProbabilityEstimator

```python
# app/services/behavior/probability_estimator.py

class BehaviorProbabilityEstimator:
    """从 Emotion + BehaviorState 计算行为概率。
    
    策略: 规则化 + 加权评分 (非 ML 模型)。
    MVP 阶段使用启发式; 后续可用累计数据训练 logistic regression。
    """
    
    def estimate(
        self,
        emotion: EmotionAnalysisOutput,
        behavior_state: UserBehaviorState | None,
        context: PipelineContext,
    ) -> BehaviorProbability:
        ...
```

**概率计算逻辑：**

```
Base P(go_out) = success_signal × 0.4

Modifiers (相加):
  + emotion.valence_positive × 0.15      // 正面情绪提升出门概率
  + momentum_positive × 0.10             // 正向趋势提升
  - resistance_level × 0.20             // 抵抗度降低出门概率
  + recency_bonus                        // 最近一次出门的衰减奖励
  + pattern_match_bonus                  // 当前情绪匹配历史成功模式

Modifiers (相乘):
  × time_of_day_factor                   // 时段系数 (0.7-1.0)
  × activation_capacity                  // 行动容量

P(stay_home) = 1.0 - P(go_out) - P(delay_action)  // 归一化
P(delay_action) = base_delay + fatigue_factor × 0.1  // 基线 ~0.1

Signal Quality:
  cold_start: < 2 feedbacks → confidence = 0.3
  low:        2-5 feedbacks → confidence = 0.5
  high:       > 5 feedbacks → confidence = 0.8
```

**新增行为信号（需 BehaviorAggregator 扩展）：**

```python
# 新增到 BehaviorAggregator:
def compute_fatigue_level(feedbacks: list[dict]) -> float:
    """疲劳度: 近期高情绪强度 + 低满意度 → 高疲劳"""
    ...

def compute_recency_decay(last_outing_at: datetime | None) -> float:
    """新鲜度衰减: 距上次出门越久, 回归基线概率越高"""
    # 0-3天: 1.0, 4-7天: 0.8, 8-14天: 0.6, 14+天: 0.5
    ...
```

### 4.2 PolicyEngine

```python
# app/services/behavior/policy_engine.py

INTERVENTION_POLICIES = {
    "empathy_only": {
        "description": "仅情绪共鸣, 不推荐任何行动",
        "skip_steps": ["scenario", "archetype", "scoring", "expression", "place_lookup"],
        "motivation_style": "warm_presence",
        "default_strength": 0.3,
    },
    "gentle_push": {
        "description": "轻推: 提供一个低压力建议",
        "skip_steps": [],
        "motivation_style": "gentle_suggestion",
        "default_strength": 0.5,
        "max_recommendations": 1,  // 最多推荐 1 个地点
    },
    "memory_reinforce": {
        "description": "利用历史成功记忆强化行动意愿",
        "skip_steps": [],
        "motivation_style": "memory_anchored",
        "default_strength": 0.6,
        "inject_memory": True,
    },
    "neutral_suggestion": {
        "description": "中性推荐, 正常 pipeline",
        "skip_steps": [],
        "motivation_style": "neutral",
        "default_strength": 0.7,
    },
    "direct_suggestion": {
        "description": "直接推荐, 可包含多个地点",
        "skip_steps": [],
        "motivation_style": "encouraging",
        "default_strength": 0.8,
        "max_recommendations": 3,
    },
    "adventure_prompt": {
        "description": "鼓励探索新事物",
        "skip_steps": [],
        "motivation_style": "adventurous",
        "default_strength": 0.7,
        "novelty_boost": 0.2,  // 提升 novelty 权重
    },
    "reduce_density": {
        "description": "降低信息密度, 简化推荐",
        "skip_steps": [],
        "motivation_style": "simplified",
        "default_strength": 0.4,
        "max_recommendations": 1,
    },
    "milestone_acknowledge": {
        "description": "认可进步, 强化正向行为",
        "skip_steps": [],
        "motivation_style": "celebratory",
        "default_strength": 0.6,
        "inject_memory": True,
    },
}

class PolicyEngine:
    """选择干预策略。
    
    优先级:
    1. Experiment override (如果用户在实验组, 使用实验策略)
    2. Rule-based mapping (behavior_state → policy)
    3. Probability-based override (极端概率触发 no_action)
    """
    
    def select_policy(
        self,
        probability: BehaviorProbability,
        behavior_state: UserBehaviorState | None,
        experiment_variant: str | None,
    ) -> PolicyDecision:
        ...
```

**选择逻辑：**

```
IF experiment_variant is set:
    → 使用 experiment 策略 (实验覆盖)
ELIF probability.p_go_out < 0.15 AND behavior_state == "frozen":
    → empathy_only
ELIF probability.p_go_out < 0.25:
    → gentle_push (strength: 0.3-0.5)
ELIF behavior_state == "frozen" AND emotion.valence > 0:
    → gentle_push (strength: 0.5, 抓住正面情绪窗口)
ELIF behavior_state == "resistant":
    → IF probability.confidence == "high" AND momentum > 0:
        → neutral_suggestion
      ELSE:
        → memory_reinforce
ELIF behavior_state == "activated":
    → direct_suggestion
ELIF behavior_state == "exploratory":
    → adventure_prompt
ELIF behavior_state == "overloaded":
    → reduce_density
ELIF behavior_state == "recovering":
    → milestone_acknowledge
ELSE:
    → neutral_suggestion (fallback)
```

### 4.3 InterventionDial

```python
# app/services/behavior/intervention_dial.py

class InterventionDial:
    """校准干预强度参数。
    
    将 policy + context 转化为具体的执行参数:
    - info_density: 信息密度 (1-3 条推荐)
    - empathy_weight: 情绪共鸣权重 (0.0-1.0)
    - action_weight: 行动推动权重 (0.0-1.0)
    - memory_weight: 记忆注入权重 (0.0-1.0)
    - pressure_ceiling: 压力上限 (禁止超过)
    """
    
    def calibrate(
        self,
        policy: PolicyDecision,
        emotion: EmotionAnalysisOutput,
        behavior_state: UserBehaviorState | None,
    ) -> InterventionProfile:
        ...
```

**InterventionProfile 输出：**

```python
@dataclass
class InterventionProfile:
    policy: str
    strength: float                    # 0.0-1.0
    info_density: int                  # 1-3 (推荐数量上限)
    empathy_weight: float              # 0.0-1.0
    action_weight: float               # 0.0-1.0
    memory_weight: float               # 0.0-1.0
    pressure_ceiling: float            # 最大允许压力值
    motivation_style: str              # 对应 prompt 模板
    skip_pipeline_steps: list[str]     # 需要跳过的步骤
    inject_memory: bool                # 是否注入记忆片段
    novelty_boost: float               # 新颖性加成 (0.0 = 无)
```

**强度校准规则：**

```
压力上限 (不可违反):
  frozen:     pressure_ceiling = 0.4
  resistant:  pressure_ceiling = 0.6
  activated:  pressure_ceiling = 0.8
  overloaded: pressure_ceiling = 0.3  // 降低压力

疲劳度调整:
  IF fatigue > 0.7:
    empathy_weight += 0.2
    action_weight -= 0.2
    info_density = max(1, info_density - 1)

情绪强度调整:
  IF emotion.intensity > 8:
    empathy_weight += 0.15
    action_weight -= 0.15
```

### 4.4 BehaviorPolicyLog (新模型)

```python
# app/models/behavior/behavior_policy_log.py

class BehaviorPolicyLog(Base, ImmutableMixin):
    """每次请求的策略决策记录。
    
    用于:
    1. 策略效果归因
    2. Multi-Policy Experiment 分析
    3. 未来 RL 训练数据
    """
    __tablename__ = "behavior_policy_logs"
    
    id                  = Column(BigInteger, primary_key=True)
    session_id          = Column(BigInteger, ForeignKey("emotion_sessions.id"))
    user_id             = Column(BigInteger, ForeignKey("users.id"))
    
    # 行为概率快照
    p_go_out            = Column(Float)
    p_stay_home         = Column(Float)
    p_delay_action      = Column(Float)
    probability_confidence = Column(Float)
    signal_quality      = Column(String(20))    # cold_start/low/high
    
    # 策略决策
    policy              = Column(String(30))     # empathy_only/gentle_push/...
    policy_source       = Column(String(20))     # rule/experiment
    strength            = Column(Float)          # 0.0-1.0
    
    # 行为状态快照
    behavior_state      = Column(String(30))     # frozen/resistant/...
    momentum            = Column(Float)
    resistance_level    = Column(Float)
    activation_capacity = Column(Float)
    success_signal      = Column(Float)
    fatigue_level       = Column(Float)
    
    # 情绪快照
    emotion_primary     = Column(String(30))
    emotion_intensity   = Column(Float)
    emotion_valence     = Column(Float)
    
    # 实验上下文
    experiment_id       = Column(String(100))
    experiment_variant  = Column(String(50))
    
    # 执行信息
    pipeline_path       = Column(String(20))     # full/light/silent
    steps_skipped       = Column(ARRAY(String))  # 被跳过的步骤
    
    # 结果 (延迟写入, 等待 feedback)
    went_outcome        = Column(Boolean, nullable=True)
    satisfaction        = Column(Integer, nullable=True)
    mood_after          = Column(String(20), nullable=True)
```

---

## 5. Pipeline 改造细节

### 5.1 当前 vs 改造后 Pipeline 对比

```
当前 Step 2.5-2.9:
  2.5 Constraint Gate
  2.7 Archetype Selection (deterministic top-1)
  2.8 Selection Trace
  2.9 Scoring Rerank

改造后:
  2.0 Behavior Probability Estimation    ← NEW
  2.1 Policy Engine                       ← NEW
  2.2 Intervention Strength Calibration   ← NEW
  
  ┌─ IF policy.skip_steps 包含 "scenario":
  │    → 跳到 Step 4 (presence anchor motivation)
  │
  └─ ELSE (full path):
      2.5 Constraint Gate                  (保留)
      2.7 Archetype Selection              (保留, 受 policy 调节)
      2.8 Selection Trace                  (保留)
      2.9 Scoring Rerank                   (改造: 受 intervention_profile 调节)
      3.0 Expression Generation            (改造: policy-conditioned prompt)
      3.5 Post-Pipeline Audit              (保留)
      4.0 Motivation Generation            (改造: policy-conditioned prompt)
```

### 5.2 PipelineContext 新增字段

```python
# 新增到 PipelineContext
behavior_probability: BehaviorProbability | None = None    # Step 2.0 输出
policy_decision: PolicyDecision | None = None              # Step 2.1 输出
intervention_profile: InterventionProfile | None = None     # Step 2.2 输出
```

### 5.3 PipelineResult 新增字段

```python
# 新增到 PipelineResult
intervention_policy: str | None = None       # "empathy_only" / "gentle_push" / ...
intervention_strength: float | None = None   # 0.0-1.0
policy_reasoning: str | None = None          # 决策理由 (for debug/trace)
```

### 5.4 ScoringService 改造

```python
# 当前: 固定权重
WEIGHTS = {
    "emotion_match": 0.30,
    "scenario_fit": 0.25,
    "history_boost": 0.00,
    "novelty": 0.10,
    "context_relevance": 0.15,
    "diversity": 0.20,
}

# 改造: 根据 intervention_profile 动态调整权重
def score_candidates(self, candidates, context, intervention_profile=None):
    weights = self._base_weights.copy()
    
    if intervention_profile:
        # memory_reinforce: 提升 history_boost
        if intervention_profile.memory_weight > 0.5:
            weights["history_boost"] = 0.15
        
        # adventure_prompt: 提升 novelty
        if intervention_profile.novelty_boost > 0:
            weights["novelty"] += intervention_profile.novelty_boost
        
        # reduce_density: 降低 diversity 重要性
        if intervention_profile.info_density <= 1:
            weights["diversity"] = 0.05
    
    ...
```

### 5.5 Expression Prompt 改造

当前 `recommendation_generation.txt` 是单一 prompt。

改造为 **policy-conditioned prompt 注入**:

```
// 新增 prompt 变量:
{{intervention_policy}}        // empathy_only / gentle_push / ...
{{intervention_strength}}      // 0.0-1.0
{{motivation_style}}           // warm_presence / gentle_suggestion / ...
{{max_recommendations}}        // 1 or 3
{{empathy_weight}}             // 0.0-1.0
{{action_weight}}              // 0.0-1.0

// empathy_only 模式下, expression 步骤完全跳过
// motivation prompt 模板新增 policy-aware 片段
```

### 5.6 Silent Path 实现

当 `policy = empathy_only` 且 `p_go_out < 0.15`:

```python
# 在 pipeline 中的分支逻辑
if policy_decision.policy == "empathy_only":
    # 跳过: scenario, archetype, scoring, expression, place_lookup
    # 直接生成: presence anchor motivation
    
    motivation = await self._generate_presence_anchor(
        emotion=emotion_output,
        behavior_state=context.user_behavior_state,
        context=context,
    )
    
    return PipelineResult(
        success=True,
        emotion_analysis=emotion_output,
        scenario=None,           # 跳过
        recommendation=None,     # 空
        motivation=motivation,   # 仅一个 presence anchor
        intervention_policy="empathy_only",
        ...
    )
```

**Silent Path 返回的 AnalyzeResponse:**

```json
{
  "session_id": "abc123",
  "emotion_analysis": { "primary_emotion": "疲惫", "intensity": 8, ... },
  "scenario_reasoning": null,
  "recommendations": [],
  "motivation_message": "今天看起来真的很累了。好好休息，不着急。",
  "intervention_policy": "empathy_only",
  "intervention_strength": 0.3,
  "pending_feedback": null,
  "runtime_mode": "normal"
}
```

---

## 6. API 适配

### 6.1 AnalyzeResponse 扩展 (向后兼容)

```python
class AnalyzeResponse(BaseModel):
    # === 现有字段 (不变) ===
    session_id: str
    emotion_analysis: EmotionAnalysisResponse
    scenario_reasoning: ScenarioResponse | None = None  # 改: 允许 None
    recommendations: list[RecommendationItemResponse]   # 不变
    motivation_message: str
    pending_feedback: PendingFeedbackContext | None = None
    decision_integrity: DecisionIntegrityResponse | None = None
    runtime_mode: str = "normal"
    crisis_resources: dict | None = None
    degraded: bool = False
    
    # === 新增字段 ===
    intervention_policy: str | None = None        # "empathy_only" / "gentle_push" / ...
    intervention_strength: float | None = None    # 0.0-1.0
    policy_reasoning: str | None = None           # debug: 决策理由
```

**向后兼容说明：**
- `recommendations` 保持 `list[RecommendationItemResponse]` 类型，空列表 = 无推荐
- `scenario_reasoning` 改为可选 (silent path 下为 null)
- 新增字段全部 nullable，旧客户端忽略即可

### 6.2 前端行为变更点

| 前端组件 | 当前行为 | 改造后行为 |
|---------|---------|----------|
| RecommendationCard | 始终渲染 | `recommendations` 为空时隐藏 |
| ScenarioBadge | 始终显示 | `scenario_reasoning` 为 null 时隐藏 |
| MotivationBubble | 始终显示 | 不变 |
| PolicyIndicator | 不存在 | 新增: 显示 `intervention_policy` (可选) |

---

## 7. 实验系统升级

### 7.1 从二元到多策略

当前实验: `Control | ToneShift` (二元)

改造为: Multi-Policy Experiment

```yaml
experiment_id: exp_behavior_policy_v1
variants:
  - name: "baseline"           # 当前系统 (always recommend)
    description: "Always produces full recommendation"
  - name: "empathy_mirror"     # 根据情绪强度调节
    description: "Matches intervention to emotion intensity"
  - name: "action_push"        # 偏向激活
    description: "Biases toward activation when possible"
  - name: "memory_reinforce"   # 记忆强化
    description: "Uses past success as primary motivator"
```

### 7.2 ExperimentService 改造

```python
# 当前返回:
{
    "experiment_id": str,
    "variant": str,           # "Control" | "ToneShift"
    "memory_injected": bool,
    "memory_surface": str,
}

# 改造为:
{
    "experiment_id": str,
    "variant": str,           # "baseline" | "empathy_mirror" | ...
    "policy_override": str | None,  # 实验策略覆盖 (None = 使用规则策略)
    "memory_injected": bool,
    "memory_surface": str,
}
```

### 7.3 实验效果指标

```python
# 从 BehaviorPolicyLog 汇总

metrics = {
    # 核心转化指标
    "go_out_rate": "went_outcome=True / total_sessions",
    "go_out_rate_by_state": "按 behavior_state 分组的转化率",
    "go_out_rate_by_policy": "按 policy 分组的转化率",
    
    # 行为变化指标
    "state_transition_rate": "state 变化频率 (e.g. frozen→resistant)",
    "momentum_delta": "avg(momentum_after - momentum_before)",
    "resistance_change": "avg(resistance_after - resistance_before)",
    
    # 干预响应指标
    "policy_switch_rate": "策略变化频率",
    "repeated_no_action_rate": "连续 empathy_only 比率 (过高=系统放弃用户)",
    
    # 满意度指标
    "avg_satisfaction": "平均满意度",
    "mood_improvement_rate": "mood_after ∈ {better, much_better} 比率",
    
    # 系统健康指标
    "recommendation_skip_rate": "跳过推荐的比率",
    "avg_pipeline_latency_ms": "平均 pipeline 耗时",
    "signal_quality_distribution": "cold_start/low/high 分布",
}
```

### 7.4 策略 × 状态 交叉分析

```
实验分析的核心矩阵:

              frozen  resistant  activated  exploratory  overloaded  recovering
baseline      ?       ?          ?          ?            ?           ?
empathy_      ?       ?          ?          ?            ?           ?
  mirror
action_push   ?       ?          ?          ?            ?           ?
memory_rein.  ?       ?          ?          ?            ?           ?

→ 每个单元格: (go_out_rate, satisfaction, state_transition_rate)
→ 找到: "对 frozen 用户, 哪个策略最有效?"
```

---

## 8. 数据库迁移

### 8.1 新增表

```sql
-- behavior_policy_logs: 策略决策审计日志
CREATE TABLE behavior_policy_logs (
    id                  BIGSERIAL PRIMARY KEY,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    session_id          BIGINT REFERENCES emotion_sessions(id),
    user_id             BIGINT REFERENCES users(id),
    
    -- 行为概率快照
    p_go_out            FLOAT,
    p_stay_home         FLOAT,
    p_delay_action      FLOAT,
    probability_confidence FLOAT,
    signal_quality      VARCHAR(20),
    
    -- 策略决策
    policy              VARCHAR(30) NOT NULL,
    policy_source       VARCHAR(20) NOT NULL DEFAULT 'rule',
    strength            FLOAT NOT NULL DEFAULT 0.5,
    
    -- 行为状态快照
    behavior_state      VARCHAR(30),
    momentum            FLOAT,
    resistance_level    FLOAT,
    activation_capacity FLOAT,
    success_signal      FLOAT,
    fatigue_level       FLOAT,
    
    -- 情绪快照
    emotion_primary     VARCHAR(30),
    emotion_intensity   FLOAT,
    emotion_valence     FLOAT,
    
    -- 实验
    experiment_id       VARCHAR(100),
    experiment_variant  VARCHAR(50),
    
    -- 执行
    pipeline_path       VARCHAR(20),
    steps_skipped       TEXT[],
    
    -- 结果 (延迟写入)
    went_outcome        BOOLEAN,
    satisfaction        INTEGER,
    mood_after          VARCHAR(20)
);

CREATE INDEX idx_bpl_user_id ON behavior_policy_logs(user_id);
CREATE INDEX idx_bpl_session_id ON behavior_policy_logs(session_id);
CREATE INDEX idx_bpl_policy ON behavior_policy_logs(policy);
CREATE INDEX idx_bpl_experiment ON behavior_policy_logs(experiment_id, experiment_variant);
```

### 8.2 修改表

```sql
-- user_behavior_state: 新增字段
ALTER TABLE user_behavior_state 
    ADD COLUMN last_policy VARCHAR(30),
    ADD COLUMN fatigue_level FLOAT DEFAULT 0.0,
    ADD COLUMN last_policy_at TIMESTAMPTZ;
```

---

## 9. 实现分层

### Phase 1: 核心行为决策 (预计 3-4 天)

```
1.1  BehaviorProbabilityEstimator
     - 基于现有 signals 的规则化概率估算
     - BehaviorProbability schema
     - 单元测试: 各种 behavior_state × emotion 组合

1.2  PolicyRegistry + PolicyEngine
     - 策略定义表
     - state → policy 映射规则
     - PolicyDecision schema

1.3  InterventionDial
     - InterventionProfile 生成
     - 强度校准规则
     - 压力上限约束

1.4  Pipeline Integration
     - PipelineContext 新增字段
     - Step 2.0/2.1/2.2 插入
     - Silent path 分支
```

### Phase 2: Prompt 改造 + API 适配 (预计 2-3 天)

```
2.1  Policy-conditioned prompts
     - 新增 empathy_only prompt template
     - 修改 motivation prompt 注入 policy 上下文
     - 修改 expression prompt 接收 intervention_profile

2.2  AnalyzeResponse 扩展
     - 新增字段
     - scenario_reasoning 改为 optional

2.3  ScoringService 改造
     - 接收 InterventionProfile
     - 动态权重调整

2.4  BehaviorAggregator 扩展
     - compute_fatigue_level()
     - compute_recency_decay()
```

### Phase 3: 审计 + 实验 (预计 2-3 天)

```
3.1  BehaviorPolicyLog model + Alembic migration
3.2  策略决策记录 (pipeline 完成后写入)
3.3  Multi-Policy Experiment framework
     - ExperimentService 改造 (4-variant support)
     - 实验覆盖逻辑 (variant → policy_override)
3.4  实验效果指标 API
```

---

## 10. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| P(go_out) 估算不准 | 策略选择偏差 | 使用 confidence 标记; cold_start 降级为 neutral |
| Silent path 用户困惑 | 用户不知道系统为什么不推荐 | Presence anchor 保持连接; 前端显示 policy indicator |
| 连续 no_action | 用户被系统"放弃"感 | 硬性上限: 连续 3 次 empathy_only 后强制 neutral |
| 实验组间干扰 | 同一用户跨实验 | hash_bucket 保证用户固定在同一 variant |
| Pipeline 延迟增加 | 新增 2-3 个同步步骤 | 概率估算+策略选择为纯计算 (无 LLM), < 10ms |

---

## 11. 成功指标

```
核心指标:
  1. 转化率变化: 实验组 vs baseline 的 went_outcome=True 比率
  2. 状态转移率: frozen → resistant 的转化率提升
  3. 满意度变化: 实验组 vs baseline 的 avg(satisfaction)
  
系统健康指标:
  4. 连续 no_action 率 < 15%
  5. signal_quality = "high" 的用户占比 > 40% (after 10 sessions)
  6. Pipeline 延迟增加 < 50ms
  
产品指标:
  7. 用户回访率 (7日/30日)
  8. 反馈提交率 (衡量用户参与度)
```
