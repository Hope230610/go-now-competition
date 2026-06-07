## ADDED Requirements

### Requirement: 高德路径规划 API 集成
系统 SHALL 通过高德 V5 路径规划 API 获取两点间真实路网时间，支持步行、驾车、公交三种交通模式。结果用于替换当前 RouteOptimizer 中的估算时间。

#### Scenario: 步行路径规划
- **WHEN** 请求两点间步行时间，起点 (116.397428, 39.90923)，终点 (116.407428, 39.91923)
- **THEN** AmapRouteClient MUST 调用高德步行路径规划 API，返回距离（米）和时间（秒）

#### Scenario: 驾车路径规划
- **WHEN** 请求两点间驾车时间
- **THEN** AmapRouteClient MUST 调用高德驾车路径规划 API，返回距离（米）和时间（秒）

#### Scenario: 公交路径规划
- **WHEN** 请求两点间公交时间，包含出发时间
- **THEN** AmapRouteClient MUST 调用高德公交路径规划 API，返回预计耗时（秒）和换乘方案

### Requirement: 路径结果缓存
系统 SHALL 缓存路径规划结果，相同起终点 + 交通模式的请求在 TTL 内直接返回缓存。

#### Scenario: 缓存命中
- **WHEN** 请求 A→B 步行时间，且该路径在 1 小时内已查询过
- **THEN** 系统 MUST 直接返回缓存结果，MUST NOT 调用高德 API

#### Scenario: 缓存未命中
- **WHEN** 请求 A→B 步行时间，无缓存或已过期
- **THEN** 系统 MUST 调用高德 API，结果写入缓存（TTL 1 小时）

### Requirement: API 失败回退
高德 API 调用失败时，系统 MUST 使用估算时间作为回退，不阻塞路线生成。

#### Scenario: API 超时
- **WHEN** 高德 API 调用超过 3 秒未响应
- **THEN** 系统 MUST 使用 Haversine 公式估算步行时间（平均速度 5km/h），并在结果中标记 estimated=true

#### Scenario: API 错误
- **WHEN** 高德 API 返回错误码
- **THEN** 系统 MUST 记录错误日志，使用估算时间回退，MUST NOT 抛出异常阻塞路线生成

### Requirement: 营业时间校验
系统 SHALL 使用真实行程时间逐站校验 POI 营业时间。校验时机为路线生成完成后、返回前。

#### Scenario: 正常校验通过
- **WHEN** 路线第一个 POI 到达时间 14:00，营业时间 09:00-22:00，停留 30 分钟，步行到第二站 15 分钟
- **THEN** 第二站到达时间 MUST 计算为 14:45，校验其营业时间

#### Scenario: 营业时间冲突淘汰
- **WHEN** 某 POI 预计到达时间 21:30，营业时间 09:00-21:00
- **THEN** 该 POI MUST 被标记为不可达，系统 MUST 从候选池中替换或缩短前序停留时间

#### Scenario: 营业时间未知
- **WHEN** POI 无营业时间数据
- **THEN** 系统 MUST 标记"营业时间未知"，MUST NOT 淘汰该 POI，但在 TradeoffResult 中标注风险

### Requirement: 交通模式选择
系统 SHALL 根据 POI 间距离自动选择默认交通模式：500m 以内步行，500m-5km 骑行/驾车，5km 以上驾车/公交。用户可在请求中覆盖。

#### Scenario: 短距离自动步行
- **WHEN** 两 POI 间距离 300m
- **THEN** 默认交通模式 MUST 为 walking，调用步行路径规划 API

#### Scenario: 用户覆盖交通模式
- **WHEN** 用户在请求中指定 transport_mode="driving"
- **THEN** 系统 MUST 使用用户指定的模式，忽略自动选择逻辑
