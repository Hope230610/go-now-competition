"""UGC Intelligence Layer — extract structured features from user reviews."""

from app.services.ugc.models import UGCFeatureVector
from app.services.ugc.extractor import UGCExtractor
from app.services.ugc.cache import UGCCacheService

__all__ = ["UGCFeatureVector", "UGCExtractor", "UGCCacheService"]
