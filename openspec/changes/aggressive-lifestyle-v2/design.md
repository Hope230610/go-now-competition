## Context

Go Now 后端已构建完整的情绪分析→行为建模→恢复追踪→个性化学习管线（40+ 服务模块），但前端仅暴露约 30% 能力。当前产品是"情绪分析工具"，需要进化为"持续陪伴的出行伙伴"。

关键断层：
- 发现页：有地图和空间策展，但缺少带图片/氛围描述的富推荐卡片
- 足迹页：只展示情绪分析会话，未记录实际到访地点（MBAL ARRIVED 状态从未触发）
- 用户中心：完全不存在（Header 灰色圆点是纯装饰）
- 行为闭环：后端 MBAL 状态机完整，但前端未接通到达确认→行为模型更新

约束：
- Architecture is FROZEN until Ignition (L4) — 不可改动核心 pipeline 架构
- 匿名优先策略 — 账号绑定可选，不可强制
- 产品哲学 — 低压力、温暖陪伴、不焦虑

## Goals / Non-Goals

**Goals:**
- 打通前后端断层，暴露后端已有的用户画像、恢复周期、偏好学习能力
- 建立足迹闭环：导航→出发→到达→反思→行为更新
- 新建用户中心，成为产品"陪伴感"的核心载体
- 发现页从"情绪空间探索"升级为"日常推荐 Feed"
- Result 页面降低信息密度，增强情感温度

**Non-Goals:**
- 不改动核心 AI Pipeline 架构（SpecBoundAIPipeline 流程不变）
- 不实现完整账号系统（OAuth/密码登录为 P3，本期仅做数据模型预留）
- 不实现语音/emoji 输入（P3）
- 不引入新的外部依赖（Redis 用于缓存，不做新中间件）
- 不做多城市切换 UI（后端已支持，前端暂不暴露）

## Decisions

### D1: 用户中心采用聚合 API 而非前端多请求组合

**选择**: 后端新增 `GET /user/profile` 聚合端点，一次性返回用户画像全量数据
**替代方案**: 前端分别调用 preferences、recovery-profile、temporal-profile、behavior-state 四个端点
**理由**: 减少前端请求数（1 vs 4），后端可做数据脱敏和格式统一，避免暴露内部模型字段给前端

### D2: 足迹闭环通过 BehaviorEvent 触发，不新建模型

**选择**: 用户确认到达时，前端发送 `arrival_confirmed` 事件 → 后端 existing BehaviorEvent handler 触发 BehaviorAggregator 重新计算 UserBehaviorState
**替代方案**: 新建 FootprintRecord 模型
**理由**: UserBehaviorState + ActionSession + EmotionSession 已包含所有足迹数据，新建模型是冗余。只需接通已有的事件流

### D3: 发现页 Emotion Feed 复用 nearby_places 数据，前端增加富卡片

**选择**: 后端 discovery feed response 的 nearby_places 增加 `atmosphere_description`、`image_url`、`avg_stay_minutes` 字段（从 Place 模型读取），前端新增 EmotionFeedCard 组件
**替代方案**: 新建独立的 Emotion Feed API
**理由**: discovery feed 已有 nearby_places section，Place 模型已有 photo_urls、atmosphere_summary、avg_stay_minutes 字段，只需在序列化时暴露

### D4: 鼓励语生成复用 motivation_message pipeline

**选择**: 用户中心的鼓励语通过现有 `motivation_message.txt` prompt 模板生成，注入用户画像上下文（recovery_velocity、trajectory、recent_emotions），缓存 24h
**替代方案**: 新建独立鼓励语 service
**理由**: motivation prompt 已定义温暖陪伴语气规范，复用可保持语气一致性。缓存避免每次访问都调用 LLM

### D5: Result 页面信息层级采用渐进式展开

**选择**: 默认只展示推荐地点卡片 + 鼓励语 + 出发按钮，"为什么推荐这里"默认折叠，心理推理详情需二次展开
**替代方案**: 保持当前全部展开
**理由**: 当前 5 维心理推理（psychological_need、behavior_goal、why_this_scene、why_low_pressure、expected_emotional_shift）对普通用户信息过载，降低行动意愿

### D6: 用户中心趋势图使用纯 SVG 渲染

**选择**: 前端用 lightweight SVG 绘制出行频率、恢复指数趋势图，不引入 chart 库
**替代方案**: 引入 recharts / chart.js
**理由**: 只有 2-3 个简单折线图，引入 chart 库增加 50KB+ bundle 体积不值得。SVG + Framer Motion 动画足够

### D7: 轻量账号绑定采用手机号 OTP，不做密码

**选择**: P2 阶段实现手机号 + 短信验证码绑定，不做密码登录
**替代方案**: 邮箱+密码、微信 OAuth
**理由**: 手机号是中国用户最低门槛的绑定方式，OTP 无需密码管理，与匿名优先策略一致。微信 OAuth 为 P3

## Risks / Trade-offs

- **[Risk] MBAL 到达确认率低** → 用户可能导航后不回来确认到达。Mitigation: 到达确认为可选，系统可通过 geofence 推测到达（P3），本期先依赖用户主动确认
- **[Risk] 鼓励语 LLM 调用成本** → 每次用户中心访问都生成鼓励语成本高。Mitigation: 24h 缓存 + 仅在情绪状态变化时重新生成
- **[Risk] 发现页富卡片图片加载慢** → Place.photo_urls 可能指向外部 CDN。Mitigation: 前端 lazy loading + placeholder fallback（复用 EmotionSpacePortal 的 CSS filter 方案）
- **[Risk] 用户画像数据冷启动** → 新用户无行为数据，用户中心几乎空白。Mitigation: 冷启动时展示引导文案 + 城市级默认画像
- **[Trade-off] 不做实时 geofence 到达检测** → 准确但需要持续后台定位，侵入性强，与低压力哲学冲突。选择用户主动确认

## Migration Plan

1. **Phase 1 (Sprint 1-2)**: 后端 ProfileService + API、发现页富卡片、到达确认闭环 — 无 breaking changes，纯增量
2. **Phase 2 (Sprint 3-4)**: 用户中心页面、Result 页面重构、足迹地图视图 — 前端路由新增 `/profile`，Layout 修改
3. **Phase 3 (Sprint 5)**: 鼓励语生成、趋势图、ReflectionPrompt 接入 — 依赖 Phase 1-2 数据

回滚策略：每个 Phase 独立可回滚。前端通过 feature flag 控制新页面可见性，后端新 API 为纯增量不影响现有端点。

## Open Questions

- 发现页 Emotion Feed 卡片是否需要支持"不感兴趣"反馈？（影响推荐算法闭环）
- 用户中心趋势图的时间范围：默认 30 天还是可切换 7/30/90 天？
- Footprint 地图视图是否需要聚合热力图模式（访问频次）还是仅展示标记点？
