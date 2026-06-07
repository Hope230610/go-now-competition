## ADDED Requirements

### Requirement: Docker Compose starts all services
The system SHALL start both the API service and PostgreSQL database via `docker-compose up` without errors.

#### Scenario: Successful container startup
- **WHEN** `docker-compose up -d` is executed in `backend/`
- **THEN** both `api` and `db` containers reach `running` state within 60 seconds

#### Scenario: API health endpoint responds
- **WHEN** the API container is running
- **THEN** `GET /health` returns HTTP 200 with body containing `{"status": "ok"}`

#### Scenario: PostgreSQL passes healthcheck
- **WHEN** the db container is running
- **THEN** `pg_isready -U postgres` returns success
- **THEN** the container healthcheck status is `healthy`

### Requirement: Services communicate over Docker network
The API service SHALL connect to PostgreSQL using the Docker-internal hostname `db`.

#### Scenario: Database connection string
- **WHEN** the API container starts
- **THEN** it uses `DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/go_now`
- **THEN** the connection succeeds (no connection refused errors in logs)
