## ADDED Requirements

### Requirement: Recommendation item MUST contain real place data
Every `RecommendationItemOutput` returned by the pipeline SHALL contain: `place_name` (string, non-empty), `place_area` (string, e.g., "西湖区"), `place_address` (string, full street address), `atmosphere_description` (string, 1-2 sentences), and `emotion_rationale` (string). The `place_name` field SHALL be validated against the POI retrieval results — if the LLM generates a place name not in the retrieval results, the system SHALL replace it with the top-ranked POI candidate's name.

**Field population mapping** (P2 alignment decision):
- `place_name` → LLM expression output (validated against POI candidates), or POI candidate name on correction
- `place_area` → `POICandidate.district` or `POICandidate.city` (Step 3.25 enrichment)
- `place_address` → `POICandidate.address` (Step 3.25 enrichment)
- `atmosphere_description` → `POICandidate.atmosphere_summary` (Step 3.25 enrichment)
- `emotion_rationale` → LLM expression output (prompt requests this field), falls back to `reason` if absent

#### Scenario: LLM generates grounded place name
- **WHEN** POI candidates include "天目里" and the LLM generates `place_name: "天目里"`
- **THEN** the recommendation item passes validation with `place_name: "天目里"`

#### Scenario: LLM generates hallucinated place name
- **WHEN** POI candidates include "天目里" but the LLM generates `place_name: "某个很美的地方"`
- **THEN** the validation layer replaces `place_name` with "天目里" (top-ranked candidate)

#### Scenario: No POI candidates available
- **WHEN** POI retrieval returned empty and city fallback is used
- **THEN** `place_name` contains the city fallback value (e.g., "杭州·湖滨步行街") and `place_area` contains the city name

### Requirement: Recommendation rendering output contract
The recommendation rendering SHALL produce a JSON structure per item containing: `place_name` (string), `place_area` (string), `place_address` (string), `atmosphere_tags` (list of strings), `atmosphere_description` (string, 1-2 sentences), `emotion_rationale` (string, explains why this place matches the user's emotional state), `motivation_message` (string, behavioral nudge), `image_url` (string, nullable), and `map_search_query` (string, optimized for map search).

#### Scenario: Complete recommendation item
- **WHEN** the pipeline recommends "天目里" for a user who wants to take photos
- **THEN** the output contains: `place_name: "天目里"`, `place_area: "西湖区"`, `atmosphere_tags: ["aesthetic", "urban", "open_space"]`, `atmosphere_description: "开放式街区，灯光温暖，适合慢慢走着拍照"`, `emotion_rationale: "这种不急不慢的空间感，适合你现在想记录点什么的心情"`, `motivation_message: "不需要拍出大片，出门走走就已经很好了"`, `map_search_query: "天目里 杭州"`

#### Scenario: Map search query is user-actionable
- **WHEN** the frontend renders the recommendation
- **THEN** `map_search_query` is a string that, when used in a map app search, returns the correct location (e.g., "天目里 杭州", not "想去的地方")

### Requirement: Prohibition of abstract placeholder words
The recommendation rendering layer SHALL enforce a blocklist of abstract placeholder words: "想去的地方", "户外", "某个地方", "适合你的地点", "出门探索", "附近", "街道", "目的地". Any output containing these exact strings in `place_name` or `place_area` SHALL be rejected and re-rendered using the city fallback.

#### Scenario: Abstract word detected and replaced
- **WHEN** LLM output contains `place_name: "想去的地方"`
- **THEN** the validation layer rejects this item and replaces `place_name` with the city fallback value

#### Scenario: Partial match on blocklist
- **WHEN** LLM output contains `place_name: "户外咖啡馆"`
- **THEN** the validation layer detects "户外" substring match and flags for replacement

### Requirement: Multi-item recommendation consistency
When the pipeline generates multiple recommendation items (default: 3), each item SHALL reference a different real place. Duplicate `place_name` values across items SHALL trigger re-retrieval for the duplicate item using the next-ranked POI candidate.

#### Scenario: Three distinct places recommended
- **WHEN** the pipeline generates 3 recommendation items
- **THEN** all 3 items have distinct `place_name` values

#### Scenario: Duplicate detected and resolved
- **WHEN** items 1 and 2 both have `place_name: "天目里"`
- **THEN** item 2 is re-rendered using the 2nd-ranked POI candidate's name
