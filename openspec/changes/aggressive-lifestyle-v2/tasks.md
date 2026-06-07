## 1. 后端 — 发现页数据增强

- [x] 1.1 修改 Place 模型序列化：在 discovery feed 的 nearby_places 和 space_curation 响应中暴露 `image_url`（Place.photo_urls[0]）、`atmosphere_description`（Place.atmosphere_summary）、`avg_stay_minutes` 字段。Governance: 无新增数据收集，仅暴露已有字段
- [x] 1.2 修改 `FeedAggregator` 的 space_curation 逻辑：当 card 绑定真实 place 时，附加 `image_url`、`atmosphere_description`、`avg_stay_minutes`。Governance: 无行为变更
- [x] 1.3 修改 `FeedAggregator` 的 nearby_places 排序逻辑：注入用户偏好信号，为匹配用户历史偏好的 place 增加 `preference_boost`。冷启动（<5 sessions）不注入。Governance: 偏好排序需保留多样性——top 3 中至少 1 个来自非偏好类型
- [ ] 1.4 编写 discovery feed 增强的单元测试：验证 enriched fields 存在、preference boost 生效、冷启动无 boost、多样性保证

## 2. 后端 — 到达确认闭环

- [x] 2.1 修改 `PATCH /action/{id}` 端点：当目标状态为 ARRIVED 时，自动创建 `arrival_confirmed` 行为事件（UserBehaviorEvent），触发 `BehaviorAggregator.compute(user_id)` 更新 UserBehaviorState。Governance: 到达确认经 governance gate 校验
- [x] 2.2 修改 session 分析入口 `process_analyze_request()`：在创建新 session 前检查是否有未关闭的 ActionSession（NAVIGATING/DEPARTED），自动标记为 ABANDONED 并触发行为更新。Governance: 放弃信号经 governance gate 校验
- [x] 2.3 在到达确认流程中自动创建 implicit RecommendationFeedback（feedback_action: "arrived", value: 0.8），在放弃流程中创建 implicit feedback（feedback_action: "abandoned", value: 0.1）。Governance: 反馈信号经 pre-reward validator 校验
- [ ] 2.4 编写到达/放弃闭环的集成测试：验证 ARRIVED → 行为更新 → 偏好信号更新、ABANDONED → 行为更新 → 成功率下降

## 3. 后端 — 用户画像聚合服务

- [x] 3.1 新建 `UserProfileService`（`app/services/user_profile_service.py`）：用 `asyncio.gather` 并行查询 UserBehaviorState、PreferenceSignal、RecoveryCycleProfile、TemporalBehaviorProfile，返回统一 `UserProfileResponse` Pydantic 模型。Governance: 不暴露原始内部模型字段，仅返回用户向摘要数据
- [x] 3.2 新建 `GET /api/v1/user/profile` API 端点（`app/api/v1/profile.py`）：调用 UserProfileService，注入 `request.state.user_id`。返回 behavior_state、preferences、recovery、temporal、summary_stats、motivational_context。Governance: 数据最小化——不返回 user_id、内部 ID
- [x] 3.3 实现 `motivational_context` 生成逻辑：从最近 3 次 session 的 satisfaction 计算 trend（improving/stable/declining），从 UserBehaviorState 计算 highlight（streak、偏好地点类型）。Governance: highlight 语言必须通过 warmth 约束检查
- [ ] 3.4 编写 UserProfileService 单元测试和 profile API 集成测试：验证完整用户返回、冷启动返回、缺失子系统数据处理

## 4. 后端 — 鼓励语生成

- [x] 4.1 新建 `EncouragementService`（`app/services/encouragement_service.py`）：复用 `motivation_message.txt` prompt，注入 recovery_velocity、recent_emotions、trajectory、highlight 上下文。24h 缓存（Redis 或内存 dict）。Governance: 生成的鼓励语经 post-pipeline safety audit
- [x] 4.2 新建 `GET /api/v1/user/encouragement` API 端点：返回 `message` 和 `context_type`（improving/steady/gentle_push/recovery_support）。冷启动返回默认欢迎语。Governance: 输出必须通过语言约束检查——无焦虑、无强迫、无 gamification
- [x] 4.3 实现鼓励语缓存失效逻辑：当用户完成新 session（分析+反馈）时，清除该用户的鼓励语缓存。Governance: 无
- [ ] 4.4 编写鼓励语服务测试：验证活跃用户生成、冷启动默认、缓存命中、缓存失效、语言约束合规

