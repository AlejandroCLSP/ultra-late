"""
tests/unit/test_paper_build_models.py — Unit tests for PaperBuild, PaperSection,
PaperQuestion, PaperVersion, and Collection ORM models.

Tests:
- PaperBuild creation with required fields
- PaperSection creation and paper relationship
- PaperQuestion creation with overrides
- PaperVersion snapshot storage
- Collection creation and question_id list
- Collection deferred sharing fields
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import PaperStatus


@pytest.fixture
def db_session():
    """In-memory SQLite session for model tests."""
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    # Import all models so Base registers their tables
    import app.models.paper_build  # noqa: F401
    import app.models.collection  # noqa: F401
    import app.models.user  # noqa: F401
    import app.models.question  # noqa: F401
    import app.models.resource  # noqa: F401
    import app.models.specification  # noqa: F401
    import app.models.reference_document  # noqa: F401
    import app.models.question_group  # noqa: F401
    import app.models.examiner_insight  # noqa: F401
    import app.models.crawl_log  # noqa: F401
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


# ---------------------------------------------------------------------------
# PaperBuild Tests
# ---------------------------------------------------------------------------

class TestPaperBuildModel:
    def test_paper_build_creation_minimal(self, db_session):
        """PaperBuild can be created with just a title."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="AQA Maths Mock Paper 1")
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.id is not None
        assert paper.title == "AQA Maths Mock Paper 1"

    def test_paper_build_default_status_is_draft(self, db_session):
        """PaperBuild status defaults to Draft."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="Test Paper")
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.status == PaperStatus.DRAFT.value

    def test_paper_build_default_marks_zero(self, db_session):
        """PaperBuild total_marks defaults to 0."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="Empty Paper")
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.total_marks == 0

    def test_paper_build_tiered_mode_default_false(self, db_session):
        """PaperBuild tiered_mode defaults to False."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="Non-Tiered Paper")
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.tiered_mode is False

    def test_paper_build_full_fields(self, db_session):
        """PaperBuild can store all optional metadata fields."""
        from app.models.paper_build import PaperBuild
        cover_cfg = {"school_name": "Oakwood Academy", "logo_url": None}
        paper = PaperBuild(
            title="OCR A-Level Biology Paper 1",
            subject="Biology",
            board_attribution="OCR",
            qualification_level="A_LEVEL",
            tier="Higher",
            tiered_mode=False,
            date="2026-06-12",
            duration_minutes=90,
            instructions="Answer ALL questions.",
            total_marks=80,
            status=PaperStatus.DRAFT.value,
            watermark_text="PRACTICE ONLY",
            cover_page_config=cover_cfg,
        )
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.subject == "Biology"
        assert paper.board_attribution == "OCR"
        assert paper.duration_minutes == 90
        assert paper.watermark_text == "PRACTICE ONLY"
        assert paper.cover_page_config["school_name"] == "Oakwood Academy"

    def test_paper_build_timestamps_auto_set(self, db_session):
        """PaperBuild created_at and updated_at are set on creation."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="Timestamp Test")
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.created_at is not None
        assert paper.updated_at is not None

    def test_paper_build_status_final(self, db_session):
        """PaperBuild status can be set to Final."""
        from app.models.paper_build import PaperBuild
        paper = PaperBuild(title="Finalised Paper", status=PaperStatus.FINAL.value)
        db_session.add(paper)
        db_session.commit()
        db_session.refresh(paper)
        assert paper.status == PaperStatus.FINAL.value

    def test_paper_build_sections_relationship(self, db_session):
        """PaperBuild has a sections relationship."""
        from app.models.paper_build import PaperBuild, PaperSection
        paper = PaperBuild(title="Sectioned Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(
            paper_build_id=paper.id,
            title="Section A",
            order_index=0,
        )
        db_session.add(section)
        db_session.commit()
        db_session.refresh(paper)
        assert len(paper.sections) == 1
        assert paper.sections[0].title == "Section A"


# ---------------------------------------------------------------------------
# PaperSection Tests
# ---------------------------------------------------------------------------

