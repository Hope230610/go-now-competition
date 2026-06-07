## MODIFIED Requirements

### Requirement: Place tag management API
The system SHALL expose `PATCH /api/v1/places/{place_id}/tags` to update contextual attributes for a place's emotion associations. The endpoint SHALL validate attribute values against the allowed enum sets before persistence.

#### Scenario: Successful tag update
- **WHEN** an admin request patches contextual_attrs with valid values
- **THEN** the system updates the PlaceEmotion record and returns `200 OK` with the updated attributes

#### Scenario: Tag update on non-existent place
- **WHEN** a tag update targets a place_id that does not exist
- **THEN** the system returns `404 Not Found`

#### Scenario: Tag update on place without PlaceEmotion
- **WHEN** a tag update targets a place_id that exists but has no PlaceEmotion records
- **THEN** the system returns `404 Not Found` (no emotion association to tag)

#### Scenario: Tag update with invalid attribute value
- **WHEN** a tag update includes `atmosphere: "chaotic"` which is not in the allowed values
- **THEN** the system returns `422 Unprocessable Entity` with validation error
