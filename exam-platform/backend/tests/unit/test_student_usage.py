"""
tests/unit/test_student_usage.py — Unit tests for per-student usage tracking.

Tests:
- StudentProfile CRUD for teacher/tutor accounts
- QuestionUsageRecord with optional student_profile_id
- "Not used with [Student] in last N months" filter
- question cards include usage per student
"""

from __future__ import annotations

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_db():
    return MagicMock()


@pytest.fixture
def sample_student_data():
    return {"student_name": "Alice Smith"}


# ---------------------------------------------------------------------------
# StudentProfile model tests
# ---------------------------------------------------------------------------

class TestStudentProfileModel:
    def test_student_profile_has_required_fields(self):
        """StudentProfile model has user_id, student_name, created_at."""
        from app.models.user import StudentProfile
        sp = StudentProfile(user_id=1, student_name="Alice Smith")
        assert sp.student_name == "Alice Smith"
        assert sp.user_id == 1

    def test_student_profile_repr(self):
        """StudentProfile has a useful __repr__."""
        from app.models.user import StudentProfile
        sp = StudentProfile(id=1, user_id=2, student_name="Bob Jones")
        assert "Bob Jones" in repr(sp) or "1" in repr(sp)


# ---------------------------------------------------------------------------
# Usage service: per-student tracking
# ---------------------------------------------------------------------------

class TestStudentUsageService:
    def test_create_student_profile(self, mock_db):
        """create_student creates a StudentProfile for the given tutor."""
        from app.services.usage_service import create_student_profile
        from app.models.user import StudentProfile

        mock_profile = MagicMock(spec=StudentProfile)
        mock_profile.id = 1
        mock_profile.student_name = "Alice Smith"
        mock_profile.user_id = 10

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("app.services.usage_service.StudentProfile", return_value=mock_profile):
            result = create_student_profile(mock_db, tutor_user_id=10, student_name="Alice Smith")

        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        assert result.student_name == "Alice Smith"

    def test_list_students_for_tutor(self, mock_db):
        """list_students returns StudentProfiles owned by the tutor."""
        from app.services.usage_service import list_students

        profiles = [
            MagicMock(user_id=1, student_name="Alice"),
            MagicMock(user_id=1, student_name="Bob"),
        ]
        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = profiles
        mock_db.query.return_value = mock_query

        results = list_students(mock_db, tutor_user_id=1)
        assert len(results) == 2

    def test_update_student_profile(self, mock_db):
        """update_student changes the student's name."""
        from app.services.usage_service import update_student_profile

        profile = MagicMock()
        profile.student_name = "Old Name"
        profile.user_id = 1
        mock_db.get.return_value = profile
        mock_db.commit = MagicMock()

        update_student_profile(mock_db, student_id=1, tutor_user_id=1, student_name="New Name")

        mock_db.commit.assert_called()
        assert profile.student_name == "New Name"

    def test_delete_student_profile(self, mock_db):
        """delete_student removes the StudentProfile record."""
        from app.services.usage_service import delete_student_profile

        profile = MagicMock()
        profile.id = 1
        profile.user_id = 1
        mock_db.get.return_value = profile
        mock_db.delete = MagicMock()
        mock_db.commit = MagicMock()

        delete_student_profile(mock_db, student_id=1, tutor_user_id=1)

        mock_db.delete.assert_called_once_with(profile)
        mock_db.commit.assert_called_once()

    def test_delete_wrong_owner_raises_404(self, mock_db):
        """delete_student raises 404 when the profile belongs to another tutor."""
        from app.services.usage_service import delete_student_profile
        from fastapi import HTTPException

        profile = MagicMock()
        profile.id = 1
        profile.user_id = 99  # different tutor
        mock_db.get.return_value = profile

        with pytest.raises(HTTPException) as exc_info:
            delete_student_profile(mock_db, student_id=1, tutor_user_id=1)

        assert exc_info.value.status_code == 404


