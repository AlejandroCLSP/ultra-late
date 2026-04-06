"""
tests/unit/test_deduplication.py — TDD tests for SHA-256 deduplication service.

Tests cover:
  - Identical content yields same hash
  - Different content yields different hash
  - Duplicate detection merges alternate_urls
  - Renamed file detection (different filename, same hash)
  - Content change at same URL archives old hash in file_hash_history

Run: pytest tests/unit/test_deduplication.py
"""

from __future__ import annotations

import json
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
from app.services.crawler.deduplication import (
    compute_hash,
    check_duplicate,
    merge_duplicate,
    detect_content_change,
)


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
def sample_resource(db_session):
    """Create a minimal Resource in the test database."""
    group = ResourceGroup(board="AQA", subject="Physics", year=2023)
    db_session.add(group)
    db_session.flush()

    resource = Resource(
        title="AQA A-level Physics Paper 1",
        original_filename="AQA-7408-1-QP-JUN23.PDF",
        exam_board=ExamBoard.AQA,
        subject="Physics",
        year=2023,
        document_type=DocumentType.PAST_PAPER,
        source_url="https://filestore.aqa.org.uk/AQA-7408-1-QP-JUN23.PDF",
        segment=Segment.PUBLIC,
        file_hash="abc123deadbeef",
        alternate_urls=[],
        file_hash_history=[],
        availability_status=AvailabilityStatus.AVAILABLE,
        extraction_status=ExtractionStatus.PENDING,
    )
    db_session.add(resource)
    db_session.commit()
    return resource


# ---------------------------------------------------------------------------
# Hash computation tests
# ---------------------------------------------------------------------------

class TestComputeHash:
    def test_same_content_same_hash(self):
        """Identical byte sequences produce identical SHA-256 hashes."""
        content = b"This is a PDF content"
        h1 = compute_hash(content)
        h2 = compute_hash(content)
        assert h1 == h2

    def test_different_content_different_hash(self):
        """Different byte sequences produce different SHA-256 hashes."""
        h1 = compute_hash(b"content A")
        h2 = compute_hash(b"content B")
        assert h1 != h2

    def test_hash_is_sha256_hex(self):
        """Hash is a 64-character lowercase hex string (SHA-256)."""
        h = compute_hash(b"test data")
        assert len(h) == 64
        assert all(c in "0123456789abcdef" for c in h)

    def test_empty_bytes_has_known_sha256(self):
        """SHA-256 of empty bytes is deterministic."""
        h = compute_hash(b"")
        # Known SHA-256 of empty string
        assert h == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

    def test_large_content(self):
        """Hash computation works on large byte sequences."""
        content = b"x" * 10_000_000  # 10 MB
        h = compute_hash(content)
        assert len(h) == 64


# ---------------------------------------------------------------------------
# Duplicate detection tests
# ---------------------------------------------------------------------------

class TestCheckDuplicate:
    def test_no_duplicate_returns_none(self, db_session):
        """Returns None when no resource with that hash exists."""
        result = check_duplicate("nonexistent_hash_12345", db_session)
        assert result is None

    def test_existing_hash_returns_resource(self, db_session, sample_resource):
        """Returns the matching Resource when hash exists in DB."""
        result = check_duplicate("abc123deadbeef", db_session)
        assert result is not None
        assert result.id == sample_resource.id

    def test_different_hash_returns_none(self, db_session, sample_resource):
        """Returns None when queried hash differs from stored hash."""
        result = check_duplicate("differenthash000000", db_session)
        assert result is None


# ---------------------------------------------------------------------------
# Duplicate merge tests
# ---------------------------------------------------------------------------

class TestMergeDuplicate:
    def test_merge_adds_new_url_to_alternate_urls(self, db_session, sample_resource):
        """New URL is appended to alternate_urls list."""
        new_url = "https://filestore.aqa.org.uk/mirror/AQA-7408-1-QP-JUN23.PDF"
        merge_duplicate(sample_resource, new_url, db_session)
        db_session.refresh(sample_resource)
        assert new_url in sample_resource.alternate_urls

    def test_merge_does_not_duplicate_existing_url(self, db_session, sample_resource):
        """Merging the same URL twice does not add it twice."""
        new_url = "https://filestore.aqa.org.uk/mirror/AQA-7408-1-QP-JUN23.PDF"
        merge_duplicate(sample_resource, new_url, db_session)
        merge_duplicate(sample_resource, new_url, db_session)
        db_session.refresh(sample_resource)
        assert sample_resource.alternate_urls.count(new_url) == 1

    def test_merge_does_not_change_primary_source_url(self, db_session, sample_resource):
        """Merging preserves the original source_url."""
        original_url = sample_resource.source_url
        merge_duplicate(sample_resource, "https://new.url/file.pdf", db_session)
        db_session.refresh(sample_resource)
        assert sample_resource.source_url == original_url

    def test_merge_renamed_file_different_filename(self, db_session, sample_resource):
        """Merge works when the new URL has a different filename (renamed file)."""
        renamed_url = "https://filestore.aqa.org.uk/AQA-7408-1-QP-JUNE-2023.PDF"
        merge_duplicate(sample_resource, renamed_url, db_session)
        db_session.refresh(sample_resource)
        assert renamed_url in sample_resource.alternate_urls


# ---------------------------------------------------------------------------
# Content change detection tests
# ---------------------------------------------------------------------------

class TestDetectContentChange:
    def test_same_hash_no_change_detected(self, db_session, sample_resource):
        """No change reported when new hash matches stored hash."""
        changed = detect_content_change(sample_resource, "abc123deadbeef", db_session)
        assert changed is False

    def test_different_hash_change_detected(self, db_session, sample_resource):
        """Content change detected when new hash differs."""
        changed = detect_content_change(sample_resource, "newhash_ffffff", db_session)
        assert changed is True

    def test_content_change_archives_old_hash(self, db_session, sample_resource):
        """Old hash is moved to file_hash_history when content changes."""
        old_hash = sample_resource.file_hash
        detect_content_change(sample_resource, "newhash_ffffff", db_session)
        db_session.refresh(sample_resource)
        assert old_hash in sample_resource.file_hash_history

    def test_content_change_updates_current_hash(self, db_session, sample_resource):
        """file_hash is updated to the new hash after content change."""
        new_hash = "newhash_ffffff_updated"
        detect_content_change(sample_resource, new_hash, db_session)
        db_session.refresh(sample_resource)
        assert sample_resource.file_hash == new_hash

    def test_multiple_content_changes_accumulate_history(self, db_session, sample_resource):
        """Each content change appends the old hash to history."""
        first_hash = sample_resource.file_hash
        detect_content_change(sample_resource, "hash_v2", db_session)
        db_session.refresh(sample_resource)
        detect_content_change(sample_resource, "hash_v3", db_session)
        db_session.refresh(sample_resource)
        assert first_hash in sample_resource.file_hash_history
        assert "hash_v2" in sample_resource.file_hash_history
        assert sample_resource.file_hash == "hash_v3"
