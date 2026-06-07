## ADDED Requirements

### Requirement: Place contextual attributes
Each `PlaceEmotion` record SHALL include a `contextual_attrs` JSONB field containing validated atmosphere, crowd, setting, and noise attributes.

#### Scenario: Place with full contextual attributes
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "quiet", "crowd_level": "low", "setting": "indoor", "noise_level": "low"}`
- **THEN** the record is persisted and retrievable with all four attributes intact

#### Scenario: Place with partial contextual attributes
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "serene"}`
- **THEN** the record is persisted with only the provided attribute; unspecified attributes are `null`

#### Scenario: Invalid contextual attribute value
- **WHEN** a PlaceEmotion is created with contextual_attrs `{"atmosphere": "chaotic"}`
- **THEN** the system returns `422 Unprocessable Entity` with validation error indicating invalid atmosphere value

### Requirement: Contextual attribute allowed values
The system SHALL enforce the following allowed values for contextual attributes:
- `atmosphere`: `"quiet"`, `"lively"`, `"serene"`, `"energetic"`, `"cozy"`, `"modern"`
- `crowd_level`: `"empty"`, `"low"`, `"moderate"`, `"busy"`, `"packed"`
- `setting`: `"indoor"`, `"outdoor"`, `"semi-outdoor"`
- `noise_level`: `"silent"`, `"low"`, `"moderate"`, `"loud"`

#### Scenario: All allowed values accepted
- **WHEN** any valid combination of contextual attributes is submitted
- **THEN** the system accepts and persists the record

#### Scenario: Unknown attribute key rejected
- **WHEN** a request includes `{"unknown_field": "value"}`
- **THEN** the system returns `422 Unprocessable Entity`

### Requirement: Contextual attributes in emotion-to-place matching
The emotion-to-place matching step SHALL consider `contextual_attrs` when computing PlaceEmotion weights. Mismatches between user's stated context preference and place attributes SHALL reduce the match weight.

#### Scenario: Context match boosts weight
- **WHEN** a user's scenario context indicates "quiet" preference and a place has `contextual_attrs.atmosphere = "quiet"`
- **THEN** the effective match weight is the base weight with a +0.05 contextual boost

#### Scenario: Context mismatch reduces weight
- **WHEN** a user's scenario context indicates "quiet" preference and a place has `contextual_attrs.atmosphere = "lively"`
- **THEN** the effective match weight is the base weight with a -0.10 contextual penalty

#### Scenario: No contextual attributes available
- **WHEN** a PlaceEmotion has null or empty `contextual_attrs`
- **THEN** the base weight is used without adjustment (no penalty, no boost)

### Requirement: Dynamic tag updates from feedback
The system SHALL support updating `PlaceEmotion.contextual_attrs` based on accumulated user feedback signals. Updates SHALL be additive — new feedback values supplement existing attributes, never overwrite unrelated ones.

#### Scenario: Feedback-driven tag update
- **WHEN** multiple users submit feedback indicating a place is "crowded" and the current `crowd_level` is `"low"`
- **THEN** the system may update `crowd_level` to `"moderate"` based on feedback aggregation rules

#### Scenario: Conflicting feedback handled by recency
- **WHEN** recent feedback suggests "busy" but older feedback suggests "quiet"
- **THEN** the system weights recent feedback more heavily (recency-weighted average)

### Requirement: Place tag management API
The system SHALL expose `PATCH /api/v1/places/{place_id}/tags` to update contextual attributes for a place's emotion associations.

#### Scenario: Successful tag update
- **WHEN** an admin request patches contextual_attrs with valid values
- **THEN** the system updates the PlaceEmotion record and returns `200 OK` with the updated attributes

#### Scenario: Tag update on non-existent place
- **WHEN** a tag update targets a place_id that does not exist
- **THEN** the system returns `404 Not Found`

#### Scenario: Tag update on place without PlaceEmotion
- **WHEN** a tag update targets a place_id that exists but has no PlaceEmotion records
- **THEN** the system returns `404 Not Found` (no emotion association to tag)
