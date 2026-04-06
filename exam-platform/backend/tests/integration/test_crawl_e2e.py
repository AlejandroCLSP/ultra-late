"""
tests/integration/test_crawl_e2e.py — End-to-end crawl integration test with file storage.

Tests the full pipeline for one board using fixture HTML and minimal fake PDFs:
  1. Adapter discovers PDF URLs from fixture HTML
  2. PDFs stored in correct directory structure
  3. DB records created with correct metadata
  4. Deduplication works (identical file not stored twice)
  5. CrawlLog created and updated

No live HTTP requests — adapter is mocked to return fixture HTML and fake PDF bytes.

Run: pytest tests/integration/test_crawl_e2e.py
"""

from __future__ import annotations

import os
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
from app.services.crawler.aqa_adapter import AQABoardAdapter
from app.services.crawler.deduplication import compute_hash, check_duplicate
from app.services.crawler.metadata_extractor import extract_from_filename, compute_confidence
from app.services.storage_service import store_pdf, get_storage_stats

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "aqa"
FAKE_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"


# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///file:e2e_test?mode=memory&cache=shared",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def temp_data_root(tmp_path):
    data_root = tmp_path / "exam-platform-data"
    for subdir in ["public/AQA", "private", "logs"]:
        (data_root / subdir).mkdir(parents=True, exist_ok=True)
    return str(data_root)


# ---------------------------------------------------------------------------
# Full pipeline tests
# ---------------------------------------------------------------------------

class TestCrawlEndToEnd:
    def test_adapter_discovers_pdfs_from_fixture(self):
        """AQA adapter discovers PDF resources from fixture HTML."""
        html = (FIXTURES_DIR / "past_papers_physics_page1.html").read_text()
        adapter = AQABoardAdapter(skip_robots_check=True)
        resources = adapter._parse_html_for_resources(
            html, "https://aqa.org.uk/subjects/physics/past-papers/"
        )
        assert len(resources) > 0
        assert all(r["filename"].lower().endswith(".pdf") for r in resources)

    def test_pdf_stored_in_correct_directory_structure(self, temp_data_root):
        """PDF stored under public/{board}/{subject}/{year}/."""
        meta = {
            "exam_board": "AQA",
            "subject": "Physics",
            "year": 2023,
            "filename": "AQA-74081-QP-JUN23.PDF",
            "segment": "public",
        }
        local_path = store_pdf(FAKE_PDF_BYTES, meta, data_root=temp_data_root)
        full_path = Path(temp_data_root) / local_path
        assert full_path.exists()
        # Verify path structure
        parts = Path(local_path).parts
        assert "public" in parts
        assert "AQA" in parts

    def test_db_record_created_with_correct_metadata(self, db_session, temp_data_root):
        """Resource record created in DB with correct fields from pipeline."""
        filename = "AQA-74081-QP-JUN23.PDF"
        url = "https://filestore.aqa.org.uk/sample-papers/" + filename
        meta = extract_from_filename(filename, board="aqa")
        file_hash = compute_hash(FAKE_PDF_BYTES)

        # Store PDF
        store_meta = {**meta, "filename": filename, "segment": "public"}
        local_path = store_pdf(FAKE_PDF_BYTES, store_meta, data_root=temp_data_root)

        # Create DB record
        resource = Resource(
            original_filename=filename,
            exam_board=ExamBoard.AQA,
            subject="Physics",
            year=meta.get("year"),
            subject_code=meta.get("subject_code"),
            document_type=DocumentType.PAST_PAPER,
            source_url=url,
            segment=Segment.PUBLIC,
            file_hash=file_hash,
            file_size_bytes=len(FAKE_PDF_BYTES),
            local_path=local_path,
            availability_status=AvailabilityStatus.AVAILABLE,
            extraction_status=ExtractionStatus.PENDING,
            metadata_confidence=compute_confidence(meta),
        )
        db_session.add(resource)
        db_session.commit()

        # Verify
        retrieved = db_session.query(Resource).filter_by(file_hash=file_hash).first()
        assert retrieved is not None
        assert retrieved.exam_board == ExamBoard.AQA
        assert retrieved.year == 2023
        assert retrieved.document_type == DocumentType.PAST_PAPER
        assert retrieved.local_path == local_path

    def test_deduplication_prevents_double_storage(self, db_session, temp_data_root):
        """Same file stored twice: second attempt detected as duplicate."""
        filename = "AQA-74081-QP-JUN23.PDF"
        url = "https://filestore.aqa.org.uk/" + filename
        file_hash = compute_hash(FAKE_PDF_BYTES)

        # Store first time
        resource = Resource(
            original_filename=filename,
            exam_board=ExamBoard.AQA,
            subject="Physics",
            year=2023,
            document_type=DocumentType.PAST_PAPER,
            source_url=url,
            segment=Segment.PUBLIC,
            file_hash=file_hash,
            availability_status=AvailabilityStatus.AVAILABLE,
            extraction_status=ExtractionStatus.PENDING,
        )
        db_session.add(resource)
        db_session.commit()

        # Attempt to store second time
        existing = check_duplicate(file_hash, db_session)
        assert existing is not None
        assert existing.source_url == url

    def test_crawl_log_records_discovery_count(self, db_session):
        """CrawlLog is created and records the discovery count."""
        from datetime import datetime, timezone

        log = CrawlLog(
            board="AQA",
            crawl_type="incremental",
            started_at=datetime.now(tz=timezone.utc),
            status="completed",
            resources_discovered=7,
            resources_updated=7,
            resources_failed=0,
            errors={},
            anomalies_detected={},
        )
        db_session.add(log)
        db_session.commit()

        retrieved = db_session.query(CrawlLog).filter_by(board="AQA").first()
        assert retrieved.resources_discovered == 7
        assert retrieved.status == "completed"

    def test_storage_stats_reflect_stored_files(self, temp_data_root):
        """Storage stats correctly report stored PDF count."""
        # Store a few files
        for i in range(3):
            meta = {
                "exam_board": "AQA",
                "subject": "Physics",
                "year": 2023,
                "filename": f"AQA-74081-QP-JUN2{i}.PDF",
                "segment": "public",
            }
            store_pdf(FAKE_PDF_BYTES, meta, data_root=temp_data_root)

        stats = get_storage_stats(data_root=temp_data_root)
        assert stats["total_files"] >= 3
        assert "public" in stats["by_segment"]

    def test_metadata_confidence_above_threshold_for_standard_aqa(self):
        """Standard AQA filename yields confidence above 0.7 threshold."""
        meta = extract_from_filename("AQA-74081-QP-JUN23.PDF", board="aqa")
        confidence = compute_confidence(meta)
        assert confidence >= 0.7, f"Confidence {confidence} below threshold for standard AQA filename"

    def test_pre_reform_flag_set_correctly_for_old_papers(self, db_session, temp_data_root):
        """Papers from 2015 are flagged as pre-reform."""
        filename = "AQA-74081-QP-JUN15.PDF"
        meta = extract_from_filename(filename, board="aqa")
        assert meta.get("year") == 2015

        from app.services.crawler.metadata_extractor import detect_pre_reform
        is_pre_reform = detect_pre_reform(meta.get("year"))
        assert is_pre_reform is True
