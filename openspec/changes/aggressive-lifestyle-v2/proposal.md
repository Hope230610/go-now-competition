## Why

Go Now 的后端已经构建了完整的情绪分析、行为建模、恢复周期追踪和个性化学习管线，但前端只暴露了约 30% 的能力。用户看到的是一个"情绪分析工具"，而不是一个"持续陪伴的出行伙伴"。激进版本的目标是打通前后端断层，形成「情绪理解 → 行动推荐 → 足迹记录 → 个性化成长 → 长期记忆」的完整闭环，让产品从单次决策工具进化为 AI Lifestyle Product。

## What Changes

- **发现页 Emotion Feed**：在现有地图+空间策展基础上，增加带图片、氛围描述、情绪适配说明、预计停留时间的富推荐卡片，支持直接跳转导航
- **出发页 Result 优化**：压缩信息层级（当前 5 维心理推理卡过重），增强情感陪伴感，AI 推荐结合历史行为偏好
- **足迹页闭环**：接通 MBAL 到达确认（当前 ARRIVED 状态从未触发），增加地图视图、恢复指数、ReflectionPrompt 日/周总结
- **用户中心（新建）**：聚合 UserBehaviorState + PreferenceSignal + RecoveryCycleProfile + TemporalBehaviorProfile 的统一画像页面，个性化鼓励语，长期趋势图
- **行为反馈闭环**：用户确认到达 → 系统自动更新行为模型 → 下一次推荐更精准，形成自增强循环
- **Header 用户入口**：灰色圆点占位改为可点击的用户中心入口

## Capabilities

### New Capabilities
- `user-profile-service`: 聚合用户行为状态、偏好信号、恢复周期、时间画像的统一 Profile API
- `user-center-page`: 用户中心前端页面——画像展示、鼓励语、趋势图、可选账号绑定
- `emotional-encouragement`: 基于行为数据和情绪变化生成个性化鼓励语的能力
- `footprint-map-view`: 足迹页地图视图——展示历史到访地点的空间分布
- `action-arrival-closure`: MBAL ARRIVED 状态的前端触发 + 后端自动更新行为模型的闭环
- `emotion-feed-cards`: 发现页富推荐卡片——图片+氛围描述+情绪适配+停留时间+导航跳转
- `result-page-redesign`: Result 页面信息层级压缩 + 情感陪伴增强

### Modified Capabilities
- `discovery-feed`: 增加图片、氛围描述、预计停留时间字段；推荐结果结合用户历史偏好
- `footprint-timeline`: 从情绪会话时间线扩展为实际到访地点时间线，增加恢复指数展示
- `recommendation-feedback`: 闭环到达确认后的自动行为模型更新
- `personalization-surface`: 推荐理由注入历史偏好信号

## Impact

**前端**：新增 UserCenter 页面 + 路由，重写 Discover 的 Feed 卡片组件，重构 Result 页面布局，修改 Layout.tsx Header 用户入口，Footprint 增加地图视图和恢复指数

**后端**：新增 `/user/profile` API 端点 + ProfileService，修改 discovery feed response schema 增加富字段，新增到达确认 → 行为更新的 event handler，新增鼓励语生成 prompt + API

**数据**：无需新增模型（UserBehaviorState / PreferenceSignal / RecoveryCycleProfile / TemporalBehaviorProfile 已存在），可能需要 Alembic migration 为 Place 表增加 `atmosphere_description` 冗余字段

**AI**：新增鼓励语 prompt，修改推荐 prompt 注入历史偏好上下文

**Governance Impact**：用户中心展示行为数据需遵循数据最小化原则；鼓励语生成需通过 post-pipeline safety audit 防止焦虑输出；到达确认触发的行为更新需经 governance gate 校验
