"""Alembic environment configuration — async PostgreSQL.

Supports:
- Async migration execution (alembic upgrade/downgrade)
- Offline mode (SQL file generation)
- Autogenerate with async engine (Alembic 1.12+)

Model registry: imports app.models.Base.metadata via centralized import.
"""
import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool, create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Alembic Config object
config = context.config

# Logging configuration from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---------------------------------------------------------------------------
# Import ALL models so that Base.metadata knows about every table.
# This import MUST happen before target_metadata is assigned.
# ---------------------------------------------------------------------------
from app.models import Base  # noqa: E402

target_metadata = Base.metadata

# ---------------------------------------------------------------------------
# Database URL resolution:
#   1. DATABASE_URL environment variable (production / docker)
#   2. sqlalchemy.url from alembic.ini (local development fallback)
# ---------------------------------------------------------------------------
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    config.get_main_option("sqlalchemy.url"),
)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Generates SQL script without connecting to the database.
    Useful for reviewing migration SQL or executing against a
    database that cannot be reached from this environment.
    """
    url = DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # Render ENUM types inline to avoid create_type duplication
        render_as_batch=False,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with a given synchronous connection.

    Called within the async connection.run_sync bridge.
    """
    def _include_name(name, type_, parent_names):
        # Exclude PostGIS extension types from autogenerate
        if type_ == "type" and name in ("geography", "geometry"):
            return False
        return True

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_name=_include_name,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' async mode.

    Creates an async engine, connects, and runs migrations through
    the sync bridge (connection.run_sync).
    """
    connectable = async_engine_from_config(
        # Extract section from alembic.ini
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        # Override URL with environment variable if available
        url=DATABASE_URL,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    Uses synchronous psycopg2 driver for alembic to avoid asyncpg
    Windows connection issues (WinError 64 / ConnectionResetError).
    """
    import re

    # Convert async URL to sync for alembic
    sync_url = re.sub(r"postgresql\+asyncpg://", "postgresql+psycopg2://", DATABASE_URL)
    connectable = create_engine(sync_url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        do_run_migrations(connection)

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
