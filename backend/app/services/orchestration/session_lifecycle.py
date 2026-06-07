"""Session lifecycle service — handles session create/close with orchestration hooks.

Wraps IdentityRepository session operations and dispatches
CirculationJobs on session closure.
Also auto-abandons stale action sessions (MBAL).

Governance: session events flow through the governance-validated circulation loop.
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.identity import IdentityRepository

logger = structlog.get_logger(__name__)


class SessionLifecycleService:
    """Manages RuntimeSession lifecycle with orchestration integration."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._repo = IdentityRepository(db)

    async def close_session(
        self,
        session_id: int,
        user_id: int,
    ) -> None:
        """Close a RuntimeSession and dispatch post-session circulation.

        Called on explicit session close or idle timeout.
        """
        await self._repo.close_runtime_session(session_id)
        logger.info(
            "session.closed",
            session_id=session_id,
            user_id=user_id,
        )

        try:
            from app.services.orchestration.orchestrator import BehaviorRuntimeOrchestrator
            orchestrator = BehaviorRuntimeOrchestrator()
            await orchestrator.dispatch_session_circulation(
                db=self.db,
                user_id=user_id,
                session_id=session_id,
                events=[],
            )
        except Exception as e:
            logger.warning(
                "session.circulation_dispatch_failed",
                session_id=session_id,
                error=str(e),
            )

        # MBAL: Auto-abandon stale action sessions on session close
        await self._cleanup_stale_action_sessions()

    async def _cleanup_stale_action_sessions(self) -> None:
        """Auto-abandon action sessions older than 4h without state change."""
        try:
            from app.repositories.action_session import ActionSessionRepository
            repo = ActionSessionRepository(self.db)
            count = await repo.auto_abandon_stale(hours=4)
            if count > 0:
                logger.info(
                    "action.sessions.auto_abandoned",
                    count=count,
                )
        except Exception as e:
            logger.warning(
                "action.sessions.cleanup_failed",
                error=str(e),
            )
