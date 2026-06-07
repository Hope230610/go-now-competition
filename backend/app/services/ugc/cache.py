"""UGC Cache Service — persists and retrieves UGC feature vectors."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import UGCFeature
from app.services.ugc.models import UGCFeatureVector

logger = logging.getLogger(__name__)

_CACHE_TTL_DAYS = 7


class UGCCacheService:
    """Manages UGC feature vector cache in PostgreSQL.

    Supports stale-while-revalidate: expired entries are returned
    while async re-extraction is triggered.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, poi_id: str) -> UGCFeatureVector | None:
        """Get cached UGC features for a POI.

        Returns None if no cache entry exists.
        """
        stmt = select(UGCFeature).where(UGCFeature.poi_id == poi_id)
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()

        if row is None:
            return None

        return UGCFeatureVector(
            quiet_score=row.quiet_score,
            crowd_score=row.crowd_score,
            wait_risk=row.wait_risk,
            solo_friendly=row.solo_friendly,
            date_friendly=row.date_friendly,
            recovery_value=row.recovery_value,
            noise_level=getattr(row, "noise_level", 0.5),
        )

    async def is_expired(self, poi_id: str) -> bool:
        """Check if the cached entry has expired (older than TTL)."""
        stmt = select(UGCFeature).where(UGCFeature.poi_id == poi_id)
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()

        if row is None:
            return True

        if row.updated_at is None:
            return True

        cutoff = datetime.now(timezone.utc) - timedelta(days=_CACHE_TTL_DAYS)
        return row.updated_at < cutoff

    async def put(
        self,
        poi_id: str,
        features: UGCFeatureVector,
        source: str = "llm",
    ) -> None:
        """Store or update UGC features for a POI."""
        stmt = select(UGCFeature).where(UGCFeature.poi_id == poi_id)
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing is not None:
            existing.quiet_score = features.quiet_score
            existing.crowd_score = features.crowd_score
            existing.wait_risk = features.wait_risk
            existing.solo_friendly = features.solo_friendly
            existing.date_friendly = features.date_friendly
            existing.recovery_value = features.recovery_value
            existing.noise_level = features.noise_level
            existing.source = source
            existing.updated_at = datetime.now(timezone.utc)
        else:
            row = UGCFeature(
                poi_id=poi_id,
                quiet_score=features.quiet_score,
                crowd_score=features.crowd_score,
                wait_risk=features.wait_risk,
                solo_friendly=features.solo_friendly,
                date_friendly=features.date_friendly,
                recovery_value=features.recovery_value,
                noise_level=features.noise_level,
                source=source,
            )
            self.db.add(row)

        await self.db.flush()
        logger.info("UGC features cached for poi_id=%s (source=%s)", poi_id, source)

    async def get_or_none_if_expired(
        self, poi_id: str
    ) -> tuple[UGCFeatureVector | None, bool]:
        """Get cached features. Returns (features, is_expired).

        If no entry exists, returns (None, True).
        """
        stmt = select(UGCFeature).where(UGCFeature.poi_id == poi_id)
        result = await self.db.execute(stmt)
        row = result.scalar_one_or_none()

        if row is None:
            return None, True

        features = UGCFeatureVector(
            quiet_score=row.quiet_score,
            crowd_score=row.crowd_score,
            wait_risk=row.wait_risk,
            solo_friendly=row.solo_friendly,
            date_friendly=row.date_friendly,
            recovery_value=row.recovery_value,
            noise_level=getattr(row, "noise_level", 0.5),
        )

        is_expired = True
        if row.updated_at is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=_CACHE_TTL_DAYS)
            is_expired = row.updated_at < cutoff

        return features, is_expired
