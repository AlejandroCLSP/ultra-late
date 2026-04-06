"""
tests/unit/test_duplicate_detector.py — Unit tests for duplicate/similar detection.

Tests:
- Detects exact duplicate (same question_id already on paper)
- Detects similar questions (same source resource, adjacent year)
- Returns is_duplicate=False when no duplicate exists
- Provides similarity score and message
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base


@pytest.fixture
def db_session():
    """In-memory SQLite session."""
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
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


def _make_resource(db, url="https://example.com/paper.pdf"):
    from app.models.resource import Resource
    from app.models import ExamBoard, DocumentType, AvailabilityStatus, ExtractionStatus, Segment
    r = Resource(
        title="AQA Maths 2023",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url=url,
    )
    db.add(r)
    db.commit()
    return r.id


def _make_question(db, resource_id, stem, number="1", marks=3, year=2023):
    from app.models.question import Question
    from app.models import QuestionType, MarkSchemeStatus, ReviewStatus, ExamBoard, QualificationLevel
    q = Question(
        source_resource_id=resource_id,
        question_number=number,
        question_stem=stem,
        question_type=QuestionType.STRUCTURED.value,
        marks=marks,
        year=year,
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
    )
    db.add(q)
    db.commit()
    return q.id


def _make_paper_section(db):
    from app.models.paper_build import PaperBuild, PaperSection
    from app.models import PaperStatus
    paper = PaperBuild(title="Duplicate Test Paper", status=PaperStatus.DRAFT.value)
    db.add(paper)
    db.commit()
    section = PaperSection(paper_build_id=paper.id, title="Section A")
    db.add(section)
    db.commit()
    return paper.id, section.id


class TestDuplicateDetector:
    def test_no_duplicate_returns_false(self, db_session):
        """check_duplicate returns is_duplicate=False when no duplicate exists."""
        from app.services.paper_builder.duplicate_detector import check_duplicate
        paper_id, section_id = _make_paper_section(db_session)
        resource_id = _make_resource(db_session)
        q_id = _make_question(db_session, resource_id, "Calculate the area of a circle.")

        result = check_duplicate(db_session, paper_id, q_id)
        assert result.is_duplicate is False
        assert result.similarity_score == 0.0

    def test_exact_duplicate_detected(self, db_session):
        """check_duplicate returns is_duplicate=True when same question already on paper."""
        from app.services.paper_builder.builder_service import add_question
        from app.services.paper_builder.duplicate_detector import check_duplicate

        paper_id, section_id = _make_paper_section(db_session)
        resource_id = _make_resource(db_session)
        q_id = _make_question(db_session, resource_id, "What is Newton's first law?")
        add_question(db_session, paper_id, section_id, q_id)

        result = check_duplicate(db_session, paper_id, q_id)
        assert result.is_duplicate is True
        assert result.duplicate_type == "exact"
        assert result.similarity_score == 1.0

    def test_similar_question_detected(self, db_session):
        """check_duplicate detects similar questions from the same source resource."""
        from app.services.paper_builder.builder_service import add_question
        from app.services.paper_builder.duplicate_detector import check_duplicate

        paper_id, section_id = _make_paper_section(db_session)
        resource_id = _make_resource(db_session)
        # Two questions from the same resource with near-identical stems
        stem = "Calculate the velocity of an object given distance 10m and time 5s."
        q1_id = _make_question(db_session, resource_id, stem, number="1", year=2022)
        q2_id = _make_question(db_session, resource_id, stem, number="1", year=2023)

        add_question(db_session, paper_id, section_id, q1_id)

        result = check_duplicate(db_session, paper_id, q2_id)
        # Should detect similarity (same source, near-identical stem)
        assert result.is_duplicate is True or result.similarity_score > 0.5

    def test_duplicate_warning_has_message(self, db_session):
        """DuplicateWarning message is non-empty for both duplicate and non-duplicate cases."""
        from app.services.paper_builder.duplicate_detector import check_duplicate
        paper_id, section_id = _make_paper_section(db_session)
        resource_id = _make_resource(db_session)
        q_id = _make_question(db_session, resource_id, "A unique question stem text.")

        result = check_duplicate(db_session, paper_id, q_id)
        assert isinstance(result.message, str)
        assert len(result.message) > 0

    def test_duplicate_warning_has_existing_question_id(self, db_session):
        """DuplicateWarning includes existing_question_id for exact duplicate."""
        from app.services.paper_builder.builder_service import add_question
        from app.services.paper_builder.duplicate_detector import check_duplicate

        paper_id, section_id = _make_paper_section(db_session)
        resource_id = _make_resource(db_session)
        q_id = _make_question(db_session, resource_id, "What is photosynthesis?")
        add_question(db_session, paper_id, section_id, q_id)

        result = check_duplicate(db_session, paper_id, q_id)
        assert result.existing_question_id == q_id
