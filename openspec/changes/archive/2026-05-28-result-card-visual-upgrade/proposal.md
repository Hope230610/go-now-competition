## Why

Result page 的主视觉区域 (`EmotionSpacePortal`) 当前几乎总是渲染为纯渐变 + emoji fallback。后端 `IMAGE_LIBRARY` 声明了 20 张 curated 图片但本地目录为空，用户看到的是色块而非目的地氛围。这导致结果页缺乏「真实感」——用户无法感知要去的地方长什么样，视觉区域形同虚设。

产品核心目标是「推动用户真正出门」，一张有氛围感的真实地点图片比任何渐变都更能触发「想去」的直觉。

## What Changes

- **图片资源入库**: 为 5 个核心 place_type × neutral mood 各准备 1 张高质量氛围图（公园、咖啡馆、书店、自然、水边），存入 `/public/images/emotion-spaces/`
- **新增通用 outdoor fallback 图**: 1 张通用户外氛围图作为所有未匹配 place_type 的兜底
- **渐变遮罩方向调整**: 从全图 135deg 对角渐变改为底部向上渐变 (`to top`)，降低遮罩整体强度 (0.3 → 0.15)，让图片更清晰
- **`VisualConfig` 新增字段**: `overlay_direction` 控制遮罩方向 (`"full"` | `"bottom-up"`)
- **前端遮罩渲染逻辑**: `EmotionSpacePortal` 支持 `bottom-up` 遮罩模式
- **后端 mapper 默认值调整**: `overlay_opacity` 默认从 0.3 降至 0.2，gradient fallback 模式从 0.5 降至 0.4
- **前端 fallback 视觉升级**: 纯渐变 fallback 状态下 emoji 图标增大并增加微妙阴影，改善空图状态的观感

不改动: `RecommendationItem` 结构、地图功能、AI 推荐管线、动漫风图片（未来 phase）。

## Capabilities

### Modified Capabilities
- `emotion-space-portal`: 遮罩从全图覆盖改为底部向上渐变模式，降低遮罩强度以突出图片
- `emotion-visual-mapper`: 默认 overlay_opacity 下调，新增 overlay_direction 传递

### No New Capabilities
本次不引入新 capability。图片资源是静态资产，不改变系统能力模型。

## Impact

- **前端**: 1 个组件改动 (`EmotionSpacePortal.tsx`)，1 个工具函数改动 (`emotionVisual.ts`)，6 张新增图片资源
- **后端**: 2 个文件改动 (`visual_config.py` schema + `visual_mapping_registry.py` 默认值)，1 个文件改动 (`emotion_visual_mapper.py` overlay 方向)
- **测试**: `emotion-visual-mapper` 单元测试更新（覆盖新字段），视觉回归测试更新
- **架构**: 不改变现有分层。图片选择逻辑不变，只是资产从「缺失」变为「存在」
- **依赖**: 无新外部依赖
- **风险**: 通用氛围图可能与用户实际目的地视觉差异大，需通过设计约束（不在图片上叠加地点名）避免误导
