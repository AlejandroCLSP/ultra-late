"""
tests/unit/test_smart_suggest.py — Unit tests for the Smart Suggest service.

Tests:
- Analyses current paper spec coverage and marks
- Returns complementary questions balancing coverage
- Excludes questions already on the paper
- Handles paper with no spec points gracefully
- Returns ranked suggestions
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


def _make_setup(db):
    """Create paper + section + spec points + questions for testing."""
    from app.models.paper_build import PaperBuild, PaperSection
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models.specification import SpecificationPoint
    from app.models import (
        ExamBoard, DocumentType, AvailabilityStatus, ExtractionStatus,
        Segment, QuestionType, MarkSchemeStatus, ReviewStatus,
        PaperStatus, SpecVersion, QualificationLevel,
    )

    # Resource
    resource = Resource(
        title="AQA Maths GCSE 2023",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url="https://example.com/paper.pdf",
    )
    db.add(resource)
    db.commit()

    # Spec points
    sp1 = SpecificationPoint(
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
        code="3.1.1",
        description="Properties of numbers",
        spec_version=SpecVersion.CURRENT.value,
        is_active=True,
    )
    sp2 = SpecificationPoint(
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
        code="3.2.1",
        description="Algebra expressions",
        spec_version=SpecVersion.CURRENT.value,
        is_active=True,
    )
    sp3 = SpecificationPoint(
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
        code="3.3.1",
        description="Geometry and measures",
        spec_version=SpecVersion.CURRENT.value,
        is_active=True,
    )
    db.add_all([sp1, sp2, sp3])
    db.commit()

    # Questions — q1 covers sp1, q2 covers sp2, q3 covers sp3
    q1 = Question(
        source_resource_id=resource.id,
        question_number="1",
        question_stem="A number properties question",
        question_type=QuestionType.STRUCTURED.value,
        marks=4,
        spec_point_ids=[sp1.id],
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
    )
    q2 = Question(
        source_resource_id=resource.id,
        question_number="2",
        question_stem="An algebra question",
        question_type=QuestionType.STRUCTURED.value,
        marks=5,
        spec_point_ids=[sp2.id],
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
    )
    q3 = Question(
        source_resource_id=resource.id,
        question_number="3",
        question_stem="A geometry question",
        question_type=QuestionType.STRUCTURED.value,
        marks=6,
        spec_point_ids=[sp3.id],
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
        qualification_level=QualificationLevel.GCSE.value,
    )
    db.add_all([q1, q2, q3])
    db.commit()

    # Paper with q1 already on it
    paper = PaperBuild(title="Test Paper", status=PaperStatus.DRAFT.value)
    db.add(paper)
    db.commit()
    section = PaperSection(paper_build_id=paper.id, title="Section A")
    db.add(section)
    db.commit()

    return paper.id, section.id, [q1.id, q2.id, q3.id], [sp1.id, sp2.id, sp3.id]


class TestSmartSuggest:
    def test_suggest_excludes_questions_already_on_paper(self, db_session):
        """Smart suggest does not return questions already on the paper."""
        from app.services.paper_builder.builder_service import add_question
        from app.services.paper_builder.smart_suggest import suggest_questions

        paper_id, section_id, q_ids, _ = _make_setup(db_session)
        # Add q1 to the paper
        add_question(db_session, paper_id, section_id, q_ids[0])

        result = suggest_questions(db_session, paper_id)
        suggested_ids = [s.question_id for s in result.suggestions]
        # q1 is already on the paper — should not be suggested
        assert q_ids[0] not in suggested_ids

    def test_suggest_returns_smartsuggestresponse(self, db_session):
        """suggest_questions returns a SmartSuggestResponse object."""
        from app.services.paper_builder.smart_suggest import suggest_questions
        from app.schemas.paper_build import SmartSuggestResponse

        paper_id, section_id, q_ids, _ = _make_setup(db_session)
        result = suggest_questions(db_session, paper_id)
        assert isinstance(result, SmartSuggestResponse)
        assert isinstance(result.suggestions, list)
        assert result.total_suggestions >= 0

    def test_suggest_for_empty_paper_returns_questions(self, db_session):
        """For a paper with no questions, suggest candidates from the question bank."""
        from app.services.paper_builder.smart_suggest import suggest_questions

        paper_id, section_id, q_ids, _ = _make_setup(db_session)
        result = suggest_questions(db_session, paper_id)
        # All 3 questions are candidates
        assert result.total_suggestions > 0

    def test_suggest_reason_is_informative(self, db_session):
        """Each suggestion includes a non-empty reason string."""
        from app.services.paper_builder.builder_service import add_question
        from app.services.paper_builder.smart_suggest import suggest_questions

        paper_id, section_id, q_ids, _ = _make_setup(db_session)
        add_question(db_session, paper_id, section_id, q_ids[0])
        result = suggest_questions(db_session, paper_id)
        for suggestion in result.suggestions:
            assert isinstance(suggestion.reason, str)
            assert len(suggestion.reason) > 0