## 5. 后端 — 推荐个性化注入

- [x] 5.1 修改推荐 prompt 编译逻辑（`PromptCompiler` 或 `SpecBoundAIPipeline` Step 3）：当用户有偏好信号时，注入 `{{user_preferences}}` 模板变量（top 3 偏好场景+权重）。冷启动不注入。Governance: 不注入用户原始行为数据，仅注入聚合偏好标签
- [x] 5.2 更新 `recommendation_generation.txt` prompt 模板：增加 `{{user_preferences}}` 占位符和注入指令（"如果有用户偏好，请在推荐理由中自然地引用"）。Governance: 偏好引用必须自然，不可暴露"系统分析了你的行为"
- [ ] 5.3 编写个性化注入测试：验证有偏好时 prompt 包含 preferences section、无偏好时不含、LLM 输出自然引用偏好

## 6. 前端 — 发现页 Emotion Feed 卡片

- [x] 6.1 新建 `EmotionFeedCard` 组件（`src/components/discovery/EmotionFeedCard.tsx`）：展示 place 图片（lazy loading）、名称、氛围描述、情绪适配说明、预计停留时间、导航 CTA 按钮。无图片时使用 EmotionSpacePortal CSS filter fallback。Governance: 无
- [x] 6.2 修改 `Discover.tsx`：在"推荐"section 用 EmotionFeedCard 替换当前 EmotionSpaceCard 网格，使用 nearby_places 数据。增加 loading skeleton。Governance: 无
- [x] 6.3 实现 EmotionFeedCard 长按收藏交互：复用 CollectionButton，长按时显示。Governance: 无
- [ ] 6.4 编写 EmotionFeedCard 组件测试：验证完整数据渲染、无图片 fallback、导航点击、收藏交互

## 7. 前端 — Result 页面重构

- [x] 7.1 重构 `Result.tsx` 信息层级：默认只展示推荐卡片 + 鼓励语 + 出发 CTA。"为什么推荐这里"默认折叠为一行可点击，点击后展开 emotion_match + reason 摘要，再次点击展开完整 EmotionalReasoningCard。Governance: 无
- [x] 7.2 更新 Result 页面文案：header 改为 "给你找到了几个好去处"，动机消息用 soft-bordered card + fade-in 动画，底部链接改为 "还有其他选择"。Governance: 文案必须通过 warmth 约束
- [x] 7.3 在 Result 页面推荐理由中展示历史偏好引用：当推荐数据包含偏好引用时，在 reason 文本中高亮显示。Governance: 无
- [ ] 7.4 编写 Result 页面测试：验证默认折叠状态、展开交互、文案更新

## 8. 前端 — 到达确认与反思

- [x] 8.1 修改 `Result.tsx`：当 `actionSession.action_state === 'DEPARTED'` 时，显示到达确认 prompt "到了吗？告诉我一声就好" + "到了"/"还没到" 按钮。Governance: 无
- [x] 8.2 实现到达确认逻辑：调用 `updateActionState('ARRIVED')` + `trackArrivalConfirmed`。确认后显示 ReflectionPrompt 组件（4 情绪选项 + 可选文本）。Governance: 无
- [x] 8.3 实现反思提交：调用 `submitReflection` API，更新 actionSession 为 REFLECTED。Governance: 无
- [x] 8.4 接通 `trackActionAbandoned` 事件：在 Home.tsx 的 `handleStart()` 中，检测是否有活跃 ActionSession，在发起新分析前发送放弃事件。Governance: 无

## 9. 前端 — 足迹页增强

