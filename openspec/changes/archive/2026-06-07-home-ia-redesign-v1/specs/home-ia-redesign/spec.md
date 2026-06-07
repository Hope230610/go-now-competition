## ADDED Requirements

### Requirement: Hero section displays user-centric headline
The Home page Hero section SHALL display the headline "今天想去哪待会？" at 36px / weight 700, with a two-line subtitle "把现在的状态告诉我 / 我帮你减少一点决定压力" at 16px. Total Hero section height SHALL NOT exceed 140px.

#### Scenario: User opens Home page
- **WHEN** user navigates to `/`
- **THEN** Hero section displays the new headline and subtitle within 140px height

#### Scenario: Old branding elements removed
- **WHEN** user views the Home page
- **THEN** the old greeting text "嗨，今天过得怎么样？" is NOT displayed in the Hero area

### Requirement: Emotion cards replace chip row
The Home page SHALL display emotion options as Card-style elements (not chips) in a responsive grid. Each card SHALL show an emoji icon and label text. Cards SHALL support three interaction states: hover (scale 1.03), tap (scale 0.97), and selected (shadow + border highlight + background change).

#### Scenario: Emotion card hover
- **WHEN** user hovers over an emotion card
- **THEN** the card scales to 1.03

#### Scenario: Emotion card tap
- **WHEN** user taps/clicks an emotion card
- **THEN** the card scales to 0.97 momentarily, becomes selected, and the textarea value is set to the card's label

#### Scenario: Emotion card selected state
- **WHEN** an emotion card is selected
- **THEN** the card displays enhanced shadow, highlighted border, and background color change

#### Scenario: Emotion card list
- **WHEN** Home page loads
- **THEN** exactly 5 emotion cards are displayed with labels: 疲劳, 想散心, 想拍照, 想一个人待着, 不想回家

### Requirement: Input area as secondary visual center
The textarea SHALL have a height of 160px and display rotating placeholders: "刚下班有点累", "不想回宿舍", "想找个地方坐会儿", "想出去透透气". The input area SHALL be visually the second focal point after emotion cards.

#### Scenario: Input placeholder rotation
- **WHEN** textarea is empty and not focused
- **THEN** placeholder text rotates through the predefined options

#### Scenario: Input area styling
- **WHEN** Home page renders
- **THEN** textarea is 160px height with rounded corners and subtle shadow

### Requirement: Primary CTA uses user language
The primary action button SHALL display "帮我做决定" with a Sparkles icon. The button SHALL be 72px height, 20px font, weight 700, with subtle floating shadow. The button SHALL be enabled at all times regardless of input state.

#### Scenario: CTA with empty input
- **WHEN** user clicks "帮我做决定" with empty textarea
- **THEN** the system proceeds to analysis using the selected emotion card context (or default context if no card selected)

#### Scenario: CTA with text input
- **WHEN** user clicks "帮我做决定" with text in textarea
- **THEN** the system proceeds to analysis using the textarea content

#### Scenario: Old CTA removed
- **WHEN** user views the Home page
- **THEN** the button text "告诉我该去哪" or "开始推荐" is NOT displayed

### Requirement: Scene recommendations replace feature cards
The bottom section SHALL display "最近适合" as a section header, followed by 3 scene items (e.g., "河边散步", "安静咖啡馆", "看日落") each with an emoji prefix. The old feature cards ("附近探索", "情绪引擎") SHALL NOT be displayed.

#### Scenario: Scene recommendations visible
- **WHEN** user scrolls to bottom of Home page
- **THEN** a "最近适合" section shows 3 scene items with emoji icons

#### Scenario: Feature cards removed
- **WHEN** user views the Home page
- **THEN** cards labeled "附近探索" or "情绪引擎" are NOT displayed

### Requirement: Ambient memory preserved
If `memorySummary.last_outing` exists, the system SHALL still display the ambient memory line (e.g., "你上次出门是X天前，在Y，感觉还不错") below the Hero subtitle.

#### Scenario: Memory surface with prior outing
- **WHEN** user has a previous outing in `memorySummary.last_outing`
- **THEN** a subtle memory line appears below the Hero subtitle

#### Scenario: No prior outing
- **WHEN** `memorySummary.last_outing` is null
- **THEN** no memory line is displayed

### Requirement: Bottom navigation selected state enhancement
The selected tab in the bottom navigation SHALL display with font size +2px, weight 700, scale 1.08, and translateY(-2px) compared to unselected tabs.

#### Scenario: User on Home page
- **WHEN** user is on the Home page (`/`)
- **THEN** the "出发" tab displays with enhanced selected styling (larger, bolder, slightly raised)

#### Scenario: User navigates to another tab
- **WHEN** user taps "发现" or "足迹" tab
- **THEN** the previous tab returns to default styling and the new tab shows enhanced selected styling

### Requirement: Crisis and feedback overlays preserved
The crisis screen overlay (`runtime_mode === 'crisis_lock'`) and feedback prompt (`FeedbackPrompt` component) SHALL continue to function unchanged. The `ResumeCard` component SHALL also continue to function unchanged.

#### Scenario: Crisis mode active
- **WHEN** `runtime_mode` is `crisis_lock`
- **THEN** the crisis overlay appears on top of the redesigned Home page

#### Scenario: Pending feedback exists
- **WHEN** `pendingFeedback` is non-null
- **THEN** the `FeedbackPrompt` component renders above the Hero section
