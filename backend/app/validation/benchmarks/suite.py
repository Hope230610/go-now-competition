"""BenchmarkSuite — loads and queries benchmark cases from disk."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.validation.benchmarks.models import BenchmarkCase, CaseNotFoundError

logger = logging.getLogger(__name__)

_CASES_DIR = Path(__file__).parent / "cases"


class BenchmarkSuite:
    """Load and query benchmark cases from JSON files on disk."""

    def __init__(self, cases_dir: Path | None = None) -> None:
        self._cases_dir = cases_dir or _CASES_DIR
        self._cache: list[BenchmarkCase] | None = None

    def load_all(self) -> list[BenchmarkCase]:
        """Load all benchmark cases from all scene type subdirectories."""
        if self._cache is not None:
            return list(self._cache)

        cases: list[BenchmarkCase] = []
        if not self._cases_dir.exists():
            logger.warning("BenchmarkSuite: cases dir not found: %s", self._cases_dir)
            return cases

        for scene_dir in sorted(self._cases_dir.iterdir()):
            if not scene_dir.is_dir():
                continue
            for json_file in sorted(scene_dir.glob("*.json")):
                try:
                    data = json.loads(json_file.read_text(encoding="utf-8"))
                    case = BenchmarkCase(**data)
                    cases.append(case)
                except Exception as e:
                    logger.error("BenchmarkSuite: failed to load %s: %s", json_file, e)

        self._cache = cases
        logger.info("BenchmarkSuite: loaded %d cases", len(cases))
        return list(cases)

    def load_by_scene(self, scene_type: str) -> list[BenchmarkCase]:
        """Load cases filtered by scene type."""
        return [c for c in self.load_all() if c.scene_type == scene_type]

    def load_by_difficulty(self, difficulty: str) -> list[BenchmarkCase]:
        """Load cases filtered by difficulty level."""
        return [c for c in self.load_all() if c.difficulty == difficulty]

    def get_case(self, case_id: str) -> BenchmarkCase:
        """Get a specific case by ID. Raises CaseNotFoundError if not found."""
        for case in self.load_all():
            if case.id == case_id:
                return case
        raise CaseNotFoundError(case_id)

    def clear_cache(self) -> None:
        """Clear the internal cache to force reload on next access."""
        self._cache = None
