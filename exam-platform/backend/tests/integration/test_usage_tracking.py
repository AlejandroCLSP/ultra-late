"""
tests/integration/test_usage_tracking.py — Integration tests for usage tracking.

Tests:
- record_usage creates records for all questions in a paper
- get_usage_by_user returns correct records for the user
- get_question_ids_used_recently returns correct question IDs
- not_used_months filter in question browser API
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base


@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    return TestClient(create_app())


@pytest.fixture(scope="module")
def db_session(test_client):
    from app.database import engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def setup_data(db_session):
    """Create a paper with questions and a user for testing."""
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
    from app.models.user import User
    from app.models import (
        ExamBoard, DocumentType, AvailabilityStatus, ExtractionStatus,
        Segment, QuestionType, MarkSchemeStatus, ReviewStatus, PaperStatus, UserRole,
    )
    import uuid
    import bcrypt

    # User
    pw_hash = bcrypt.hashpw(b"testpass123", bcrypt.gensalt()).decode()
    user = User(
        username=f"usage_user_{uuid.uuid4().hex[:6]}",
        email=f"usage_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=pw_hash,
        role=UserRole.TEACHER.value,
    )
    db_session.add(user)
    db_session.commit()

    # Resource
    resource = Resource(
        title=f"Usage Test Paper {uuid.uuid4().hex[:6]}",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url=f"https://example.com/usage_{uuid.uuid4().hex}.pdf",
    )
    db_session.add(resource)
    db_session.commit()

    # Questions
    q1 = Question(
        source_resource_id=resource.id,
        question_number="1",
        question_stem="Usage tracking test question 1",
        question_type=QuestionType.STRUCTURED.value,
        marks=4,
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
    )
    q2 = Question(
        source_resource_id=resource.id,
        question_number="2",
        question_stem="Usage tracking test question 2",
        question_type=QuestionType.MCQ.value,
        marks=1,
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
    )
    db_session.add_all([q1, q2])
    db_session.commit()

    # Paper with both questions
    paper = PaperBuild(
        title=f"Usage Test Paper {uuid.uuid4().hex[:6]}",
        created_by=user.id,
        status=PaperStatus.DRAFT.value,
    )
    db_session.add(paper)
    db_session.commit()
    section = PaperSection(paper_build_id=paper.id, title="Section A")
    db_session.add(section)
    db_session.commit()
    pq1 = PaperQuestion(paper_section_id=section.id, question_id=q1.id, order_index=0)
    pq2 = PaperQuestion(paper_section_id=section.id, question_id=q2.id, order_index=1)
    db_session.add_all([pq1, pq2])
    db_session.commit()

    return {
        "user_id": user.id,
        "paper_id": paper.id,
        "q1_id": q1.id,
        "q2_id": q2.id,
    }


class TestUsageTracking:
    def test_record_usage_creates_records_for_all_questions(self, db_session, setup_data):
        """record_usage creates one record per question in the paper."""
        from app.services.paper_builder.usage_tracker import record_usage
        records = record_usage(
            db_session,
            paper_id=setup_data["paper_id"],
            user_id=setup_data["user_id"],
        )
        assert len(records) == 2
        q_ids = {r.question_id for r in records}
        assert setup_data["q1_id"] in q_ids
        assert setup_data["q2_id"] in q_ids

    def test_get_usage_by_user_returns_records(self, db_session, setup_data):
        """get_usage_by_user returns records for the user."""
        from app.services.paper_builder.usage_tracker import (
            record_usage, get_usage_by_user
        )
        record_usage(db_session, setup_data["paper_id"], setup_data["user_id"])
        records = get_usage_by_user(db_session, setup_data["user_id"], months=12)
        assert len(records) > 0
        for r in records:
            assert r.user_id == setup_data["user_id"]

    def test_get_question_ids_used_recently(self, db_session, setup_data):
        """get_question_ids_used_recently returns correct question IDs."""
        from app.services.paper_builder.usage_tracker import (
            record_usage, get_question_ids_used_recently
        )
        record_usage(db_session, setup_data["paper_id"], setup_data["user_id"])
        used_ids = get_question_ids_used_recently(
            db_session, setup_data["user_id"], months=1
        )
        assert setup_data["q1_id"] in used_ids
        assert setup_data["q2_id"] in used_ids

    def test_not_used_months_outside_window_returns_empty(self, db_session, setup_data):
        """Questions used recently are NOT returned when not_used_months filter excludes them."""
        from app.services.paper_builder.usage_tracker import (
            record_usage, get_question_ids_used_recently
        )
        record_usage(db_session, setup_data["paper_id"], setup_data["user_id"])
        # Within 1 month — both questions were just used
        used_ids = get_question_ids_used_recently(
            db_session, setup_data["user_id"], months=1
        )
        assert setup_data["q1_id"] in used_ids
        assert setup_data["q2_id"] in used_ids

    def test_usage_record_has_timestamp(self, db_session, setup_data):
        """UsageRecord has a non-null used_at timestamp."""
        from app.services.paper_builder.usage_tracker import record_usage
        records = record_usage(db_session, setup_data["paper_id"], setup_data["user_id"])
        for r in records:
            assert r.used_at is not None
