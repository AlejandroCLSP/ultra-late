"""
spec_loader.py — SpecificationPoint seed data loader.

Loads JSON seed data files produced by spec_extractor.py and creates
SpecificationPoint records in the database.

Idempotent: existing records (matched on exam_board + subject + code + spec_version)
are skipped. Re-running the loader will not create duplicates.

Supports both pre-reform and current spec version files.

Usage:
    from app.services.spec_loader import SpecLoader

    # Load all seed files for a single board/subject/level:
    loader = SpecLoader(db_session)
    result = loader.load_from_file(
        json_path="seed_data/specpoints_economics_ocr_gcse.json",
        board="OCR",
        subject="Economics",
        qualification_level="GCSE",
    )
    print(result.created, result.skipped, result.errors)

    # Convenience: load all six standard seed files at once:
    loader.load_all_seed_files(seed_data_dir="backend/seed_data")

CLI:
    python -m app.services.spec_loader --seed-dir backend/seed_data
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Mapping from JSON file basename to (board, subject, qualification_level)
SEED_FILE_MAP = {
    "specpoints_economics_ocr_gcse.json": ("OCR", "Economics", "GCSE"),
    "specpoints_economics_ocr_alevel.json": ("OCR", "Economics", "A_LEVEL"),
    "specpoints_cs_ocr_gcse.json": ("OCR", "Computer Science", "GCSE"),
    "specpoints_cs_ocr_alevel.json": ("OCR", "Computer Science", "A_LEVEL"),
    "specpoints_maths_aqa_gcse.json": ("AQA", "Mathematics", "GCSE"),
    "specpoints_maths_aqa_alevel.json": ("AQA", "Mathematics", "A_LEVEL"),
}


@dataclass
class LoadResult:
    """Result of a single seed file load operation.

    Attributes:
        created: Number of new SpecificationPoint records created.
        skipped: Number of records skipped (already existed).
        errors: List of error messages for individual records.
        total: Total records in the input file.
    """
    created: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    total: int = 0


class SpecLoader:
    """Loads SpecificationPoint records from JSON seed files into the database.

    Args:
        db: SQLAlchemy Session.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    def load_from_file(
        self,
        json_path: str | Path,
        board: Optional[str] = None,
        subject: Optional[str] = None,
        qualification_level: Optional[str] = None,
    ) -> LoadResult:
        """Load spec points from a single JSON seed file.

        The JSON file must be a list of dicts with the fields:
            exam_board, subject, qualification_level, code, description,
            spec_version, parent_code, is_active

        board/subject/qualification_level args override values in the JSON
        if provided (useful for batch loading with a filename map).

        Args:
            json_path: Path to the JSON seed file.
            board: Optional override for exam_board field.
            subject: Optional override for subject field.
            qualification_level: Optional override for qualification_level field.

        Returns:
            LoadResult with creation/skip counts.
        """
        from app.models.specification import SpecificationPoint

        result = LoadResult()
        json_path = Path(json_path)

        if not json_path.exists():
            result.errors.append(f"File not found: {json_path}")
            return result

        try:
            records = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            result.errors.append(f"JSON parse error: {exc}")
            return result

        if not isinstance(records, list):
            result.errors.append("JSON must be a list of spec point objects")
            return result

        result.total = len(records)

        for i, record in enumerate(records):
            try:
                self._load_single(
                    record,
                    board_override=board,
                    subject_override=subject,
                    qualification_level_override=qualification_level,
                    result=result,
                )
            except Exception as exc:
                result.errors.append(f"Record {i}: {exc}")

        try:
            self._db.commit()
        except Exception as exc:
            self._db.rollback()
            result.errors.append(f"DB commit failed: {exc}")

        logger.info(
            "spec_loader: %s → created=%d skipped=%d errors=%d",
            json_path.name,
            result.created,
            result.skipped,
            len(result.errors),
        )
        return result

    def _load_single(
        self,
        record: dict,
        board_override: Optional[str],
        subject_override: Optional[str],
        qualification_level_override: Optional[str],
        result: LoadResult,
    ) -> None:
        """Load a single spec point record, skipping if already exists."""
        from app.models.specification import SpecificationPoint

        # Resolve fields (override > record > error)
        exam_board = board_override or record.get("exam_board", "")
        subject = subject_override or record.get("subject", "")
        qualification_level = (
            qualification_level_override or record.get("qualification_level", "")
        )
        code = record.get("code", "")
        description = record.get("description", "")
        spec_version = record.get("spec_version", "Current")
        parent_code = record.get("parent_code")  # may be None
        is_active = record.get("is_active", True)

        # Validate required fields
        if not all([exam_board, subject, qualification_level, code, description]):
            result.errors.append(
                f"Record with code={code!r}: missing required fields "
                f"(board={exam_board!r}, subject={subject!r}, "
                f"level={qualification_level!r})"
            )
            return

        # Idempotency check: skip if (board, subject, qualification_level, code, spec_version) exists
        existing = (
            self._db.query(SpecificationPoint)
            .filter(
                SpecificationPoint.exam_board == exam_board,
                SpecificationPoint.subject == subject,
                SpecificationPoint.qualification_level == qualification_level,
                SpecificationPoint.code == code,
                SpecificationPoint.spec_version == spec_version,
            )
            .first()
        )
        if existing:
            result.skipped += 1
            return

        sp = SpecificationPoint(
            exam_board=exam_board,
            subject=subject,
            qualification_level=qualification_level,
            code=code,
            description=description,
            spec_version=spec_version,
            parent_code=parent_code,
            is_active=is_active,
        )
        self._db.add(sp)
        result.created += 1

    def load_all_seed_files(self, seed_data_dir: str | Path) -> dict[str, LoadResult]:
        """Load all standard seed files from the given directory.

        Iterates over SEED_FILE_MAP and loads each file if it exists.

        Returns:
            Dict mapping filename to LoadResult.
        """
        seed_dir = Path(seed_data_dir)
        results: dict[str, LoadResult] = {}

        for filename, (board, subject, level) in SEED_FILE_MAP.items():
            json_path = seed_dir / filename
            if not json_path.exists():
                logger.warning("Seed file not found, skipping: %s", json_path)
                results[filename] = LoadResult(errors=[f"File not found: {json_path}"])
                continue

            result = self.load_from_file(
                json_path=json_path,
                board=board,
                subject=subject,
                qualification_level=level,
            )
            results[filename] = result

        return results


