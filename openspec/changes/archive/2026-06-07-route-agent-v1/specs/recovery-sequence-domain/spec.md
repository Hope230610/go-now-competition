## Capability: recovery-sequence-domain

情绪恢复序列域模型，将现有的 RecoveryProfile dataclass 升级为正式的四阶段恢复曲线域模型。

### Behavior

**定义四阶段恢复曲线**：

```python
class RecoveryPhase(str, Enum):
    STRESS = "stress"          # 当前情绪高压力状态
    RELEASE = "release"        # 释放/宣泄阶段
    CALM = "calm"              # 平静/舒缓阶段
    RETURN = "return"          # 回归/恢复阶段

class PhaseConstraint(BaseModel):
    phase: RecoveryPhase
    emotion_target: str        # 该阶段的目标情绪状态
    scene_affinity: dict[str, float]  # scene_type → affinity score [0, 1]
    duration_ratio: float      # 该阶段占总时长的比例建议
    transition_signal: str     # 进入下一阶段的信号描述

class RecoverySequenceDomain(BaseModel):
    name: str                  # "stress_recovery" / "fatigue_recovery" 等
    phases: list[PhaseConstraint]
    description: str           # 恢复曲线的描述
```

**预定义恢复曲线**（从现有 16 个 RecoveryProfile 映射）：

| 情绪 | 恢复曲线 | 阶段 |
|------|----------|------|
| stress/pressure | stress_recovery | RELEASE(0.4) → CALM(0.4) → RETURN(0.2) |
| fatigue/tired/exhausted | energy_recovery | REST(0.5) → CALM(0.3) → RETURN(0.2) |
| anxiety/overwhelmed | calm_recovery | CALM(0.5) → RELEASE(0.3) → RETURN(0.2) |
| boredom/restless | stimulation_curve | EXPLORE(0.4) → IMMERSE(0.4) → ENJOY(0.2) |
| low_mood/sadness | uplift_curve | COMFORT(0.4) → LIGHT_ACTIVITY(0.3) → PLEASURE(0.3) |
| lonely | connection_curve | COMFORT(0.3) → INTERACT(0.4) → PLEASURE(0.3) |
| happy/excited | celebration_curve | EXPLORE(0.3) → PLEASURE(0.4) → ENJOY(0.3) |
| peaceful | savor_curve | REST(0.4) → RESTORATIVE(0.4) → ENJOY(0.2) |

**与现有系统的关系**：
- `RecoveryProfile` 的 `sequence` tuple 映射到 `RecoverySequenceDomain` 的 phases
- `RecoveryGoal` 的 5 个枚举值映射到恢复曲线名称
- `SceneProfile` 的场景亲和分数直接用于 `PhaseConstraint.scene_affinity`
- 不替换现有 RecoveryProfile/RecoveryGoal，而是作为 LLM prompt 的结构化输入

### Invariants

- 每条恢复曲线至少 2 个阶段，最多 4 个阶段
- 所有阶段的 duration_ratio 之和 = 1.0
- PhaseConstraint.scene_affinity 的所有值 ∈ [0.0, 1.0]
- 每个已知情绪标签必须映射到至少一条恢复曲线

### Test Scenarios

1. **stress 恢复曲线**：stress → 3 阶段，第 1 阶段 scene_affinity 中 quiet_cafe > 0.7
2. **fatigue 恢复曲线**：fatigue → 3 阶段，第 1 阶段 scene_affinity 中 spa > 0.8
3. **duration_ratio 求和**：任意曲线的所有 duration_ratio 之和 = 1.0
4. **未知情绪**：映射到 FALLBACK 恢复曲线
5. **场景亲和一致性**：PhaseConstraint.scene_affinity 与 SceneProfile 数值一致
