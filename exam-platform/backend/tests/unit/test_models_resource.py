"""
tests/unit/test_models_resource.py — TDD tests for Resource and ResourceGroup ORM models.

These tests are written BEFORE the model implementation (red phase).
Run: pytest tests/unit/test_models_resource.py
"""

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
    QualificationLevel,
    Region,
    Segment,
    Session,
    Tier,
)
from app.models.resource import Resource, ResourceGroup


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def in_memory_db():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = SessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(engine)


# ---------------------------------------------------------------------------
# Resource creation tests
# ---------------------------------------------------------------------------

class TestResourceCreation:
    def test_resource_minimal_creation(self, in_memory_db):
        """Resource can be created with only required fields."""
        resource = Resource(
            title="AQA Chemistry Paper 1 2023",
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://filestore.aqa.org.uk/resources/chemistry/AQA-74011-QP-JUN23.PDF",
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.id is not None
        assert resource.title == "AQA Chemistry Paper 1 2023"
        assert resource.exam_board == ExamBoard.AQA
        assert resource.document_type == DocumentType.PAST_PAPER

    def test_resource_full_creation(self, in_memory_db):
        """Resource can be created with all fields populated."""
        resource = Resource(
            title="AQA Chemistry Paper 1 Higher June 2023",
            original_filename="AQA-74011-QP-JUN23.PDF",
            exam_board=ExamBoard.AQA,
            subject="Chemistry",
            subject_code="7401/1",
            qualification_level=QualificationLevel.A_LEVEL,
            year=2023,
            session=Session.MAY_JUNE,
            tier=Tier.HIGHER,
            component="Paper 1",
            document_type=DocumentType.PAST_PAPER,
            source_url="https://filestore.aqa.org.uk/resources/chemistry/AQA-74011-QP-JUN23.PDF",
            local_path="/exam-platform-data/public/aqa/chemistry/2023/AQA-74011-QP-JUN23.pdf",
            segment=Segment.PUBLIC,
            file_hash="abc123def456",
            file_size_bytes=1_234_567,
            availability_status=AvailabilityStatus.AVAILABLE,
            metadata_confidence=0.95,
            extraction_status=ExtractionStatus.PENDING,
            region=Region.ENGLAND,
            is_pre_reform=False,
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.subject == "Chemistry"
        assert resource.subject_code == "7401/1"
        assert resource.qualification_level == QualificationLevel.A_LEVEL
        assert resource.year == 2023
        assert resource.session == Session.MAY_JUNE
        assert resource.tier == Tier.HIGHER
        assert resource.component == "Paper 1"
        assert resource.file_hash == "abc123def456"
        assert resource.file_size_bytes == 1_234_567
        assert resource.availability_status == AvailabilityStatus.AVAILABLE
        assert resource.metadata_confidence == pytest.approx(0.95)
        assert resource.extraction_status == ExtractionStatus.PENDING
        assert resource.region == Region.ENGLAND
        assert resource.is_pre_reform is False

    def test_resource_defaults(self, in_memory_db):
        """Resource has sensible defaults for optional fields."""
        resource = Resource(
            exam_board=ExamBoard.OCR,
            document_type=DocumentType.MARK_SCHEME,
            source_url="https://ocr.org.uk/mark-scheme.pdf",
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.availability_status == AvailabilityStatus.AVAILABLE
        assert resource.extraction_status == ExtractionStatus.PENDING
        assert resource.segment == Segment.PUBLIC
        assert resource.is_pre_reform is False
        assert resource.alternate_urls == []
        assert resource.file_hash_history == []

    def test_resource_timestamps_auto_set(self, in_memory_db):
        """first_discovered and last_verified are set automatically on creation."""
        resource = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://filestore.aqa.org.uk/test.pdf",
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.first_discovered is not None
        assert resource.last_verified is not None


# ---------------------------------------------------------------------------
# JSON field serialisation tests
# ---------------------------------------------------------------------------

class TestResourceJsonFields:
    def test_alternate_urls_json_serialisation(self, in_memory_db):
        """alternate_urls stores and retrieves a list of URLs."""
        urls = [
            "https://example.com/paper-v1.pdf",
            "https://example.com/paper-v2.pdf",
        ]
        resource = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://example.com/paper.pdf",
            alternate_urls=urls,
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.alternate_urls == urls
        assert len(resource.alternate_urls) == 2

    def test_file_hash_history_json_serialisation(self, in_memory_db):
        """file_hash_history stores a list of previous hash entries."""
        history = [
            {"hash": "oldhash123", "detected_at": "2023-01-01T00:00:00"},
            {"hash": "oldhash456", "detected_at": "2023-06-01T00:00:00"},
        ]
        resource = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://example.com/paper.pdf",
            file_hash_history=history,
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.file_hash_history == history
        assert resource.file_hash_history[0]["hash"] == "oldhash123"

    def test_empty_json_fields_default_to_empty_list(self, in_memory_db):
        """JSON fields default to empty list when not provided."""
        resource = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://example.com/paper.pdf",
        )
        in_memory_db.add(resource)
        in_memory_db.commit()
        in_memory_db.refresh(resource)

        assert resource.alternate_urls == []
        assert resource.file_hash_history == []


# ---------------------------------------------------------------------------
# Enum validation tests
# ---------------------------------------------------------------------------

class TestResourceEnumValidation:
    def test_all_exam_boards_accepted(self, in_memory_db):
        """All ExamBoard enum values are accepted by the model."""
        for board in ExamBoard:
            resource = Resource(
                exam_board=board,
                document_type=DocumentType.PAST_PAPER,
                source_url=f"https://example.com/{board.value}.pdf",
            )
            in_memory_db.add(resource)
        in_memory_db.commit()

    def test_all_document_types_accepted(self, in_memory_db):
        """All DocumentType enum values are accepted."""
        for doc_type in DocumentType:
            resource = Resource(
                exam_board=ExamBoard.AQA,
                document_type=doc_type,
                source_url=f"https://example.com/{doc_type.value}.pdf",
            )
            in_memory_db.add(resource)
        in_memory_db.commit()

    def test_all_availability_statuses_accepted(self, in_memory_db):
        """All AvailabilityStatus enum values are accepted."""
        for status in AvailabilityStatus:
            resource = Resource(
                exam_board=ExamBoard.AQA,
                document_type=DocumentType.PAST_PAPER,
                source_url=f"https://example.com/paper-{status.value}.pdf",
                availability_status=status,
            )
            in_memory_db.add(resource)
        in_memory_db.commit()

    def test_all_extraction_statuses_accepted(self, in_memory_db):
        """All ExtractionStatus enum values are accepted."""
        for status in ExtractionStatus:
            resource = Resource(
                exam_board=ExamBoard.AQA,
                document_type=DocumentType.PAST_PAPER,
                source_url=f"https://example.com/paper-{status.value}.pdf",
                extraction_status=status,
            )
            in_memory_db.add(resource)
        in_memory_db.commit()


# ---------------------------------------------------------------------------
# ResourceGroup tests
# ---------------------------------------------------------------------------

class TestResourceGroup:
    def test_resource_group_creation(self, in_memory_db):
        """ResourceGroup can be created with required fields."""
        group = ResourceGroup(
            board=ExamBoard.AQA,
            subject="Chemistry",
            year=2023,
            component="Paper 1",
        )
        in_memory_db.add(group)
        in_memory_db.commit()
        in_memory_db.refresh(group)

        assert group.id is not None
        assert group.board == ExamBoard.AQA
        assert group.subject == "Chemistry"
        assert group.year == 2023
        assert group.component == "Paper 1"

    def test_resource_group_relationship(self, in_memory_db):
        """Resources can be associated with a ResourceGroup."""
        group = ResourceGroup(
            board=ExamBoard.AQA,
            subject="Chemistry",
            year=2023,
            component="Paper 1",
        )
        in_memory_db.add(group)
        in_memory_db.flush()

        paper = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.PAST_PAPER,
            source_url="https://example.com/paper.pdf",
            resource_group_id=group.id,
        )
        mark_scheme = Resource(
            exam_board=ExamBoard.AQA,
            document_type=DocumentType.MARK_SCHEME,
            source_url="https://example.com/ms.pdf",
            resource_group_id=group.id,
        )
        in_memory_db.add_all([paper, mark_scheme])
        in_memory_db.commit()
        in_memory_db.refresh(group)

        assert len(group.resources) == 2
        doc_types = {r.document_type for r in group.resources}
        assert DocumentType.PAST_PAPER in doc_types
        assert DocumentType.MARK_SCHEME in doc_types

    def test_resource_group_optional_fields(self, in_memory_db):
        """ResourceGroup works without optional fields."""
        group = ResourceGroup(
            board=ExamBoard.OCR,
            subject="Biology",
            year=2022,
        )
        in_memory_db.add(group)
        in_memory_db.commit()
        in_memory_db.refresh(group)

        assert group.component is None
        assert group.resources == []