class TestPaperSectionModel:
    def test_section_creation(self, db_session):
        """PaperSection can be created and linked to a paper."""
        from app.models.paper_build import PaperBuild, PaperSection
        paper = PaperBuild(title="Section Test Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(
            paper_build_id=paper.id,
            title="Section B",
            order_index=1,
        )
        db_session.add(section)
        db_session.commit()
        db_session.refresh(section)
        assert section.id is not None
        assert section.title == "Section B"
        assert section.order_index == 1

    def test_section_default_marks_zero(self, db_session):
        """PaperSection marks defaults to 0."""
        from app.models.paper_build import PaperBuild, PaperSection
        paper = PaperBuild(title="Marks Test Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        db_session.refresh(section)
        assert section.marks == 0

    def test_section_optional_instructions(self, db_session):
        """PaperSection instructions and descriptor are optional."""
        from app.models.paper_build import PaperBuild, PaperSection
        paper = PaperBuild(title="Instruction Test Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(
            paper_build_id=paper.id,
            title="Section A",
            instructions="Answer ALL questions in this section.",
            question_type_descriptor="All questions are structured.",
        )
        db_session.add(section)
        db_session.commit()
        db_session.refresh(section)
        assert "Answer ALL" in section.instructions
        assert "structured" in section.question_type_descriptor

    def test_section_cascade_delete(self, db_session):
        """Deleting a PaperBuild cascades to its sections."""
        from app.models.paper_build import PaperBuild, PaperSection
        paper = PaperBuild(title="Cascade Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        section_id = section.id
        db_session.delete(paper)
        db_session.commit()
        from sqlalchemy import select
        result = db_session.execute(
            select(PaperSection).where(PaperSection.id == section_id)
        ).scalar_one_or_none()
        assert result is None


# ---------------------------------------------------------------------------
# PaperQuestion Tests
# ---------------------------------------------------------------------------

class TestPaperQuestionModel:
    def _make_resource(self, db_session) -> int:
        """Create a minimal Resource record and return its ID."""
        from app.models.resource import Resource
        from app.models import (
            ExamBoard, QualificationLevel, DocumentType,
            AvailabilityStatus, ExtractionStatus, Region, Segment, Tier
        )
        r = Resource(
            title="AQA Maths 2023",
            exam_board=ExamBoard.AQA.value,
            document_type=DocumentType.PAST_PAPER.value,
            availability_status=AvailabilityStatus.AVAILABLE.value,
            extraction_status=ExtractionStatus.COMPLETED.value,
            segment=Segment.PUBLIC.value,
            source_url="https://example.com/paper.pdf",
        )
        db_session.add(r)
        db_session.commit()
        return r.id

    def _make_question(self, db_session) -> int:
        """Create a minimal Question record and return its ID."""
        from app.models.question import Question
        from app.models import QuestionType, MarkSchemeStatus, ExtractionStatus, ReviewStatus
        resource_id = self._make_resource(db_session)
        q = Question(
            source_resource_id=resource_id,
            question_number="1",
            question_stem="What is 2+2?",
            question_type=QuestionType.STRUCTURED.value,
            marks=2,
            extraction_confidence=0.95,
            extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        db_session.add(q)
        db_session.commit()
        return q.id

    def test_paper_question_creation(self, db_session):
        """PaperQuestion can be created with a section and question FK."""
        from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
        paper = PaperBuild(title="PQ Test Paper")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        question_id = self._make_question(db_session)
        pq = PaperQuestion(
            paper_section_id=section.id,
            question_id=question_id,
            order_index=0,
        )
        db_session.add(pq)
        db_session.commit()
        db_session.refresh(pq)
        assert pq.id is not None
        assert pq.question_id == question_id

    def test_paper_question_answer_space_override(self, db_session):
        """PaperQuestion answer_space_override stores JSON dict."""
        from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
        paper = PaperBuild(title="Override Test")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        question_id = self._make_question(db_session)
        override = {"type": "ruled_lines", "lines": 12}
        pq = PaperQuestion(
            paper_section_id=section.id,
            question_id=question_id,
            order_index=0,
            answer_space_override=override,
        )
        db_session.add(pq)
        db_session.commit()
        db_session.refresh(pq)
        assert pq.answer_space_override["lines"] == 12

    def test_paper_question_tier_assignment(self, db_session):
        """PaperQuestion tier_assignment can be Foundation/Higher/Shared."""
        from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
        paper = PaperBuild(title="Tiered Test", tiered_mode=True)
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        question_id = self._make_question(db_session)
        pq = PaperQuestion(
            paper_section_id=section.id,
            question_id=question_id,
            order_index=0,
            tier_assignment="Foundation",
        )
        db_session.add(pq)
        db_session.commit()
        db_session.refresh(pq)
        assert pq.tier_assignment == "Foundation"

    def test_paper_question_custom_marks(self, db_session):
        """PaperQuestion custom_marks overrides the question's default marks."""
        from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
        paper = PaperBuild(title="Custom Marks Test")
        db_session.add(paper)
        db_session.commit()
        section = PaperSection(paper_build_id=paper.id, title="Section A")
        db_session.add(section)
        db_session.commit()
        question_id = self._make_question(db_session)
        pq = PaperQuestion(
            paper_section_id=section.id,
            question_id=question_id,
            order_index=0,
            custom_marks=5,
        )
        db_session.add(pq)
        db_session.commit()
        db_session.refresh(pq)
        assert pq.custom_marks == 5


# ---------------------------------------------------------------------------
# PaperVersion Tests
# ---------------------------------------------------------------------------

class TestPaperVersionModel:
    def test_version_creation(self, db_session):
        """PaperVersion can be created with a snapshot."""
        from app.models.paper_build import PaperBuild, PaperVersion
        paper = PaperBuild(title="Version Test Paper")
        db_session.add(paper)
        db_session.commit()
        snapshot_data = {
            "title": "Version Test Paper",
            "sections": [],
            "total_marks": 0,
        }
        version = PaperVersion(
            paper_build_id=paper.id,
            version_number=1,
            version_label="Initial draft",
            snapshot=snapshot_data,
        )
        db_session.add(version)
        db_session.commit()
        db_session.refresh(version)
        assert version.id is not None
        assert version.version_number == 1
        assert version.snapshot["title"] == "Version Test Paper"

    def test_version_label_optional(self, db_session):
        """PaperVersion version_label is optional."""
        from app.models.paper_build import PaperBuild, PaperVersion
        paper = PaperBuild(title="Label Test")
        db_session.add(paper)
        db_session.commit()
        version = PaperVersion(
            paper_build_id=paper.id,
            version_number=1,
        )
        db_session.add(version)
        db_session.commit()
        db_session.refresh(version)
        assert version.version_label is None

    def test_version_timestamp_auto_set(self, db_session):
        """PaperVersion created_at is set on creation."""
        from app.models.paper_build import PaperBuild, PaperVersion
        paper = PaperBuild(title="TS Version Test")
        db_session.add(paper)
        db_session.commit()
        version = PaperVersion(paper_build_id=paper.id, version_number=1)
        db_session.add(version)
        db_session.commit()
        db_session.refresh(version)
        assert version.created_at is not None

    def test_paper_versions_relationship(self, db_session):
        """PaperBuild has a versions relationship."""
        from app.models.paper_build import PaperBuild, PaperVersion
        paper = PaperBuild(title="Multi-Version Paper")
        db_session.add(paper)
        db_session.commit()
        for i in range(1, 4):
            v = PaperVersion(
                paper_build_id=paper.id,
                version_number=i,
                version_label=f"Version {i}",
            )
            db_session.add(v)
        db_session.commit()
        db_session.refresh(paper)
        assert len(paper.versions) == 3


# ---------------------------------------------------------------------------
# Collection Tests
# ---------------------------------------------------------------------------

class TestCollectionModel:
    def test_collection_creation(self, db_session):
        """Collection can be created with a name."""
        from app.models.collection import Collection
        col = Collection(name="Algebra Questions")
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert col.id is not None
        assert col.name == "Algebra Questions"

    def test_collection_default_question_ids_empty(self, db_session):
        """Collection question_ids defaults to empty list."""
        from app.models.collection import Collection
        col = Collection(name="Empty Collection")
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert col.question_ids == []

    def test_collection_stores_question_ids(self, db_session):
        """Collection question_ids stores a list of ints."""
        from app.models.collection import Collection
        col = Collection(name="My Algebra Set", question_ids=[1, 5, 9, 14])
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert col.question_ids == [1, 5, 9, 14]

    def test_collection_deferred_sharing_defaults(self, db_session):
        """Collection is_shared defaults to False (sharing is deferred)."""
        from app.models.collection import Collection
        col = Collection(name="Private Collection")
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert col.is_shared is False
        assert col.shared_with == []

    def test_collection_description_optional(self, db_session):
        """Collection description is optional."""
        from app.models.collection import Collection
        col = Collection(
            name="Calculus Revision",
            description="All differentiation and integration questions",
        )
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert "differentiation" in col.description

    def test_collection_timestamps_auto_set(self, db_session):
        """Collection created_at and updated_at are auto-set."""
        from app.models.collection import Collection
        col = Collection(name="Timestamp Collection")
        db_session.add(col)
        db_session.commit()
        db_session.refresh(col)
        assert col.created_at is not None
        assert col.updated_at is not None
