"""Shadow Correlator — Observational telemetry for behavioral signatures.

Reads archetype behavioral signatures (Plane B) and records
selection ↔ annotation ↔ outcome correlations. This module is
structurally decoupled from the operational pipeline (Plane A).

It MUST NOT:
- Import from spec/runtime/ or spec/compiler/
- Influence scoring, filtering, or selection
- Be imported by any pipeline module

Usage:
    correlator = ShadowCorrelator()
    correlator.record_selection(
        archetype_id="quiet_cafe",
        cognitive_snapshot={"energy_level": "depleted", "recovery_need": "high"},
    )
    correlator.record_outcome(record_id, outcome="accepted")
    correlations = correlator.get_correlations()
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import structlog
import yaml

logger = structlog.get_logger(__name__)

_SIGNATURES_DIR = Path(__file__).resolve().parent.parent / "emotion_space"
_MANIFEST_PATH = _SIGNATURES_DIR / "archetype_manifest.yaml"
_SIGNATURES_PATH = _SIGNATURES_DIR / "archetype_behavioral_signatures.yaml"


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class CorrelationRecord:
    """A single selection ↔ annotation ↔ outcome correlation."""
    record_id: str
    archetype_id: str
    annotation: dict[str, Any] | None
    cognitive_snapshot: dict[str, Any]
    outcome: str | None = None  # "accepted" | "rejected" | "dwell" | None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    outcome_recorded_at: str | None = None


@dataclass
class ShadowIndex:
    """In-memory index mapping archetype IDs to their behavioral signatures."""
    manifest_ids: list[str]
    signatures: dict[str, dict[str, Any]]
    loaded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ---------------------------------------------------------------------------
# Shadow Correlator
# ---------------------------------------------------------------------------

class ShadowCorrelator:
    """Observational telemetry layer for behavioral signature correlations.

    Builds its index from archetype_manifest.yaml (the shared ID contract)
    and reads behavioral signatures from the sidecar file. Stores correlation
    records in memory (append-only).

    This module is on Plane B (Interpretive). It MUST NOT import from
    Plane A modules (spec/runtime/, spec/compiler/, spec/core/).
    """

    def __init__(self) -> None:
        self._index: ShadowIndex | None = None
        self._records: list[CorrelationRecord] = []
        self._next_id = 1

    def load_index(self) -> ShadowIndex:
        """Load manifest and build shadow index from sidecar signatures.

        Returns the built index. If files are missing, returns empty index
        with a warning (graceful degradation — shadow layer must not crash pipeline).
        """
        manifest_ids: list[str] = []
        signatures: dict[str, dict[str, Any]] = {}

        # Load manifest
        if _MANIFEST_PATH.exists():
            try:
                with open(_MANIFEST_PATH, encoding="utf-8") as f:
                    manifest_data = yaml.safe_load(f)
                manifest_ids = manifest_data.get("archetype_ids", [])
            except Exception as e:
                logger.warning("shadow_correlator.manifest_load_failed", error=str(e))
        else:
            logger.warning("shadow_correlator.manifest_not_found", path=str(_MANIFEST_PATH))

        # Load signatures
        if _SIGNATURES_PATH.exists():
            try:
                with open(_SIGNATURES_PATH, encoding="utf-8") as f:
                    sig_data = yaml.safe_load(f)
                raw_sigs = sig_data.get("signatures", {})
                # Only index IDs present in manifest
                for arch_id in manifest_ids:
                    if arch_id in raw_sigs:
                        signatures[arch_id] = raw_sigs[arch_id]
            except Exception as e:
                logger.warning("shadow_correlator.signatures_load_failed", error=str(e))
        else:
            logger.warning("shadow_correlator.signatures_not_found", path=str(_SIGNATURES_PATH))

        self._index = ShadowIndex(
            manifest_ids=manifest_ids,
            signatures=signatures,
        )

        logger.info(
            "shadow_correlator.index_built",
            manifest_count=len(manifest_ids),
            signature_count=len(signatures),
        )

        return self._index

    def get_index(self) -> ShadowIndex | None:
        """Return the current shadow index, or None if not loaded."""
        return self._index

    def record_selection(
        self,
        archetype_id: str,
        cognitive_snapshot: dict[str, Any],
    ) -> CorrelationRecord:
        """Record a selection event with its annotation snapshot.

        Args:
            archetype_id: The archetype selected by the pipeline
            cognitive_snapshot: Frozen copy of cognitive state at selection time

        Returns:
            CorrelationRecord with the annotation attached (if available)
        """
        if self._index is None:
            self.load_index()

        annotation = self._index.signatures.get(archetype_id) if self._index else None

        record = CorrelationRecord(
            record_id=f"SHADOW-{self._next_id:06d}",
            archetype_id=archetype_id,
            annotation=annotation,
            cognitive_snapshot=cognitive_snapshot,
        )
        self._next_id += 1
        self._records.append(record)

        logger.info(
            "shadow_correlator.selection_recorded",
            record_id=record.record_id,
            archetype_id=archetype_id,
            has_annotation=annotation is not None,
        )

        return record

    def record_outcome(self, record_id: str, outcome: str) -> bool:
        """Record the outcome for a previously recorded selection.

        Args:
            record_id: The record ID from record_selection
            outcome: "accepted" | "rejected" | "dwell" | etc.

        Returns:
            True if record was found and updated, False otherwise
        """
        for record in self._records:
            if record.record_id == record_id:
                record.outcome = outcome
                record.outcome_recorded_at = datetime.now(timezone.utc).isoformat()
                logger.info(
                    "shadow_correlator.outcome_recorded",
                    record_id=record_id,
                    outcome=outcome,
                )
                return True

        logger.warning("shadow_correlator.record_not_found", record_id=record_id)
        return False

    def get_correlations(self) -> list[CorrelationRecord]:
        """Return all stored correlation records (read-only view)."""
        return list(self._records)

    def get_stats(self) -> dict[str, Any]:
        """Return summary statistics of recorded correlations."""
        if not self._records:
            return {"total_records": 0}

        archetype_counts: dict[str, int] = {}
        outcome_counts: dict[str, int] = {}
        annotation_coverage = 0

        for record in self._records:
            archetype_counts[record.archetype_id] = archetype_counts.get(record.archetype_id, 0) + 1
            if record.outcome:
                outcome_counts[record.outcome] = outcome_counts.get(record.outcome, 0) + 1
            if record.annotation is not None:
                annotation_coverage += 1

        return {
            "total_records": len(self._records),
            "archetype_distribution": archetype_counts,
            "outcome_distribution": outcome_counts,
            "annotation_coverage": annotation_coverage,
            "annotation_coverage_rate": round(annotation_coverage / len(self._records), 3),
        }
