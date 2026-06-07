## 1. Component Extraction — New Sub-Components

- [x] 1.1 Create `HeroSection` component: headline "今天想去哪待会？" (36px/700) + subtitle "把现在的状态告诉我 / 我帮你减少一点决定压力" (16px), total height ≤ 140px. Governance: pure presentation, no runtime impact.
- [x] 1.2 Create `EmotionCardGrid` component: 5 emotion cards in responsive grid (疲劳, 想散心, 想拍照, 想一个人待着, 不想回家), each with emoji + label. Hover scale(1.03), tap scale(0.97), selected state with shadow + border + background. Uses Framer Motion. Governance: no runtime impact, local UI state only.
- [x] 1.3 Create `InputArea` component: 160px textarea with rotating placeholders ("刚下班有点累", "不想回宿舍", "想找个地方坐会儿", "想出去透透气"). Governance: pure presentation.
- [x] 1.4 Create `PrimaryCTA` component: "帮我做决定" button with Sparkles icon, 72px height, 20px/700, subtle shadow. Always enabled (no disabled state on empty input). On click: use textarea value or selected emotion card label as fallback. Governance: changes click behavior — must pass correct context to analysis flow.
- [x] 1.5 Create `SceneRecommendations` component: "最近适合" header + 3 static scene items with emoji (河边散步, 安静咖啡馆, 看日落). Governance: static data, no API call.

## 2. Home Page Refactor

- [x] 2.1 Refactor `Home.tsx` to compose new sub-components in order: HeroSection → EmotionCardGrid → InputArea → PrimaryCTA → SceneRecommendations. Preserve conditional rendering for crisis overlay, FeedbackPrompt, ResumeCard, and ambient memory. Governance: no runtime behavior change for crisis/feedback flows.
- [x] 2.2 Remove old inline emotion chips array and Chip-style rendering from `Home.tsx`. Governance: none.
- [x] 2.3 Remove old feature cards grid ("附近探索", "情绪引擎") from `Home.tsx`. Governance: none.
- [x] 2.4 Update CTA click handler: remove `disabled` guard, add fallback logic (if userInput empty → use selected emotion card label; if no card selected → use empty string with default context). Governance: must verify backend handles empty input gracefully.

## 3. Bottom Navigation Enhancement

- [x] 3.1 Update `Layout.tsx` bottom nav selected tab style: font-size +2px, font-weight 700, transform scale(1.08) + translateY(-2px). Governance: pure presentation, no routing change.

## 4. Cleanup & Verification

- [x] 4.1 Remove any AI-terminology strings from Home page ("AI分析", "情绪引擎", "智能推荐", "基于地理位置智能匹配"). Verify none remain via grep. Governance: none.
- [x] 4.2 Visual verification: run dev server, confirm 3-second comprehension test — user should understand "帮我决定去哪" from Hero + Emotion Cards + CTA alone. Governance: none.
