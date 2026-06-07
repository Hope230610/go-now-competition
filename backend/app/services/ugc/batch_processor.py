"""UGC Batch Processor — bulk extraction of UGC features from review corpora."""

from __future__ import annotations

import asyncio
import csv
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.services.ugc.extractor import UGCExtractor
from app.services.ugc.models import UGCFeatureVector

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 10
DEFAULT_CONCURRENCY = 2
BATCH_INTERVAL_SECONDS = 5
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 10  # seconds


@dataclass
class BatchItem:
    """A single POI entry from the input file."""

    poi_id: str | None
    poi_name: str
    poi_type: str
    reviews: list[str]
    error: str | None = None


@dataclass
class BatchResult:
    """Result of a batch processing run."""

    total_processed: int = 0
    success_count: int = 0
    error_count: int = 0
    skipped_count: int = 0
    errors: list[dict[str, str]] = field(default_factory=list)


def _parse_json_input(path: str) -> list[BatchItem]:
    """Parse JSON input file into BatchItem list."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    items = []
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            items.append(BatchItem(
                poi_id=None, poi_name=f"entry_{i}", poi_type="unknown",
                reviews=[], error=f"Entry {i}: not a JSON object",
            ))
            continue

        poi_name = entry.get("poi_name", "").strip()
        poi_type = entry.get("poi_type", "").strip()

        if not poi_name:
            items.append(BatchItem(
                poi_id=entry.get("poi_id"), poi_name=f"entry_{i}",
                poi_type=poi_type or "unknown", reviews=[],
                error=f"Entry {i}: missing poi_name",
            ))
            continue

        reviews = entry.get("reviews", [])
        if isinstance(reviews, str):
            reviews = [reviews]

        items.append(BatchItem(
            poi_id=entry.get("poi_id"),
            poi_name=poi_name,
            poi_type=poi_type or "unknown",
            reviews=reviews,
        ))

    return items


def _parse_csv_input(path: str) -> list[BatchItem]:
    """Parse CSV input file into BatchItem list."""
    items = []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            poi_name = (row.get("poi_name") or "").strip()
            poi_type = (row.get("poi_type") or "").strip()

            if not poi_name:
                items.append(BatchItem(
                    poi_id=row.get("poi_id"), poi_name=f"row_{i}",
                    poi_type=poi_type or "unknown", reviews=[],
                    error=f"Row {i}: missing poi_name",
                ))
                continue

            reviews_raw = row.get("reviews", "[]")
            try:
                reviews = json.loads(reviews_raw)
                if isinstance(reviews, str):
                    reviews = [reviews]
            except json.JSONDecodeError:
                reviews = [reviews_raw] if reviews_raw else []

            items.append(BatchItem(
                poi_id=row.get("poi_id"),
                poi_name=poi_name,
                poi_type=poi_type or "unknown",
                reviews=reviews,
            ))

    return items


class UGCBatchProcessor:
    """Batch process UGC features from JSON/CSV input files.

    Processes POI reviews in batches with controlled concurrency,
    progress tracking, and incremental support (skip existing).
    """

    def __init__(
        self,
        batch_size: int = DEFAULT_BATCH_SIZE,
        concurrency: int = DEFAULT_CONCURRENCY,
    ) -> None:
        self._batch_size = batch_size
        self._concurrency = concurrency
        self._extractor = UGCExtractor()
        self._existing_poi_ids: set[str] = set()

    def parse_input(
        self, input_path: str, format: Literal["json", "csv"],
    ) -> list[BatchItem]:
        """Parse input file and return BatchItem list."""
        if format == "json":
            return _parse_json_input(input_path)
        return _parse_csv_input(input_path)

    async def process_batch(
        self,
        input_path: str,
        format: Literal["json", "csv"],
        db_session=None,
        force_refresh: bool = False,
        dry_run: bool = False,
    ) -> BatchResult:
        """Process a batch of POI reviews.

        Args:
            input_path: Path to JSON or CSV input file.
            format: Input file format.
            db_session: SQLAlchemy AsyncSession for DB operations.
            force_refresh: If True, re-process all entries ignoring cache.
            dry_run: If True, only parse and count, don't call LLM.

        Returns:
            BatchResult with processing statistics.
        """
        items = self.parse_input(input_path, format)
        result = BatchResult()

        # Count errors from parsing
        parse_errors = [item for item in items if item.error is not None]
        result.error_count += len(parse_errors)
        result.errors.extend([
            {"poi_name": item.poi_name, "error": item.error}
            for item in parse_errors if item.error
        ])

        valid_items = [item for item in items if item.error is None]

        if dry_run:
            result.total_processed = len(valid_items)
            logger.info(
                "DRY RUN: %d valid items to process (%d parse errors)",
                len(valid_items), len(parse_errors),
            )
            return result

        # Load existing UGC features for incremental processing
        if db_session and not force_refresh:
            await self._load_existing_poi_ids(valid_items, db_session)

        # Filter out items that already have UGC features
        if not force_refresh:
            to_process = [
                item for item in valid_items
                if not self._should_skip(item)
            ]
            result.skipped_count = len(valid_items) - len(to_process)
        else:
            to_process = valid_items

        logger.info(
            "Batch processing: %d total, %d to process, %d skipped",
            len(valid_items), len(to_process), result.skipped_count,
        )

        # Process in batches
        total_start = time.time()
        processed_count = 0

        for batch_start in range(0, len(to_process), self._batch_size):
            batch = to_process[batch_start:batch_start + self._batch_size]
            batch_num = batch_start // self._batch_size + 1
            total_batches = (len(to_process) + self._batch_size - 1) // self._batch_size

            batch_success, batch_errors = await self._process_single_batch(
                batch, db_session,
            )

            result.success_count += batch_success
            result.error_count += batch_errors
            processed_count += len(batch)
            result.total_processed = processed_count

            # Progress reporting
            elapsed = time.time() - total_start
            if processed_count > 0:
                rate = processed_count / elapsed
                remaining = len(to_process) - processed_count
                eta_seconds = remaining / rate if rate > 0 else 0
                logger.info(
                    "Batch %d/%d: %d/%d processed, %d success, ~%ds remaining",
                    batch_num, total_batches, processed_count,
                    len(to_process), batch_success, int(eta_seconds),
                )

            # Batch interval
            if batch_start + self._batch_size < len(to_process):
                await asyncio.sleep(BATCH_INTERVAL_SECONDS)

        total_elapsed = time.time() - total_start
        logger.info(
            "Batch complete: %d/%d success, %d errors, %d skipped in %.1fs",
            result.success_count, result.total_processed,
            result.error_count, result.skipped_count, total_elapsed,
        )

        return result

    async def _load_existing_poi_ids(
        self, items: list[BatchItem], db_session
    ) -> None:
        """Load existing UGC feature POI IDs from DB.

        Uses poi_id (Amap or internal) when available, falls back to poi_name.
        """
        from sqlalchemy import select
        from app.models.route import UGCFeature

        # Build lookup keys: prefer poi_id, fall back to poi_name
        lookup_keys: set[str] = set()
        for item in items:
            if item.poi_id:
                lookup_keys.add(item.poi_id)
            lookup_keys.add(item.poi_name)

        stmt = select(UGCFeature.poi_id).where(UGCFeature.poi_id.in_(lookup_keys))
        result = await db_session.execute(stmt)
        self._existing_poi_ids = {row[0] for row in result.all()}

    def _should_skip(self, item: BatchItem) -> bool:
        """Check if item should be skipped (already processed)."""
        key = item.poi_id or item.poi_name
        return key in self._existing_poi_ids

    async def _process_single_batch(
        self,
        batch: list[BatchItem],
        db_session,
    ) -> tuple[int, int]:
        """Process a single batch with controlled concurrency.

        Returns (success_count, error_count).
        """
        semaphore = asyncio.Semaphore(self._concurrency)
        success = 0
        errors = 0

        async def process_one(item: BatchItem) -> bool:
            nonlocal success, errors
            async with semaphore:
                features = await self._extract_with_retry(item)
                if features is None:
                    errors += 1
                    return False

                if db_session:
                    await self._store_features(item, features, db_session)

                success += 1
                return True

        tasks = [process_one(item) for item in batch]
        await asyncio.gather(*tasks, return_exceptions=True)

        return success, errors

    async def _extract_with_retry(
        self, item: BatchItem,
    ) -> UGCFeatureVector | None:
        """Extract UGC features with exponential backoff retry."""
        for attempt in range(MAX_RETRIES):
            try:
                features, _ = await self._extractor.extract(
                    poi_name=item.poi_name,
                    poi_type=item.poi_type,
                    reviews=item.reviews,
                )
                return features
            except Exception as e:
                if "429" in str(e) or "rate" in str(e).lower():
                    wait = RETRY_BACKOFF_BASE * (2 ** attempt)
                    logger.warning(
                        "Rate limited on %s, retrying in %ds (attempt %d/%d)",
                        item.poi_name, wait, attempt + 1, MAX_RETRIES,
                    )
                    await asyncio.sleep(wait)
                else:
                    logger.warning(
                        "Extraction failed for %s: %s", item.poi_name, e,
                    )
                    if attempt == MAX_RETRIES - 1:
                        return None
                    await asyncio.sleep(RETRY_BACKOFF_BASE)

        return None

    async def _store_features(
        self,
        item: BatchItem,
        features: UGCFeatureVector,
        db_session,
    ) -> None:
        """Store extracted features in the database.

        Uses poi_id (Amap ID) as the primary key when available,
        falls back to poi_name for backward compatibility.
        """
        from app.services.ugc.cache import UGCCacheService

        cache = UGCCacheService(db_session)
        poi_key = item.poi_id or item.poi_name
        await cache.put(poi_key, features, source="batch_llm")