- [x] 9.1 修改 `Footprint.tsx`：增加地图/时间线 toggle 按钮，默认时间线视图。Governance: 无
- [x] 9.2 新建 Footprint 地图视图组件：复用 MapExplorer，标记点为用户到访地点（ActionSession ARRIVED），颜色按情绪分类。点击标记显示 bottom sheet（地点名、日期、情绪、满意度）。Governance: 无
- [x] 9.3 修改 footprint timeline 数据源：从 memory/timeline API 获取数据，增加"已到访"标记区分实际到访 vs 仅分析。Governance: 无
- [x] 9.4 新建恢复指数卡片组件：展示 resilience_score 百分比、recovery_velocity 趋势、stabilization_window。冷启动显示引导文案。Governance: 无
- [x] 9.5 新建每周总结组件：当 7 天内 >= 3 次出行时，展示最常去地点类型、平均满意度、心情趋势、一句话叙述。Governance: 叙述语言必须通过 warmth 约束
- [ ] 9.6 编写足迹页测试：验证地图/时间线 toggle、标记渲染、恢复指数、每周总结

## 10. 前端 — 用户中心页面

- [x] 10.1 新建 `Profile.tsx` 页面（`src/pages/Profile.tsx`）：调用 `GET /user/profile` 和 `GET /user/encouragement`，渲染四 sections：鼓励语（顶部）、行为概览、偏好展示、趋势图。Governance: 无
- [x] 10.2 新建用户中心路由 `/profile`，修改 Layout.tsx Header 灰色圆点为可点击用户图标，导航至 `/profile`。增加底部导航第 4 tab"我的"。Governance: 无
- [x] 10.3 新建鼓励语展示组件：顶部突出显示，warm companion 风格，支持 improving/steady/gentle_push/recovery_support 四种样式。Governance: 无
- [x] 10.4 新建纯 SVG 趋势图组件：出行频率折线图（30天）+ 情绪恢复趋势图（satisfaction 移动平均）。无数据时显示 placeholder。Governance: 无
- [x] 10.5 新建冷启动引导 UI：当 `cold_start: true` 时，展示 "多出门走走，我会慢慢了解你的" + 引导插图，隐藏空数据 sections。Governance: 无
- [x] 10.6 新建账号绑定 section：匿名用户显示"绑定手机号，保护你的数据" + "暂不绑定"（7天不再显示）。已绑定用户显示脱敏手机号。Governance: 手机号必须脱敏显示
- [ ] 10.7 编写用户中心页面测试：验证完整用户渲染、冷启动引导、鼓励语展示、趋势图、绑定状态

## 11. 后端 — 足迹数据 API 增强

- [x] 11.1 修改 `GET /user/memory/timeline` 响应：增加 `visit_status` 字段（analyzed/visited），visited 条目关联 ActionSession ARRIVED 记录。Governance: 无
- [x] 11.2 新建 `GET /user/footprint/places` API 端点：返回用户所有到访地点（ActionSession ARRIVED），包含 place 坐标、日期、情绪、满意度，用于足迹地图渲染。Governance: 仅返回聚合数据
- [x] 11.3 新建 `GET /user/weekly-summary` API 端点：返回最近 7 天的出行统计（最常去类型、平均满意度、心情趋势、叙述文本）。Governance: 叙述文本通过 warmth 约束
- [ ] 11.4 编写足迹 API 测试：验证 timeline 增强、places 端点、weekly-summary 端点

## 12. 集成验证与回归测试

- [ ] 12.1 端到端验证完整闭环：情绪输入 → 推荐 → 导航 → 出发确认 → 到达确认 → 反思 → 行为更新 → 下次推荐更精准。Governance: 全链路 governance gate 通过
- [ ] 12.2 验证发现页 Emotion Feed：地图+卡片双模式、富推荐卡片渲染、导航跳转、收藏。Governance: 无
- [ ] 12.3 验证用户中心完整流程：画像加载、鼓励语、趋势图、账号绑定提示。Governance: 无
- [ ] 12.4 回归测试：确保现有功能（情绪分析、推荐生成、危机检测、ResumeCard、FeedbackPrompt）不受影响。Governance: 无
