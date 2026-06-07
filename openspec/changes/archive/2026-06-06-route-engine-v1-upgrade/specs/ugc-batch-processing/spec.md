## ADDED Requirements

### Requirement: UGC 批量导入接口
UGCBatchProcessor SHALL 提供 `process_batch(input_path: str, format: Literal["json", "csv"]) -> BatchResult` 方法。输入文件 MUST 包含每条记录的 `poi_id`（或 `poi_name` + `poi_type`）、`reviews`（评论文本列表）。BatchResult MUST 包含：total_processed、success_count、error_count、errors（失败条目及原因）。

#### Scenario: JSON 格式批量导入
- **WHEN** 输入 JSON 文件包含 100 条 POI 评论数据
- **THEN** 系统 MUST 逐条调用 UGCExtractor 提取 UGCFeatureVector，写入 ugc_features 表，返回 BatchResult 中 total_processed=100

#### Scenario: CSV 格式批量导入
- **WHEN** 输入 CSV 文件，列头为 poi_id,poi_name,poi_type,reviews（reviews 为 JSON 数组字符串）
- **THEN** 系统 MUST 正确解析并处理，行为与 JSON 格式一致

#### Scenario: 文件格式错误
- **WHEN** 输入文件缺少必需字段（如无 poi_name 且无 poi_id）
- **THEN** 系统 MUST 跳过该条目，在 BatchResult.errors 中记录具体原因，继续处理后续条目

### Requirement: 批量处理并发控制
UGCBatchProcessor SHALL 控制 Gemini API 调用并发度。默认并发数 MUST 为 2，批次大小 MUST 为 10，批次间隔 MUST 为 5 秒。参数可通过构造函数配置。

#### Scenario: 正常批量处理
- **WHEN** 处理 50 条 POI 评论
- **THEN** 系统 MUST 分 5 批处理（每批 10 条），每批内 2 并发调用 Gemini，批次间等待 5 秒

#### Scenario: Gemini API 限流
- **WHEN** Gemini API 返回 429 (rate limit)
- **THEN** 系统 MUST 等待 30 秒后重试，最多重试 3 次。超过重试次数后记录到 errors 并继续下一条

#### Scenario: dry-run 模式
- **WHEN** 调用 `process_batch(input_path, format, dry_run=True)`
- **THEN** 系统 MUST 仅解析输入文件并统计条数，不调用 Gemini API，返回 BatchResult 中 total_processed=条数，success_count=0

### Requirement: 批量处理进度追踪
UGCBatchProcessor SHALL 在处理过程中输出进度信息。每完成一个批次 MUST 输出：已处理数/总数、当前批次成功数、预估剩余时间。

#### Scenario: 进度输出
- **WHEN** 正在处理第 3 批（共 5 批），当前批次完成 8/10 条
- **THEN** 系统 MUST 输出类似 "Batch 3/5: 28/50 processed, 8/10 success, ~60s remaining" 的进度信息

### Requirement: 增量处理（跳过已有）
UGCBatchProcessor SHALL 在处理前检查 ugc_features 表，跳过已有且未过期（TTL 7 天内）的 POI。可通过 `force_refresh=True` 参数强制重新处理。

#### Scenario: 增量处理
- **WHEN** 输入 100 条 POI，其中 60 条在 ugc_features 表中已有未过期记录
- **THEN** 系统 MUST 仅处理剩余 40 条，BatchResult 中 total_processed=40

#### Scenario: 强制刷新
- **WHEN** 调用 `process_batch(input_path, format, force_refresh=True)`
- **THEN** 系统 MUST 忽略已有缓存，重新处理所有条目

### Requirement: UGC 输入数据格式规范
UGCBatchProcessor 的 JSON 输入格式 MUST 为：
```json
[
  {
    "poi_id": "optional-uuid",
    "poi_name": "星巴克臻选",
    "poi_type": "cafe",
    "reviews": ["环境很安静...", "咖啡不错但排队久了...", ...]
  }
]
```
CSV 输入格式 MUST 包含列：`poi_name`（必需）、`poi_type`（必需）、`reviews`（JSON 数组字符串，必需）、`poi_id`（可选）。

#### Scenario: JSON 格式验证
- **WHEN** 输入 JSON 中某条记录缺少 poi_name
- **THEN** 系统 MUST 将该条目记录为错误，不中断整体处理

#### Scenario: reviews 为空数组
- **WHEN** 某条记录的 reviews 为空数组 []
- **THEN** 系统 MUST 使用 POI 类型的默认 UGCFeatureVector（category fallback），标记 confidence="low"
