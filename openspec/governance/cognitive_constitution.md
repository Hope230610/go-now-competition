# Go Now — Cognitive Constitution
# 认知宪法：认知架构的治理规则和不可违反原则

> Authority: Derived from `openspec/project.md` §3 (AI Runtime Principles)

---

## 1. 核心原则

### 1.1 认知属性是结构化的

情绪状态必须被解析为结构化的认知属性，而非简单的标签。

**必须包含的维度：**
- energy_level (能量水平)
- social_tolerance (社交容忍度)
- movement_capacity (运动能力)
- stimulation_tolerance (刺激容忍度)
- recovery_need (恢复需求)
- decision_tolerance (决策容忍度)
- preferred_environment (偏好环境)

**禁止：**
- 使用单一情绪标签做决策
- 忽略强度对认知属性的影响
- 假设用户具有固定的认知模式

### 1.2 认知推理是确定性的

相同的情绪输入（emotion + intensity）必须产生相同的认知解析结果。

**确定性约束：**
- 认知属性解析是规则驱动，非 LLM 生成
- 强度调整规则是固定的
- 心理需求推断遵循明确的优先级
- 干预策略选择是确定性的

**禁止：**
- 在认知解析层使用随机性
- 允许 LLM 影响认知属性
- 在认知解析中引入温度参数

### 1.3 认知推理是可解释的

每个推荐决策必须有完整的推理链路。

**必须记录的推理步骤：**
1. 情绪识别证据
2. 认知属性解析结果
3. 心理需求推断依据
4. 行为倾向确定理由
5. 干预策略选择原因
6. 推荐约束生成逻辑
7. 场景/活动选择理由

**禁止：**
- 无法解释的推荐
- 跳过中间推理步骤
- 使用"AI觉得"作为理由

---

## 2. 认知属性规则

### 2.1 属性解析顺序

```
1. 获取情绪基础认知档案
2. 应用强度调整规则
3. 合并次要情绪影响（如有）
4. 输出最终认知属性
```

### 2.2 强度影响规则

| 强度范围 | 能量影响 | 决策影响 | 恢复需求影响 |
|---------|---------|---------|------------|
| 1-3 | 提升一级 | - | 降低一级 |
| 4-6 | 不变 | 不变 | 不变 |
| 7-8 | 降低一级 | 降低一级 | 提升一级 |
| 9-10 | 降低两级 | 降低两级 | 提升至 critical |

### 2.3 心理需求优先级

```
1. recovery (恢复) — 当 recovery_need >= high
2. connection (连接) — 当 social_tolerance >= high
3. exploration (探索) — 当 energy_level >= high AND stimulation_tolerance >= high
4. comfort (舒适) — 当 intensity >= 7 AND energy_level <= low
5. action (行动) — 默认
```

### 2.4 干预策略映射

| 心理需求 | 干预策略 | 行为目标 |
|---------|---------|---------|
| recovery | low_pressure_activation | 最小行动启动 |
| connection | social_connection | 人际连接 |
| exploration | exploration_push | 新鲜体验 |
| comfort | gentle_accompaniment | 舒适陪伴 |
| action | default_accompaniment | 温和陪伴 |

---

## 3. 推荐约束规则

### 3.1 约束生成原则

推荐约束必须从认知状态推导，而非预设。

**必须考虑的维度：**
- 时长约束 (max_duration_minutes)
- 决策点约束 (max_decision_points)
- 社交约束 (max_social_interaction)
- 活动类型约束 (allowed/forbidden_activity_types)
- 刺激约束 (max_stimulation)

### 3.2 约束一致性

每个推荐项必须满足所有活跃约束。

**验证规则：**
- 活动类型必须在 allowed_activity_types 中
- 活动类型不能在 forbidden_activity_types 中
- 时长不能超过 max_duration_minutes
- 社交互动不能超过 max_social_interaction
- 刺激水平不能超过 max_stimulation

---

## 4. 可解释性规则

### 4.1 每个推荐必须包含

```json
{
  "psychological_need": "满足什么心理需求",
  "behavior_goal": "行为目标是什么",
  "why_this_scene": "为什么选择这个场景",
  "why_low_pressure": "为什么采用低压力策略",
  "expected_emotional_shift": "预期的情绪转变"
}
```

### 4.2 推理链完整性

从用户输入到最终推荐，必须有完整的推理链路：

```
用户输入 → 情绪识别 → 认知解析 → 心理需求 → 行为倾向 → 干预策略 → 推荐约束 → 场景选择 → 推荐生成
```

**每个节点都必须记录：**
- 输入是什么
- 决策依据是什么
- 输出是什么

---

## 5. 安全规则

### 5.1 情绪安全

- 禁止放大负面情绪
- 禁止制造焦虑
- 禁止使用内疚驱动
- 必须尊重用户自主权

### 5.2 行为安全

- 高强度负面情绪时，限制活动强度
- 深夜时段限制户外活动
- 避免推荐需要高决策能力的活动（当决策容忍度低时）
- 危机情况时，短路到支持响应

---

## 6. 版本控制

| 版本 | 日期 | 变更 |
|-----|------|-----|
| cognitive_v1 | 2026-05-17 | 初始认知宪法 |