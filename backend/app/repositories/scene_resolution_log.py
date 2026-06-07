"""Repository for SceneResolutionLog entity (immutable audit trail)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.scene_resolution_log import SceneResolutionLog


class SceneResolutionLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        *,
        session_id: int,
        input_tags: list[dict],
        input_confidence: float | None = None,
        matched_rules: list[dict],
        output_candidates: list[dict],
        top_scene_id: str | None = None,
        top_confidence: float | None = None,
        low_confidence: bool = False,
    ) -> SceneResolutionLog:
        log = SceneResolutionLog(
            session_id=session_id,
            input_tags=input_tags,
            input_confidence=str(input_confidence) if input_confidence else None,
            matched_rules=matched_rules,
            output_candidates=output_candidates,
            top_scene_id=top_scene_id,
            top_confidence=str(top_confidence) if top_confidence else None,
            low_confidence=low_confidence,
        )
        self.db.add(log)
        await self.db.flush()
        return log

    async def get_by_session_id(self, session_id: int) -> SceneResolutionLog | None:
        result = await self.db.execute(
            select(SceneResolutionLog).where(
                SceneResolutionLog.session_id == session_id
            ).order_by(SceneResolutionLog.created_at.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_low_confidence_count(self, days: int = 7) -> int:
        """Count low-confidence resolutions in the last N days."""
        from datetime import datetime, timezone, timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self.db.execute(
            select(SceneResolutionLog).where(
                SceneResolutionLog.low_confidence == True,
                SceneResolutionLog.created_at > cutoff,
            )
        )
        return len(result.scalars().all())
