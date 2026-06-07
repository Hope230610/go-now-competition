## Capability: place-emotion-tags

8 维地点情绪标签体系，为 POI 提供精细的情感语义。

### Behavior

**标签定义**：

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

**与 SceneProfile 的关系**：

现有 SceneProfile 已有 5 维（quiet_score, recovery_score, social_score, novelty_score, energy_score），需要扩展为 8 维：

| SceneProfile 现有 | 对应 EmotionTag | 映射方式 |
|-------------------|----------------|----------|
| quiet_score | QUIET | 直接映射 |
| social_score | SOCIAL | 直接映射 |
| recovery_score | RECOVERY | 直接映射 |
| novelty_score | EXPLORATION | 直接映射 |
| energy_score（取反） | 隐含 QUIET | 1.0 - energy |
| (新增) nature_score | NATURE | 新增维度 |
| (新增) foodie_score | FOODIE | 新增维度 |
| (新增) creative_score | CREATIVE | 新增维度 |
| (从 social + quiet 推导) | ROMANTIC | 0.5*quiet + 0.5*(1-social) |

**SceneProfile 扩展方案**：

在 `scene_profile.py` 的 `SceneProfile` dataclass 新增 3 个可选字段（默认 0.5）：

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

**12 个场景类型的标签更新**（示例）：

| Scene | quiet | social | recovery | exploration | nature | foodie | creative |
|-------|-------|--------|----------|-------------|--------|--------|----------|
| quiet_cafe | 0.90 | 0.20 | 0.80 | 0.30 | 0.10 | 0.40 | 0.30 |
| park_bench | 0.85 | 0.15 | 0.85 | 0.20 | 0.90 | 0.05 | 0.10 |
| nature_trail | 0.80 | 0.10 | 0.85 | 0.55 | 0.95 | 0.05 | 0.10 |
| art_space | 0.50 | 0.50 | 0.40 | 0.85 | 0.10 | 0.20 | 0.90 |
| market | 0.15 | 0.80 | 0.20 | 0.85 | 0.10 | 0.85 | 0.30 |

**使用场景**：
- Route Planner Agent 的 prompt 中注入每个候选 POI 的 emotion tags，帮助 LLM 理解"这个咖啡馆是安静恢复型的"vs"那个咖啡馆是社交型的"
- Route Scorer 的 `_score_recovery_value()` 使用 emotion tags 精细化场景亲和计算

### Invariants

- 每个 PlaceEmotionProfile 的所有 tag 值 ∈ [0.0, 1.0]
- SceneProfile 新增字段的默认值为 0.5（中性）
- 所有 12 个已注册场景类型的 nature_score、foodie_score、creative_score 必须显式定义

### Test Scenarios

1. **quiet_cafe 标签**：quiet=0.90, social=0.20, recovery=0.80, foodie=0.40
2. **park_bench 标签**：nature=0.90, foodie=0.05
3. **market 标签**：foodie=0.85, social=0.80, quiet=0.15
4. **默认值**：未知场景类型的所有新增标签 = 0.5
5. **SceneProfile 向后兼容**：现有代码只传 5 个参数构造 SceneProfile 不报错
