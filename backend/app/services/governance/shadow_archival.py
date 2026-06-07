"""Shadow log archival — clean up old shadow_policy_log entries.

Archives shadow_policy_log entries older than 7 days to prevent
unbounded growth. This is a maintenance task that should be run
periodically (e.g., daily via cron or scheduled task).

Governance: shadow log is append-only; archival is the only cleanup path.
Uses SET session variable to bypass the immutability trigger for
authorized administrative deletes only.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# Retention period for shadow policy log entries
SHADOW_LOG_RETENTION_DAYS = 7


async def archive_old_shadow_log_entries(
    db: AsyncSession,
    retention_days: int = SHADOW_LOG_RETENTION_DAYS,
) -> int:
    """Delete shadow_policy_log entries older than retention period.

    Returns the number of entries deleted.

    The shadow_policy_log table has a PostgreSQL immutability trigger.
    This function sets a session variable to bypass the trigger for
    authorized administrative deletes, then restores it.

    WARNING: This is the ONLY authorized DELETE path for shadow_policy_log.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    # Set session variable to authorize the delete
    await db.execute(text("SET LOCAL app.governance_archival = 'true'"))

    # Delete old entries (trigger checks for this session variable)
    result = await db.execute(
        text(
            "DELETE FROM shadow_policy_log WHERE timestamp < :cutoff"
        ),
        {"cutoff": cutoff},
    )
    deleted_count = result.rowcount
    await db.flush()

    # Clear the session variable
    await db.execute(text("RESET app.governance_archival"))

    if deleted_count > 0:
        logger.info(
            "shadow_log.archived",
            deleted_count=deleted_count,
            retention_days=retention_days,
            cutoff=cutoff.isoformat(),
        )

    return deleted_count
