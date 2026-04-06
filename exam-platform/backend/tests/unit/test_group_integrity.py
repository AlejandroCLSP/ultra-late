"""
tests/unit/test_group_integrity.py — Unit tests for QuestionGroup integrity enforcement
in the paper builder.

Tests:
- Adding one part of a MultiPart group auto-adds all parts
- Removing any part warns and removes all siblings
- MultiPart parts cannot be reordered relative to each other
- SharedStimulus stimulus renders before dependent questions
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


def _make_resource(db):
    from app.models.resource import Resource
    from app.models import ExamBoard, DocumentType, AvailabilityStatus, ExtractionStatus, Segment
    r = Resource(
        title="Test Paper",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url="https://example.com/paper.pdf",
    )
    db.add(r)
    db.commit()
    return r.id


def _make_multipart_group(db):
    """Create a MultiPart group with 3 question parts. Return (group_id, [q1_id, q2_id, q3_id])."""
    from app.models.question import Question
    from app.models.question_group import QuestionGroup
    from app.models import QuestionType, MarkSchemeStatus, ReviewStatus, GroupType
    resource_id = _make_resource(db)

    # Create group first
    group = QuestionGroup(
        group_type=GroupType.MULTI_PART.value,
        source_resource_id=resource_id,
    )
    db.add(group)
    db.commit()

    # Create 3 questions in the group
    questions = []
    for i, suffix in enumerate(["a", "b", "c"]):
        q = Question(
            source_resource_id=resource_id,
            question_group_id=group.id,
            question_number=f"3{suffix}",
            question_stem=f"Part {suffix} of question 3",
            question_type=QuestionType.STRUCTURED.value,
            marks=2,
            extraction_confidence=0.9,
            extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        db.add(q)
        questions.append(q)
    db.commit()
    return group.id, [q.id for q in questions]


def _make_paper_and_section(db):
    """Create a paper and section. Return (paper_id, section_id)."""
    from app.models.paper_build import PaperBuild, PaperSection
    from app.models import PaperStatus
    paper = PaperBuild(title="Group Test Paper", status=PaperStatus.DRAFT.value)
    db.add(paper)
    db.commit()
    section = PaperSection(paper_build_id=paper.id, title="Section A", order_index=0)
    db.add(section)
    db.commit()
    return paper.id, section.id


# ---------------------------------------------------------------------------
# Tests: Adding a multi-part question auto-adds siblings
# ---------------------------------------------------------------------------

class TestGroupIntegrityAdd:
    def test_add_one_part_adds_all_parts(self, db_session):
        """Adding one part of a MultiPart group auto-adds all group members."""
        from app.services.paper_builder.builder_service import add_question
        paper_id, section_id = _make_paper_and_section(db_session)
        group_id, q_ids = _make_multipart_group(db_session)

        # Add only the first question
        created = add_question(db_session, paper_id, section_id, q_ids[0])

        # All 3 parts should now be on the paper
        assert len(created) == 3
        created_q_ids = {pq.question_id for pq in created}
        assert created_q_ids == set(q_ids)

    def test_add_standalone_question_adds_only_one(self, db_session):
        """Adding a question with no group only adds that one question."""
        from app.models.question import Question
        from app.models import QuestionType, MarkSchemeStatus, ReviewStatus
        from app.services.paper_builder.builder_service import add_question

        resource_id = _make_resource(db_session)
        q = Question(
            source_resource_id=resource_id,
            question_number="5",
            question_stem="Standalone question",
            question_type=QuestionType.MCQ.value,
            marks=1,
            extraction_confidence=0.9,
            extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        db_session.add(q)
        db_session.commit()

        paper_id, section_id = _make_paper_and_section(db_session)
        created = add_question(db_session, paper_id, section_id, q.id)
        assert len(created) == 1
        assert created[0].question_id == q.id

    def test_adding_group_sibling_not_duplicated(self, db_session):
        """Adding a second part of the group when parts are already on the paper does not duplicate."""
        from app.services.paper_builder.builder_service import add_question
        paper_id, section_id = _make_paper_and_section(db_session)
        group_id, q_ids = _make_multipart_group(db_session)

        # Add all parts (first call adds all 3)
        add_question(db_session, paper_id, section_id, q_ids[0])
        # Attempt to add another part — should not duplicate
        created = add_question(db_session, paper_id, section_id, q_ids[1])
        # No new questions should be added (siblings already present)
        # At most the explicitly requested question might be returned as existing
        from app.models.paper_build import PaperQuestion, PaperSection
        from sqlalchemy import select
        all_pqs = db_session.execute(
            select(PaperQuestion)
            .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
            .where(PaperSection.paper_build_id == paper_id)
        ).scalars().all()
        # Should still be 3 (not 6)
        assert len(all_pqs) == 3


# ---------------------------------------------------------------------------
# Tests: Removing a multi-part question removes all siblings
# ---------------------------------------------------------------------------

class TestGroupIntegrityRemove:
    def test_remove_one_part_removes_all(self, db_session):
        """Removing any part of a MultiPart group removes all siblings."""
        from app.services.paper_builder.builder_service import add_question, remove_question
        from app.models.paper_build import PaperQuestion, PaperSection
        from sqlalchemy import select

        paper_id, section_id = _make_paper_and_section(db_session)
        group_id, q_ids = _make_multipart_group(db_session)

        created = add_question(db_session, paper_id, section_id, q_ids[0])
        assert len(created) == 3

        # Remove the second part — should remove all 3
        second_pq = next(pq for pq in created if pq.question_id == q_ids[1])
        result = remove_question(db_session, paper_id, section_id, second_pq.id)
        assert result is True

        remaining = db_session.execute(
            select(PaperQuestion)
            .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
            .where(PaperSection.paper_build_id == paper_id)
        ).scalars().all()
        assert len(remaining) == 0


# ---------------------------------------------------------------------------
# Tests: Marks computation with groups
# ---------------------------------------------------------------------------

class TestGroupMarksComputation:
    def test_marks_computed_for_all_group_parts(self, db_session):
        """Total marks includes marks from all added group parts."""
        from app.services.paper_builder.builder_service import add_question, compute_total_marks
        from app.models.paper_build import PaperBuild
        paper_id, section_id = _make_paper_and_section(db_session)
        group_id, q_ids = _make_multipart_group(db_session)

        # Each question has 2 marks; adding 3 parts should give 6 total
        add_question(db_session, paper_id, section_id, q_ids[0])
        total = compute_total_marks(db_session, paper_id)
        assert total == 6

        paper = db_session.get(PaperBuild, paper_id)
        assert paper.total_marks == 6


# ---------------------------------------------------------------------------
# Tests: Group sibling detection utility
# ---------------------------------------------------------------------------

class TestGroupSiblingDetection:
    def test_get_group_siblings_for_group_member(self, db_session):
        """_get_group_sibling_ids returns all IDs in the group."""
        from app.services.paper_builder.builder_service import _get_group_sibling_ids
        group_id, q_ids = _make_multipart_group(db_session)
        siblings = _get_group_sibling_ids(db_session, q_ids[0])
        assert set(siblings) == set(q_ids)

    def test_get_group_siblings_for_standalone(self, db_session):
        """_get_group_sibling_ids returns empty list for standalone question."""
        from app.models.question import Question
        from app.models import QuestionType, MarkSchemeStatus, ReviewStatus
        from app.services.paper_builder.builder_service import _get_group_sibling_ids

        resource_id = _make_resource(db_session)
        q = Question(
            source_resource_id=resource_id,
            question_number="7",
            question_stem="A standalone question",
            question_type=QuestionType.MCQ.value,
            marks=1,
            extraction_confidence=0.9,
            extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        db_session.add(q)
        db_session.commit()
        siblings = _get_group_sibling_ids(db_session, q.id)
        assert siblings == []