# ---------------------------------------------------------------------------
# Standalone loading function (for use in Alembic seeding or startup hooks)
# ---------------------------------------------------------------------------

def seed_spec_points(db: Session, seed_data_dir: str | Path) -> None:
    """Seed all standard spec point files into the database.

    Safe to call multiple times (idempotent).

    Args:
        db: SQLAlchemy session.
        seed_data_dir: Directory containing specpoints_*.json files.
    """
    loader = SpecLoader(db)
    results = loader.load_all_seed_files(seed_data_dir)

    total_created = sum(r.created for r in results.values())
    total_skipped = sum(r.skipped for r in results.values())
    total_errors = sum(len(r.errors) for r in results.values())

    logger.info(
        "spec_loader seed_spec_points: created=%d skipped=%d errors=%d",
        total_created,
        total_skipped,
        total_errors,
    )

    if total_errors:
        for filename, result in results.items():
            for err in result.errors:
                logger.warning("spec_loader [%s] error: %s", filename, err)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _run_cli() -> None:
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Load SpecificationPoint seed data into the database."
    )
    parser.add_argument("--seed-dir", default="seed_data",
                        help="Directory containing specpoints_*.json files")
    parser.add_argument("--db-url", default=None,
                        help="SQLAlchemy DB URL (default: from app config)")

    args = parser.parse_args()

    if args.db_url:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        engine = create_engine(args.db_url)
        Session = sessionmaker(bind=engine)
        db = Session()
    else:
        from app.database import SessionLocal
        db = SessionLocal()

    try:
        seed_spec_points(db, args.seed_dir)
    finally:
        db.close()


if __name__ == "__main__":
    _run_cli()
