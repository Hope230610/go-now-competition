## ADDED Requirements

### Requirement: Device registration endpoint
The system SHALL expose `POST /api/v1/device/register` to register a device and bind it to an identity.

#### Scenario: Register new device
- **WHEN** frontend sends `{device_id: "uuid", platform: "web"}`
- **THEN** system creates User, Identity, and DeviceIdentity records, returns `{identity_id: 1, user_id: 1}`

#### Scenario: Register existing device
- **WHEN** frontend sends a device_id that already exists in `device_identities`
- **THEN** system returns the existing `{identity_id, user_id}` and updates `last_seen_at`

#### Scenario: Missing device_id
- **WHEN** request body is missing `device_id`
- **THEN** system returns `422 Unprocessable Entity`

### Requirement: Frontend device identity management
The frontend SHALL generate a device_id on first launch, persist it in localStorage, and include it as `X-Device-ID` header on all API requests.

#### Scenario: First launch
- **WHEN** the app opens and no device_id exists in localStorage
- **THEN** the frontend generates a UUID via `crypto.randomUUID()`, stores it in localStorage, and calls `POST /device/register`

#### Scenario: Subsequent launch
- **WHEN** the app opens and a device_id exists in localStorage
- **THEN** the frontend uses the existing device_id and sends `X-Device-ID` header on all requests

#### Scenario: Device registration failure
- **WHEN** `POST /device/register` fails
- **THEN** the frontend retries once, and if still failing, proceeds without identity (graceful degradation)

### Requirement: All API requests include X-Device-ID
The frontend SHALL include `X-Device-ID` header on every API request.

#### Scenario: Request with device_id
- **WHEN** the frontend calls any API endpoint
- **THEN** the request includes header `X-Device-ID: <stored-uuid>`

#### Scenario: Event service requests
- **WHEN** the frontend calls eventService functions (trackDelivered, trackClicked, trackSaved)
- **THEN** the requests include `X-Device-ID` header
