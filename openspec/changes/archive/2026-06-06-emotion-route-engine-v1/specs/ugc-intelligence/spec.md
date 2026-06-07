## ADDED Requirements

### Requirement: UGC Feature Vector 数据模型
系统 SHALL 定义 UGCFeatureVector 数据结构，包含以下维度：quiet_score（安静程度 0-1）、crowd_score（拥挤程度 0-1，越高越拥挤）、wait_risk（排队风险 0-1）、solo_friendly（独处友好度 0-1）、date_friendly（约会友好度 0-1）、recovery_value（恢复价值 0-1）。

#### Scenario: 完整特征向量
- **WHEN** 为某 POI 生成 UGC Feature Vector
- **THEN** 返回的向量 MUST 包含全部 6 个维度，每个维度值 MUST 在 [0.0, 1.0] 范围内

#### Scenario: 缺失维度默认值
- **WHEN** UGC 数据不足以计算某个维度
- **THEN** 该维度 MUST 使用中性默认值 0.5，而非 0 或 1

### Requirement: LLM 评论抽取
系统 SHALL 使用 Gemini API 从用户评论文本中抽取 UGC 特征。抽取 prompt MUST 包含：评论原文、POI名称、POI类型。输出 MUST 为 JSON 格式的 UGC Feature Vector。

#### Scenario: 正常抽取
- **WHEN** 输入包含 3 条以上评论的文本
- **THEN** 系统 MUST 调用 Gemini API 抽取特征，返回完整的 UGC Feature Vector

#### Scenario: LLM 失败回退
- **WHEN** Gemini API 调用失败（超时/错误）
- **THEN** 系统 MUST 返回基于 POI 类型的默认特征向量（如 cafe 默认 quiet_score=0.7, crowd_score=0.4），不得抛出异常

#### Scenario: 单条评论处理
- **WHEN** 仅有 1 条评论
- **THEN** 系统 MUST 正常抽取，但在 metadata 中标记 confidence 为 "low"

### Requirement: UGC 特征缓存
系统 SHALL 将抽取结果持久化到数据库，同一 POI 不重复抽取。缓存 TTL 为 7 天，过期后重新抽取。

#### Scenario: 缓存命中
- **WHEN** 查询某 POI 的 UGC 特征，且该 POI 有有效缓存（未过期）
- **THEN** 系统 MUST 直接返回缓存结果，不得调用 LLM

#### Scenario: 缓存过期
- **WHEN** 查询某 POI 的 UGC 特征，但缓存已过期（超过 7 天）
- **THEN** 系统 MUST 异步触发重新抽取，当前请求返回旧缓存（stale-while-revalidate 模式）

### Requirement: UGC 特征参与路线评分
RouteScorer MUST 将 ugc_fit 维度纳入评分体系。ugc_fit 计算方式为：路线中所有 POI 的 UGC 特征与用户需求的匹配度均值。

#### Scenario: ugc_fit 计算
- **WHEN** 用户需求为 queue_tolerance="low"，某 POI 的 UGC wait_risk=0.2
- **THEN** 该 POI 的排队匹配度 MUST >= 0.8（1 - wait_risk），ugc_fit 权重为 0.15

#### Scenario: 无 UGC 数据的 POI
- **WHEN** 路线中某 POI 无 UGC 特征数据
- **THEN** 该 POI 的 ugc_fit MUST 使用中性值 0.5，不得拉低整条路线评分
