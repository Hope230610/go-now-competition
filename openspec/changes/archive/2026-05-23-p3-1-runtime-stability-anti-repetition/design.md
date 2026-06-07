## Context

Go Now 的 AI Pipeline 已完成 4 步结构化流程（emotion → scenario → recommendation → motivation），Behavior Control Layer v1 提供了 intervention policy 和 behavior state tracking。但当前系统缺乏**运行时退化检测**和**推荐多样性维护**能力。

关键现状：
- `ScoringService` 使用固定 6 权重，`history_boost` 会无限强化成功类型
- `novelty` 仅检查当前 session 的 `selected_candidates`，无跨 session 检测
- `diversity_penalty` 仅为 0.15 的同类型扣分，无 Shannon entropy 评估
- `BehaviorPolicyLog` 记录每次决策但无人读取聚合
- Prompt context 注入无 token 预算限制，存在 prompt entropy 风险

## Goals / Non-Goals

**Goals:**
- 检测 recommendation loops、diversity collapse、fatigue cascades、motivation decay
- 在 ScoringService 中注入 freshness penalty 和 repetition suppression
- 建立可查询的 runtime health metrics
- 支持完整推荐生命周期回放（replay）用于调试
- 实施 context budget policy 防止 prompt entropy

**Non-Goals:**
- ❌ Reinforcement learning / autonomous adaptation
- ❌ 长期情感建模 / personality memory
- ❌ 多 Agent 编排
- ❌ 自主行为策略调整（当前策略仍为规则化）

## Decisions

### D1: Freshness Service 作为独立 Service 而非 ScoringService 内部逻辑

**选择**：新建 `RecommendationFreshnessService`，ScoringService 消费其输出
**替代方案**：在 ScoringService 内部添加 freshness 计算
**理由**：
- Freshness 需要查询历史行为事件（UserBehaviorEvent）和反馈（RecommendationFeedback），属于数据密集型操作
- ScoringService 当前是纯计算（无 DB 查询），保持其职责单一
- 未来 FreshnessService 可独立演进（如加入时间衰减、用户分群）
- PipelineAdapter 已有 `_create_scoring_service` 工厂模式，可自然扩展

### D2: 使用 Shannon Entropy 而非简单计数评估多样性

**选择**：`H = -Σ p(x) * log(p(x))` 计算 place_type 分布熵
**替代方案**：简单统计不同 place_type 数量
**理由**：
- 简单计数无法区分 "3 次 cafe + 2 次 outdoor" 和 "5 次均匀分布"
- Shannon entropy 是信息论标准度量，对分布均匀性敏感
- 计算成本低（仅对 place_type 频次数组做 log 运算）
- 可直接用于 runtime health score 的 diversity_entropy 分量

### D3: Runtime Observatory 作为查询服务而非实时流

**选择**：RuntimeObservatoryService 按需查询 DB 聚合结果
**替代方案**：实时流式事件处理（Kafka/Redis Streams）
**理由**：
- 当前阶段用户量级不需要实时流处理
- BehaviorPolicyLog + UserBehaviorEvent 已有时间索引，查询性能足够
- 规则化检测逻辑（阈值判断）适合批处理
- 未来用户量增长时可升级为流式，接口不变

### D4: Replay Service 使用现有表关联而非新建宽表

**选择**：通过 session_id 关联 emotion_analysis + behavior_policy_log + recommendation + recommendation_feedback
**替代方案**：新建 recommendation_replays 宽表，每次推荐时写入完整快照
**理由**：
- 现有表已包含 replay 所需的全部字段
- 避免数据冗余和一致性问题
- 查询时 JOIN 成本可接受（session_id 有索引）
- 新增 replay 表仅用于记录 freshness_adjustment 等新组件的决策快照

### D5: Context Budget Policy 使用硬编码上限而非配置化

**选择**：在 BehavioralContextCompiler 中硬编码每类 context 的 token 上限
**替代方案**：数据库配置表或 YAML 配置文件
**理由**：
- 当前阶段 prompt 模板数量有限（<5），硬编码足够
- 过早配置化增加复杂度，无实际收益
- 未来 prompt 模板增多时再提取为配置

### D6: Scoring 权重升级方案

**当前**：
```
emotion_match(0.30) + scenario_fit(0.25) + history_boost(0.00-0.10)
+ novelty(0.10) + context_relevance(0.15) + diversity(0.20)
```

**升级后**：
```
emotion_match(0.25) + scenario_fit(0.20) + behavioral_freshness(0.15)
+ diversity_recovery(0.15) + novelty_elasticity(0.10) + context_relevance(0.10)
- repetition_penalty(0.0-0.15) - fatigue_risk(0.0-0.10)
```

**理由**：
- 降低 emotion_match 权重（0.30→0.25），避免情绪驱动过度收敛
- 移除 history_boost（被 behavioral_freshness 取代）
- 新增 repetition_penalty 和 fatigue_risk 为扣分项（非加权项），更直觉
- 总分仍为 0-1 范围，便于比较

## Risks / Trade-offs

- **[过度抑制]** Freshness penalty 过强可能导致 "为了多样性而推荐不适合的场景" → 通过 `freshness_ceiling`（最大 penalty 不超过 0.15）限制
- **[查询性能]** RuntimeObservatory 查询历史事件可能在数据量大时变慢 → 使用物化视图或定时聚合预计算
- **[冷启动]** 新用户无历史数据，freshness 计算无意义 → FreshnessService 对冷启动用户返回零调整
- **[Prompt Budget 压缩丢失信息]** context budget 可能截断重要 behavioral context → 保留 high-priority signals（current_state、fatigue_level），压缩 low-priority signals（recent_patterns）
- **[架构冻结期]** 当前处于 Phase Policy（Architecture FROZEN until Ignition），新增组件需确认不违反冻结策略 → 本次变更属于 P3 stability layer，不在架构冻结范围内（冻结针对 pipeline 结构变更）