# ---------------------------------------------------------------------------
# Per-student usage recording
# ---------------------------------------------------------------------------

class TestStudentUsageRecording:
    def test_record_usage_with_student_profile_id(self, mock_db):
        """record_usage_for_student creates records with student_profile_id set."""
        # Ensure all FK-referenced models are registered in SQLAlchemy's registry
        import app.models.question       # noqa: F401
        import app.models.user           # noqa: F401
        import app.models.paper_build    # noqa: F401
        import app.models.examiner_insight  # noqa: F401
        from app.services.usage_service import record_usage_for_student
        from app.services.paper_builder.usage_tracker import QuestionUsageRecord

        # Mock the paper questions
        pq1 = MagicMock()
        pq1.question_id = 100

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [pq1]
        execute_mock = MagicMock()
        execute_mock.scalars.return_value = scalars_mock
        mock_db.execute.return_value = execute_mock
        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        records = record_usage_for_student(
            mock_db,
            paper_id=1,
            user_id=10,
            student_profile_id=5,
        )

        mock_db.add.assert_called()
        mock_db.commit.assert_called()

    def test_get_question_ids_used_with_student(self, mock_db):
        """get_question_ids_used_with_student returns IDs used with that student."""
        from app.services.usage_service import get_question_ids_used_with_student

        now = datetime.now(timezone.utc)
        rec1 = MagicMock()
        rec1.question_id = 10
        rec1.student_profile_id = 5
        rec1.used_at = now - timedelta(days=5)

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [rec1]
        execute_mock = MagicMock()
        execute_mock.scalars.return_value = scalars_mock
        mock_db.execute.return_value = execute_mock

        result = get_question_ids_used_with_student(
            mock_db, student_profile_id=5, months=1
        )
        assert 10 in result

    def test_not_used_with_student_filter_excludes_recent(self, mock_db):
        """Questions used with student in N months are excluded from filter results."""
        from app.services.usage_service import get_question_ids_used_with_student

        now = datetime.now(timezone.utc)
        # Question used 5 days ago with this student
        rec = MagicMock()
        rec.question_id = 42
        rec.student_profile_id = 3
        rec.used_at = now - timedelta(days=5)

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [rec]
        execute_mock = MagicMock()
        execute_mock.scalars.return_value = scalars_mock
        mock_db.execute.return_value = execute_mock

        # With months=1, question used 5 days ago should be in the "used" set
        used_ids = get_question_ids_used_with_student(
            mock_db, student_profile_id=3, months=1
        )
        assert 42 in used_ids

    def test_usage_record_has_student_profile_id_field(self):
        """QuestionUsageRecord model has a student_profile_id column."""
        import app.models.question       # noqa: F401
        import app.models.user           # noqa: F401
        import app.models.paper_build    # noqa: F401
        import app.models.examiner_insight  # noqa: F401
        from app.services.paper_builder.usage_tracker import QuestionUsageRecord
        # Check the column exists on the model
        assert hasattr(QuestionUsageRecord, "student_profile_id")


# ---------------------------------------------------------------------------
# Usage display on question responses
# ---------------------------------------------------------------------------

class TestUsageDisplayOnQuestions:
    def test_question_list_item_has_usage_fields(self):
        """QuestionListItem schema includes usage_count and last_used_at fields."""
        from app.schemas.question import QuestionListItem
        fields = QuestionListItem.model_fields
        assert "usage_count" in fields, "QuestionListItem must have usage_count field"
        assert "last_used_at" in fields, "QuestionListItem must have last_used_at field"

    def test_usage_count_defaults_to_zero(self):
        """QuestionListItem usage_count defaults to 0."""
        from app.schemas.question import QuestionListItem
        item = QuestionListItem(id=1)
        assert item.usage_count == 0

    def test_last_used_at_defaults_to_none(self):
        """QuestionListItem last_used_at defaults to None."""
        from app.schemas.question import QuestionListItem
        item = QuestionListItem(id=1)
        assert item.last_used_at is None
