## ADDED Requirements

### Requirement: Identity creation on device registration
The system SHALL create an Identity record when a new device_id is first registered. The Identity SHALL be of type "anonymous" and linked to a newly created User record.

#### Scenario: First device registration
- **WHEN** a device sends `POST /device/register` with a device_id not yet in `device_identities`
- **THEN** the system creates a new User row, a new Identity row (identity_type="anonymous"), and a new DeviceIdentity row, and returns `{identity_id, user_id}`

#### Scenario: Existing device re-registration
- **WHEN** a device sends `POST /device/register` with an existing device_id
- **THEN** the system returns the existing `{identity_id, user_id}` without creating new records, and updates `last_seen_at`

### Requirement: Identity resolution from device_id
The system SHALL resolve a device_id to an Identity (and associated user_id) via the `device_identities` table.

#### Scenario: Valid device_id
- **WHEN** a request includes header `X-Device-ID: <valid-uuid>`
- **THEN** the system resolves the corresponding Identity and user_id

#### Scenario: Missing device_id header
- **WHEN** a request does not include `X-Device-ID` header
- **THEN** the system SHALL reject the request with `401 Unauthorized`

#### Scenario: Unknown device_id
- **WHEN** a request includes an `X-Device-ID` not found in `device_identities`
- **THEN** the system SHALL reject the request with `401 Unauthorized`

### Requirement: Identity context injection
The middleware SHALL inject identity context into `request.state` for all downstream handlers.

#### Scenario: Context populated
- **WHEN** a request passes identity resolution successfully
- **THEN** `request.state.identity` contains the Identity object, `request.state.user_id` contains the user_id integer, and `request.state.runtime_session` contains the active RuntimeSession

#### Scenario: Context not mutated by middleware
- **WHEN** the middleware resolves identity context
- **THEN** the middleware SHALL NOT write to the database (no UPDATE, no INSERT)
