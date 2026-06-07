## Why

Result Page 顶部存在一个大面积灰色占位区域（`aspect-square bg-slate-100`），是整个推荐体验中最显眼的视觉空白。当前推荐系统产出丰富的情绪数据（valence、arousal、intensity、space_archetype、scenario_context）和地点数据（place_type、atmosphere、setting），但视觉层完全缺失——没有图片、没有滤镜、没有任何氛围渲染。视觉层是情绪→行动链路中断裂的一环。

Go Now 不是地图产品。这个区域不能变成地图预览或 POI 照片墙，而必须成为"情绪空间入口"——通过情绪化实景（Emotionally Filtered Reality）降低决策压力、强化被理解感，推动用户从"不想动"走向"想去那里待一会儿"。

## What Changes

- **新增 EmotionVisualMapper 服务**：将 EmotionAnalysis + Scenario + PlaceType 映射为 VisualConfig（色温、饱和度、模糊度、叠加渐变、滤镜强度等视觉参数）
- **新增 VisualConfig Schema**：前后端共用的视觉配置类型定义（Pydantic + TypeScript）
- **新增 EmotionSpacePortal 前端组件**：替换 Result.tsx 中的灰色占位区域，渲染多层视觉（底图 + CSS 滤镜 + 渐变叠加 + 颗粒感）
- **扩展 RecommendationItem 响应**：新增 `visual` 字段，携带 image_url 和 filter_config
- **新增精选情绪图库**：按 place_type × mood 分类的精选图片资源（约 60-100 张）

## Capabilities

### New Capabilities
- `emotion-visual-mapper`: 情绪→视觉参数的映射服务，定义 EmotionVisualMapper 的输入输出、映射规则、默认值策略和 fallback 机制
- `emotion-space-portal`: 前端 EmotionSpacePortal 组件的渲染架构，定义多层渲染管线、滤镜叠加策略、情绪切换过渡动画

### Modified Capabilities
- `recommendation-feedback`: RecommendationItem 响应需扩展 visual 字段以携带视觉配置

## Impact

**后端：**
- 新增 `backend/app/services/emotion_visual_mapper.py`（EmotionVisualMapper 服务）
- 新增 `backend/app/schemas/visual_config.py`（VisualConfig Pydantic schema）
- 修改 `backend/app/schemas/session.py`（RecommendationItemResponse 扩展）
- 修改推荐生成 pipeline（在返回推荐时附加 VisualConfig）

**前端：**
- 新增 `go_now_frontend/src/components/EmotionSpacePortal.tsx`
- 新增 `go_now_frontend/src/types/visualConfig.ts`（TypeScript 类型）
- 新增 `go_now_frontend/src/utils/emotionVisual.ts`（前端滤镜参数计算辅助）
- 修改 `go_now_frontend/src/pages/Result.tsx`（替换灰色占位区域）
- 修改 `go_now_frontend/src/services/apiService.ts`（响应类型扩展）

**资源：**
- 新增 `go_now_frontend/public/images/emotion-spaces/` 目录存放精选情绪图库

**依赖：** 无新增外部依赖。CSS filter + gradient overlay 纯前端实现，无需额外 npm 包。

**治理影响：** EmotionVisualMapper 遵循现有 Emotion Runtime 边界，属于推荐输出层的增强，不改变情绪分析或推荐引擎的核心逻辑。VisualConfig 作为 Schema 输出，需纳入 runtime boundary 检查范围。
