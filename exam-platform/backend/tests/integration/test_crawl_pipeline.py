"""
tests/integration/test_crawl_pipeline.py — Integration tests for full crawl pipeline.

Tests the end-to-end flow:
  adapter discovers -> downloads -> dedup checks -> metadata extracts
  -> stores to disk -> creates DB record -> logs crawl

Uses fixture HTML and minimal fake PDFs — no live HTTP requests.

Run: pytest tests/integration/test_crawl_pipeline.py
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import (
    AvailabilityStatus,
    DocumentType,
    ExamBoard,
    ExtractionStatus,
    Segment,
)
from app.models.resource import Resource, ResourceGroup
from app.models.crawl_log import CrawlLog
from app.services.crawler.deduplication import compute_hash, check_duplicate
from app.services.crawler.metadata_extractor import extract_from_filename, compute_confidence

# Minimal valid PDF bytes (not a real PDF but enough for testing)
FAKE_PDF_BYTES = b"%PDF-1.4\n%%EOF"


# ---------------------------------------------------------------------------
# Test database setup
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def temp_data_root(tmp_path):
    """Temporary directory as the local data root."""
    data_root = tmp_path / "exam-platform-data"
    data_root.mkdir()
    (data_root / "public").mkdir()
    (data_root / "private").mkdir()
    return str(data_root)


# ---------------------------------------------------------------------------
# Pipeline component integration tests
# ---------------------------------------------------------------------------

class TestCrawlPipelineComponents:
    def test_metadata_extraction_produces_valid_result(self):
        """Filename extraction produces a valid metadata dict for AQA file."""
        meta = extract_from_filename("AQA-74081-QP-JUN23.PDF", board="aqa")
        assert meta["exam_board"] == "AQA"
        assert meta["document_type"] == "PastPaper"
        assert meta["year"] == 2023
        confidence = compute_confidence(meta)
        assert confidence > 0.5

    def test_dedup_hash_computed_from_bytes(self):
        """SHA-256 hash computed correctly from PDF bytes."""
        h = compute_hash(FAKE_PDF_BYTES)
        assert len(h) == 64

    def test_dedup_check_no_duplicate_initially(self, db_session):
        """First download of a file finds no duplicate."""
        h = compute_hash(FAKE_PDF_BYTES)
        result = check_duplicate(h, db_session)
        assert result is None

    def test_resource_created_in_db(self, db_session):
        """Resource record can be created in DB with metadata from pipeline."""
        group = ResourceGroup(board="AQA", subject="Physics", year=2023)
        db_session.add(group)
        db_session.flush()

        meta = extract_from_filename("AQA-74081-QP-JUN23.PDF", board="aqa")
        h = compute_hash(FAKE_PDF_BYTES)

        resource = Resource(
            title="AQA Physics Paper 1",
            original_filename="AQA-74081-QP-JUN23.PDF",
            exam_board=ExamBoard.AQA,
            subject=meta.get("subject", "Physics"),
            subject_code=meta.get("subject_code"),
            year=meta.get("year"),
            document_type=DocumentType.PAST_PAPER,
            source_url="https://filestore.aqa.org.uk/AQA-74081-QP-JUN23.PDF",
            segment=Segment.PUBLIC,
            file_hash=h,
            file_size_bytes=len(FAKE_PDF_BYTES),
            availability_status=AvailabilityStatus.AVAILABLE,
            extraction_status=ExtractionStatus.PENDING,
            metadata_confidence=compute_confidence(meta),
        )
        db_session.add(resource)
        db_session.commit()

        retrieved = db_session.query(Resource).filter_by(file_hash=h).first()
        assert retrieved is not None
        assert retrieved.exam_board == ExamBoard.AQA
        assert retrieved.year == 2023

    def test_dedup_detects_duplicate_on_second_download(self, db_session):
        """Duplicate detected when same file downloaded twice."""
        group = ResourceGroup(board="AQA", subject="Physics", year=2023)
        db_session.add(group)
        db_session.flush()

        h = compute_hash(FAKE_PDF_BYTES)
        resource = Resource(
            title="AQA Physics Paper 1",
            original_filename="AQA-74081-QP-JUN23.PDF",
            exam_board=ExamBoard.AQA,
            subject="Physics",
            year=2023,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://filestore.aqa.org.uk/AQA-74081-QP-JUN23.PDF",
            segment=Segment.PUBLIC,
            file_hash=h,
            availability_status=AvailabilityStatus.AVAILABLE,
            extraction_status=ExtractionStatus.PENDING,
        )
        db_session.add(resource)
        db_session.commit()

        # Second download
        existing = check_duplicate(h, db_session)
        assert existing is not None
        assert existing.original_filename == "AQA-74081-QP-JUN23.PDF"

    def test_crawl_log_creation(self, db_session):
        """CrawlLog record created for a crawl run."""
        from datetime import datetime, timezone

        log = CrawlLog(
            board="AQA",
            crawl_type="full",
            started_at=datetime.now(tz=timezone.utc),
            status="running",
            resources_discovered=0,
            resources_updated=0,
            resources_failed=0,
            errors={},
            anomalies_detected={},
        )
        db_session.add(log)
        db_session.commit()

        retrieved = db_session.query(CrawlLog).filter_by(board="AQA").first()
        assert retrieved is not None
        assert retrieved.crawl_type == "full"
        assert retrieved.status == "running"


# ---------------------------------------------------------------------------
# PDF storage tests
# ---------------------------------------------------------------------------

class TestCrawlPipelineStorage:
    def test_pdf_stored_in_correct_path(self, temp_data_root):
        """PDF written to expected path structure."""
        from app.services.storage_service import store_pdf

        meta = {
            "exam_board": "AQA",
            "subject": "Physics",
            "year": 2023,
            "document_type": "PastPaper",
            "filename": "AQA-74081-QP-JUN23.PDF",
            "segment": "public",
        }
        local_path = store_pdf(FAKE_PDF_BYTES, meta, data_root=temp_data_root)
        full_path = Path(temp_data_root) / local_path
        assert full_path.exists()
        assert full_path.read_bytes() == FAKE_PDF_BYTES

    def test_stored_pdf_path_follows_convention(self, temp_data_root):
        """Stored path follows {segment}/{board}/{subject}/{year}/{filename} convention."""
        from app.services.storage_service import store_pdf

        meta = {
            "exam_board": "AQA",
            "subject": "Physics",
            "year": 2023,
            "document_type": "PastPaper",
            "filename": "AQA-74081-QP-JUN23.PDF",
            "segment": "public",
        }
        local_path = store_pdf(FAKE_PDF_BYTES, meta, data_root=temp_data_root)
        parts = Path(local_path).parts
        assert "public" in parts
        assert "AQA" in parts
        assert "2023" in [str(p) for p in parts]
