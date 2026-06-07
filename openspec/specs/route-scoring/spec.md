## MODIFIED Requirements

### Requirement: Seven-dimension route scoring
系统 SHALL 升级评分为六维新权重体系：emotion_fit(0.30)、preference_fit(0.20)、ugc_fit(0.15)、distance_cost(0.15)、time_cost(0.10)、novelty(0.10)。原 RECOVERY_FIRST preset 中的 recovery_fit 维度合并入 emotion_fit（RecoveryGoal 亲和度作为 emotion_fit 的子因子）。原 8 维评分保留为 legacy 路径。score_constraint_fit 中的 `tol_map` MUST 覆盖全部 4 个 QueueTolerance 值（none/low/moderate/high），MUST NOT 缺失任何枚举值。RouteOptimizer 生成 3 条路线时 MUST 使用 3 种不同权重 preset（恢复优先/探索优先/效率优先），确保路线差异化。

#### Scenario: 新权重计算
- **WHEN** 路线评分维度为 emotion_fit=0.9, preference_fit=0.7, ugc_fit=0.8, distance_cost=0.6, time_cost=0.5, novelty=0.4
- **THEN** 最终评分 MUST = 0.9×0.30 + 0.7×0.20 + 0.8×0.15 + 0.6×0.15 + 0.5×0.10 + 0.4×0.10 = 0.725

#### Scenario: ugc_fit 权重
- **WHEN** ugc_fit 维度参与评分
- **THEN** ugc_fit 权重 MUST 为 0.15，计算方式为路线中所有 POI 的 UGC Feature Vector 与用户约束的匹配度均值

#### Scenario: preference_fit 基于画像
- **WHEN** 用户有 UserPreferenceProfile
- **THEN** preference_fit MUST 使用 scene_preferences 与路线 POI 的 scene_type 匹配度计算；无画像时使用 0.5

#### Scenario: legacy 路径兼容
- **WHEN** 请求中指定 scoring_preset="legacy"
- **THEN** 系统 MUST 使用原 8 维评分体系（emotion_fit/crowd_risk/recovery_value 等），保持向后兼容

#### Scenario: queue_tolerance HIGH 评分
- **WHEN** queue_tolerance="high"
- **THEN** tol_map MUST 使用 key `"high"` 精确匹配，返回值 MUST 为 0.9（高容忍），MUST NOT fallback 到 default 值

#### Scenario: 三条路线差异化权重
- **WHEN** RouteOptimizer 生成 3 条路线
- **THEN** 路线 1 MUST 使用恢复优先权重（emotion_fit 0.40），路线 2 MUST 使用探索优先权重（novelty 0.30），路线 3 MUST 使用效率优先权重（time_cost 0.30）

#### Scenario: 真实时间参与 time_cost 计算
- **WHEN** AmapRouteClient 返回真实路网时间
- **THEN** time_cost 维度 MUST 使用真实时间计算，而非估算时间

### Requirement: Recovery Value dimension
Recovery Fit 维度合并入 emotion_fit 后，emotion_fit 的计算 MUST 包含两部分：(1) 情绪-场景匹配度（原 emotion_fit），(2) RecoveryGoal 亲和度（原 recovery_fit），权重比 60:40。

#### Scenario: emotion_fit 含恢复亲和度
- **WHEN** RESTORE_ENERGY 路线，stop 场景亲和度 [0.9, 0.8, 0.75]，情绪匹配度 0.85
- **THEN** emotion_fit MUST = 0.85 × 0.6 + mean([0.9, 0.8, 0.75]) × 0.4 = 0.845

#### Scenario: 高恢复亲和度提升 emotion_fit
- **WHEN** 路线 A 场景亲和度 [0.9, 0.85, 0.8]，路线 B 场景亲和度 [0.3, 0.2, 0.4]
- **THEN** 路线 A 的 emotion_fit MUST 显著高于路线 B（差距 >= 0.15）

## REMOVED Requirements

### Requirement: Seven-dimension route scoring (legacy weights)
**Reason**: 新六维权重体系替代原七维（含 recovery_fit）。Recovery Fit 合并入 emotion_fit，ugc_fit 和 preference_fit 为新增维度。
**Migration**: 原 RECOVERY_FIRST preset 保留为 legacy 路径（scoring_preset="legacy"）。新默认使用 RouteOptimizer 的六维权重。现有 `/routes/plan` 端点在无 preset 参数时 MUST 使用新权重。
