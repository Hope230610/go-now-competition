## MODIFIED Requirements

### Requirement: Seven-dimension route scoring
系统 SHALL 升级评分为六维新权重体系：emotion_fit(0.30)、preference_fit(0.20)、ugc_fit(0.15)、distance_cost(0.15)、time_cost(0.10)、novelty(0.10)。原 RECOVERY_FIRST preset 中的 recovery_fit 维度合并入 emotion_fit。score_constraint_fit 中的 `tol_map` MUST 覆盖全部 4 个 QueueTolerance 值（none/low/moderate/high），MUST NOT 缺失任何枚举值。

#### Scenario: 新权重计算
- **WHEN** 路线评分维度为 emotion_fit=0.9, preference_fit=0.7, ugc_fit=0.8, distance_cost=0.6, time_cost=0.5, novelty=0.4
- **THEN** 最终评分 MUST = 0.9×0.30 + 0.7×0.20 + 0.8×0.15 + 0.6×0.15 + 0.5×0.10 + 0.4×0.10 = 0.725

#### Scenario: queue_tolerance HIGH 评分
- **WHEN** queue_tolerance="high"
- **THEN** tol_map MUST 使用 key `"high"` 精确匹配，返回值 MUST 为 0.9（高容忍），MUST NOT fallback 到 default 值
