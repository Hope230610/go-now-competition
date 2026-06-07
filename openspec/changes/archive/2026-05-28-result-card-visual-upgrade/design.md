## Context

Go Now 的 Result 页面使用 `EmotionSpacePortal` 组件渲染推荐卡片的主视觉区域。该组件已有完整的分层架构（base image → CSS filters → gradient overlay → grain texture → action buttons），由后端 `EmotionVisualMapper` 根据 emotion×place_type 选择图片并计算 filter 参数。

当前问题：后端 `IMAGE_LIBRARY` 映射表声明了 20 张图片，但 `/public/images/emotion-spaces/` 目录实际为空。`EmotionSpacePortal` 的 fallback 逻辑总是走到 Tier 3（纯渐变 + emoji），导致视觉区域缺乏真实感和目的地感知。

现有 fallback chain: `(place_type, mood)` → `(place_type, neutral)` → `default_gradient.jpg + use_gradient_fallback=true`

## Goals / Non-Goals

**Goals:**
- 让视觉区域展示真实的地点氛围图，用户能直观感知「要去的地方大概长什么样」
- 保持现有 `VisualConfig` 架构和 `EmotionVisualMapper` 的 emotion→visual 映射逻辑
- 降低遮罩强度，让图片本身成为主角而非被蒙版遮盖
- 避免通用图片被误解为真实目的地照片
- 所有 5 个核心 place_type 都有至少 1 张 fallback 图片

**Non-Goals:**
- 真实地点的实景照片（需要地点级 API 集成，未来 phase）
- 动漫风 / AI 生成风格图片（需要美术方向定调，未来 phase）
- 地图预览集成（保留给「出发后」路线确认状态）
- 图片上叠加地点名 / 距离 / pin（避免误导，MVP 不做）
- 新增 `RecommendationItem` 字段（latitude / longitude / cover_image_url）
- CDN 图片托管（本地 public 目录足够 MVP 使用）

## Decisions

### D1: 底部向上渐变遮罩替代全图对角渐变

**选择**: 新增 `overlay_direction` 字段到 `VisualConfig`，支持 `"bottom-up"` 模式。前端将渐变从 `linear-gradient(135deg, ...)` 改为 `linear-gradient(to top, transparent 0%, color 60%, color 100%)`。

**替代方案**:
- 保持 135deg 但降低 opacity: 简单但遮罩方向不合理，左上角仍然偏暗
- 移除遮罩: 图片更清晰但文字区域（未来可能叠加）无可读性保障
- 用 radial-gradient: 中心聚焦效果与卡片布局不匹配

**理由**: 底部向上渐变让图片顶部完全清晰展示风景，底部为未来叠加文字或信息条预留可读性。视觉焦点自然上移，与「向上看、往前走」的产品隐喻一致。

### D2: 遮罩强度从 0.3 降至 0.15-0.2

**选择**: `overlay_opacity` 默认值从 0.3 调整为 0.2（普通图片模式），gradient fallback 模式从 0.5 降至 0.4。

**替代方案**:
- 保持 0.3: 图片仍然被明显遮盖，氛围感打折扣
- 降到 0.1: 几乎透明，遮罩失去情绪调味作用

**理由**: 0.2 是图片清晰度和情绪氛围的平衡点。图片能被完整感知，同时情绪色调仍然存在。

### D3: 图片资源放在 `/public/images/emotion-spaces/`

**选择**: 使用 6 张 JPG 图片（5 个核心 place_type × neutral + 1 个 outdoor_generic fallback），存放在前端 public 目录。

**替代方案**:
- 后端提供图片 URL（CDN/对象存储）: MVP 阶段复杂度过高
- AI 实时生成: 延迟 2-5 秒，质量不可控
- Unsplash API 动态获取: 网络依赖，风格不一致，速率限制

**理由**: 本地静态图片零延迟、零外部依赖、风格可控。6 张图是 MVP 的最小可用集。

### D4: 新增 Tier 3 通用 outdoor fallback 图

**选择**: 在 `(place_type, neutral)` 之后新增一层 `(outdoor_generic, *)` 的 fallback，用 1 张通用户外图覆盖所有未匹配的 place_type。

**替代方案**:
- 只有 2 层 fallback（当前架构）: 未匹配的 place_type 直接落到纯渐变
- 为每个 mood × outdoor_generic 都准备图片: 7 张额外图片，MVP 过重

**理由**: 1 张通用图将「落到纯渐变」的概率从「所有未匹配 place_type」降低到「仅 outdoor_generic 图也加载失败」。

### D5: 不在图片上叠加地点名或信息浮层

**选择**: 图片区域只保留 Heart/Share 按钮，不叠加地点名 chip、距离 badge、或地图 pin。

**替代方案**:
- 底部半透明信息条: 视觉上更沉浸，但通用图片+真实地点名=误导
- 右下角距离 badge: 信息有用但增加视觉复杂度

**理由**: 当前图片是通用氛围图而非目的地实景。叠加「朝阳公园」到一张通用公园照片上会让用户误以为这是实景。所有结构化信息保留在下方白卡区域。

### D6: 渐变 fallback 模式下增强 emoji 视觉

**选择**: 当 `use_gradient_fallback=true` 时，emoji 图标从 `w-20 h-20` 增大到 `w-24 h-24`，增加 `shadow-2xl` 和微妙的 `backdrop-blur` 效果。

**替代方案**:
- 保持当前样式: fallback 状态视觉单薄
- 用 SVG 插图替代 emoji: 设计成本高

**理由**: fallback 状态虽然没有图片，但通过更大的 emoji + 更强的阴影可以保持视觉重量感，不会让用户感觉「这里缺了什么」。

## Risks / Trade-offs

**[Risk] 图片风格与用户心理预期不匹配** → 公园氛围图是通用的，不是用户要去的那个具体公园。**Mitigation**: 不在图片上叠加地点名/地址，让图片保持「氛围感」而非「实景感」。白卡区域的地点名是唯一的信息锚点。

**[Risk] 6 张图片覆盖不足** → 20+ 个 place_type 只有 6 张图，大部分会走 fallback。**Mitigation**: Tier 3 通用 outdoor 图兜底；未来迭代时逐步扩充图片库（增加 mood 变体）。

**[Risk] 图片加载延迟** → 6 张 JPG 可能有 200KB-500KB 每张。**Mitigation**: 使用 `loading="lazy"` + 当前已有的骨架屏 loading 状态；图片可后续压缩到 100-200KB。

**[Risk] 遮罩方向改变影响现有视觉回归测试** → `emotion-visual-mapper` 的测试检查 overlay 输出。**Mitigation**: 新增 `overlay_direction` 字段有默认值 `"full"`，现有测试不受影响；新测试覆盖 `"bottom-up"` 模式。
