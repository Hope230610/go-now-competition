# Action Intent Layer V1 — Design

## Architecture

### 三层分离

```
Emotion Layer       用户是什么状态（LLM，Step 1）
Action Intent Layer  用户想不想行动（Rule，Step 1.2）
Behavior Layer       用户过去通常会不会行动（History，Step 2.0-2.2）
```

三层独立计算，互不污染：
- Emotion 不决定 Intent（"焦虑" ≠ "想出去"）
- Intent 不修改 Behavior Probability（声明信号不写入历史推断）
- Intent 通过 Dial 层 floor constraint 影响最终输出

### Pipeline 集成

```
Step 1:   Emotion Analysis          (LLM)
Step 1.2: Action Intent Detection   (Rule, ~0ms)  ← 新增
Step 1.5: Cognitive Resolution
Step 1.7: Emotion Space Matching
Step 2.0: Behavior Probability
Step 2.1: Policy Engine
Step 2.2: Intervention Dial         (接收 recommendation_required)
Step 2.3+: Scenario → Motivation
```

## Intent Taxonomy V1

| Intent | 含义 | recommendation_required |
|--------|------|------------------------|
| GO_OUT | 明确表达外出意图 | True |
| STAY | 明确表达不想外出 | False |
| UNKNOWN | 未检测到明确意图 | False（走正常流程） |

V2+ 扩展方向：SOCIALIZE、EXPLORE、RETURN_HOME、COMPANION

## Detection Strategy

### 原则
- 纯规则，禁止 LLM / Embedding / 向量匹配
- Negative patterns 优先执行（避免"不想出去走走"误判为 GO_OUT）
- 匹配到第一个 pattern 即返回

### Negative Patterns（STAY，优先执行）

```python
STAY_PATTERNS = [
    r"不想出去", r"不想出门", r"哪也不想去", r"哪都不想去",
    r"想躺着", r"不想动", r"想待着", r"想回家", r"就想.*待着",
]
```

### Positive Patterns（GO_OUT）

```python
GO_OUT_PATTERNS = [
    r"想出去", r"想走走", r"想透气", r"出去透透气",
    r"想出门", r"出去转转", r"出去逛逛", r"想拍照",
    r"想散心", r"想换个地方", r"想.*走一走",
    r"想去.*看看", r"想溜达",
]
```

### 边界处理

| 输入 | 结果 | 理由 |
|------|------|------|
| "想出去透透气" | GO_OUT | 正匹配 |
| "不想出去走走" | STAY | Negative 优先 |
| "今天有点烦" | UNKNOWN | 无匹配 |
| "好无聊" | UNKNOWN | 无聊是 Need，不是 Intent |
| "心情很差，想出去走走" | GO_OUT | Intent 存在即检测到，情绪由 Dial 层处理 |

### 不识别"好无聊"的原因

"无聊"是 Need Signal（需要刺激），不是 Intent Signal（想行动）。混肴会导致系统在用户只是表达无聊时强行推荐出门，损害信任感。

## Data Model

### ActionIntent

```python
@dataclass
class ActionIntent:
    detected: bool              # 是否检测到明确意图
    intent_type: ActionIntentType  # GO_OUT / STAY / UNKNOWN
    matched_pattern: str | None # 匹配到的 pattern（审计用）
```

V1 confidence 固定为 1.0（规则检测无概率）。

### ActionIntentType

```python
class ActionIntentType(str, Enum):
    GO_OUT = "go_out"
    STAY = "stay"
    UNKNOWN = "unknown"
```

## Recommendation Floor Constraint

### 语义

`recommendation_required` 是后置 floor constraint，不改变 Policy 选择：

```
Policy Engine 输出 PolicyDecision（不变）
    ↓
Intervention Dial 接收 recommendation_required（新增）
    ↓
如果 recommendation_required=True:
    info_density = max(info_density, 1)
    skip_steps 移除: scenario, expression, place_lookup
```

### 效果对比

| 场景 | 无 Intent Layer | 有 Intent Layer |
|------|----------------|-----------------|
| frozen + 低 p_go + "想出去透气" | empathy_only, 无推荐 | gentle_push, 有推荐 |
| frozen + 低 p_go + "有点烦" | empathy_only, 无推荐 | empathy_only, 无推荐 |
| activated + "想出去走走" | direct_suggestion, 有推荐 | direct_suggestion, 有推荐（不变） |

### Policy 选择不受影响

recommendation_required 不 override policy 类型。低能量用户说"想出去走走"时：
- Policy 可以是 gentle_push（不是 direct_suggestion）
- 允许共情（empathy_weight 仍然较高）
- 但推荐不会消失（info_density >= 1）

## Persistence

### 不持久化到 BehaviorState

ActionIntent 是会话级快变量，不写入 BehaviorState（慢变量）。

### 审计到 BehaviorPolicyLog

新增字段：
- `action_intent_type`: str (nullable)
- `action_intent_matched_pattern`: str (nullable)
- `recommendation_required`: bool

用于后续统计：Intent Detection Rate → Recommendation Rate → Departure Rate

## Telemetry

新增结构化日志事件：

```python
logger.info(
    "pipeline.action_intent.detected",
    intent_type=intent.intent_type.value,
    matched_pattern=intent.matched_pattern,
    recommendation_required=recommendation_required,
)
```
