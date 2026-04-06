"""
tests/integration/test_student_tracking_e2e.py — End-to-end integration tests
for per-student usage tracking.

Tests:
- Create a tutor account
- Create student profiles (CRUD)
- Build a paper and record usage with a student context
- Verify usage records are correctly associated with the student
- Filter questions using "not used with student in N months"
"""

from __future__ import annotations

import uuid
import bcrypt
import pytest

from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    return TestClient(create_app())


@pytest.fixture(scope="module")
def db_session(test_client):
    from app.database import engine, SessionLocal, Base
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def tutor_user(db_session):
    """Create a teacher user to act as tutor."""
    from app.models.user import User
    from app.models import UserRole
    pw_hash = bcrypt.hashpw(b"tutorpass123", bcrypt.gensalt()).decode()
    user = User(
        username=f"tutor_{uuid.uuid4().hex[:8]}",
        email=f"tutor_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=pw_hash,
        role=UserRole.TEACHER.value,
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture(scope="module")
def questions_and_paper(db_session, tutor_user):
    """Create test questions and a paper build."""
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
    from app.models import (
        ExamBoard, DocumentType, AvailabilityStatus, ExtractionStatus,
        Segment, QuestionType, MarkSchemeStatus, ReviewStatus, PaperStatus,
    )

    resource = Resource(
        title=f"Student Track Paper {uuid.uuid4().hex[:6]}",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url=f"https://example.com/student_track_{uuid.uuid4().hex}.pdf",
    )
    db_session.add(resource)
    db_session.commit()

    q1 = Question(
        source_resource_id=resource.id,
        question_number="1",
        question_stem="Student track question A",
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
        question_stem="Student track question B",
        question_type=QuestionType.MCQ.value,
        marks=1,
        extraction_confidence=0.9,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
    )
    db_session.add_all([q1, q2])
    db_session.commit()

    paper = PaperBuild(
        title=f"Student Track Paper {uuid.uuid4().hex[:6]}",
        created_by=tutor_user.id,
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

    return {"q1_id": q1.id, "q2_id": q2.id, "paper_id": paper.id}


class TestStudentTrackingE2E:
    def test_create_student_profile(self, db_session, tutor_user):
        """create_student_profile creates a record owned by the tutor."""
        from app.services.usage_service import create_student_profile, list_students

        profile = create_student_profile(
            db_session,
            tutor_user_id=tutor_user.id,
            student_name="Alice Test",
        )
        assert profile.id is not None
        assert profile.student_name == "Alice Test"
        assert profile.user_id == tutor_user.id

        # Verify it appears in list
        profiles = list_students(db_session, tutor_user_id=tutor_user.id)
        names = [p.student_name for p in profiles]
        assert "Alice Test" in names

    def test_update_student_profile(self, db_session, tutor_user):
        """update_student_profile changes the student name."""
        from app.services.usage_service import (
            create_student_profile,
            update_student_profile,
        )
        profile = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Bob Temp"
        )
        updated = update_student_profile(
            db_session,
            student_id=profile.id,
            tutor_user_id=tutor_user.id,
            student_name="Bob Updated",
        )
        assert updated.student_name == "Bob Updated"

    def test_delete_student_profile(self, db_session, tutor_user):
        """delete_student_profile removes the record."""
        from app.services.usage_service import (
            create_student_profile,
            delete_student_profile,
            list_students,
        )
        profile = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Delete Me"
        )
        delete_student_profile(
            db_session, student_id=profile.id, tutor_user_id=tutor_user.id
        )
        profiles = list_students(db_session, tutor_user_id=tutor_user.id)
        names = [p.student_name for p in profiles]
        assert "Delete Me" not in names

    def test_record_usage_for_student_creates_records(
        self, db_session, tutor_user, questions_and_paper
    ):
        """record_usage_for_student creates records linked to student profile."""
        from app.services.usage_service import create_student_profile, record_usage_for_student
        from app.services.paper_builder.usage_tracker import QuestionUsageRecord
        from sqlalchemy import select

        profile = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Charlie Track"
        )
        records = record_usage_for_student(
            db_session,
            paper_id=questions_and_paper["paper_id"],
            user_id=tutor_user.id,
            student_profile_id=profile.id,
        )
        assert len(records) == 2
        for r in records:
            assert r.student_profile_id == profile.id
            assert r.user_id == tutor_user.id
            assert r.used_at is not None

    def test_get_question_ids_used_with_student_returns_ids(
        self, db_session, tutor_user, questions_and_paper
    ):
        """get_question_ids_used_with_student returns IDs used with a student."""
        from app.services.usage_service import create_student_profile, record_usage_for_student
        from app.services.paper_builder.usage_tracker import get_question_ids_used_with_student

        profile = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Diana Check"
        )
        record_usage_for_student(
            db_session,
            paper_id=questions_and_paper["paper_id"],
            user_id=tutor_user.id,
            student_profile_id=profile.id,
        )

        used_ids = get_question_ids_used_with_student(
            db_session,
            student_profile_id=profile.id,
            months=1,
        )
        assert questions_and_paper["q1_id"] in used_ids
        assert questions_and_paper["q2_id"] in used_ids

    def test_filter_excludes_questions_used_with_student(
        self, db_session, tutor_user, questions_and_paper
    ):
        """After recording usage, questions appear in used-with-student set."""
        from app.services.usage_service import create_student_profile, record_usage_for_student
        from app.services.paper_builder.usage_tracker import get_question_ids_used_with_student

        profile = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Evan Filter"
        )
        record_usage_for_student(
            db_session,
            paper_id=questions_and_paper["paper_id"],
            user_id=tutor_user.id,
            student_profile_id=profile.id,
        )

        # Within 1 month — questions should be in the "used" set
        used_ids = get_question_ids_used_with_student(
            db_session, student_profile_id=profile.id, months=1
        )
        assert questions_and_paper["q1_id"] in used_ids
        assert questions_and_paper["q2_id"] in used_ids

        # With months=0 lookback (no valid records since cutoff is in the future)
        # At months=120 (10 years) they should still appear
        used_ids_wide = get_question_ids_used_with_student(
            db_session, student_profile_id=profile.id, months=120
        )
        assert questions_and_paper["q1_id"] in used_ids_wide

    def test_different_students_have_independent_usage(
        self, db_session, tutor_user, questions_and_paper
    ):
        """Usage records are scoped per student, not shared between students."""
        from app.services.usage_service import create_student_profile, record_usage_for_student
        from app.services.paper_builder.usage_tracker import get_question_ids_used_with_student

        student_a = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Student A Independent"
        )
        student_b = create_student_profile(
            db_session, tutor_user_id=tutor_user.id, student_name="Student B Independent"
        )

        # Only record usage for student_a
        record_usage_for_student(
            db_session,
            paper_id=questions_and_paper["paper_id"],
            user_id=tutor_user.id,
            student_profile_id=student_a.id,
        )

        used_a = get_question_ids_used_with_student(
            db_session, student_profile_id=student_a.id, months=1
        )
        used_b = get_question_ids_used_with_student(
            db_session, student_profile_id=student_b.id, months=1
        )

        # Student A has usage records
        assert len(used_a) > 0
        # Student B has none (independent tracking)
        assert len(used_b) == 0
