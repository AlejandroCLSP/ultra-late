"""
tests/unit/test_question_schemas.py — Pydantic schema validation tests for
QuestionResponse, QuestionListItem, and QuestionFilterParams.

Tests:
- Schema instantiation with all fields.
- Optional fields default correctly.
- Enum fields validate their string values.
- marks_min/marks_max constraints.
- not_used_months constraint (ge=1).
- from_attributes round-trip (ORM model -> schema).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import ExamBoard, QualificationLevel, QuestionType, ReviewStatus, MarkSchemeStatus
from app.schemas.question import QuestionFilterParams, QuestionListItem, QuestionResponse


# ---------------------------------------------------------------------------
# QuestionResponse
# ---------------------------------------------------------------------------

class TestQuestionResponse:
    """QuestionResponse — full question record schema."""

    def test_minimal_instantiation(self):
        """Only required field is id (int)."""
        q = QuestionResponse(id=1)
        assert q.id == 1
        assert q.marks is None
        assert q.topic_tags == []
        assert q.spec_point_ids == []
        assert q.mcq_options == []

    def test_all_fields_accepted(self):
        q = QuestionResponse(
            id=42,
            source_resource_id=10,
            question_number="3a",
            question_stem="Calculate the gradient of the curve at x = 2.",
            question_type="Calculation",
            marks=4,
            exam_board=ExamBoard.AQA,
            subject="Mathematics",
            subject_code="7357",
            qualification_level=QualificationLevel.A_LEVEL,
            year=2023,
            session="MayJune",
            tier="Higher",
            component="1",
            region="England",
            is_pre_reform=False,
            topic_tags=["Mathematics > Algebra", "Mathematics > Calculus"],
            spec_point_ids=[101, 102],
            mcq_options=[],
            tables=[],
            extraction_confidence=0.92,
            extraction_rule_version="1.0",
            is_flagged_for_review=False,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        )
        assert q.id == 42
        assert q.marks == 4
        assert q.exam_board == ExamBoard.AQA
        assert q.topic_tags == ["Mathematics > Algebra", "Mathematics > Calculus"]

    def test_is_pre_reform_defaults_false(self):
        q = QuestionResponse(id=1)
        assert q.is_pre_reform is False

    def test_is_flagged_for_review_defaults_false(self):
        q = QuestionResponse(id=1)
        assert q.is_flagged_for_review is False

    def test_review_status_defaults_to_pending(self):
        q = QuestionResponse(id=1)
        assert q.review_status == ReviewStatus.PENDING_REVIEW.value

    def test_mark_scheme_status_defaults_to_no_pair(self):
        q = QuestionResponse(id=1)
        assert q.mark_scheme_status == MarkSchemeStatus.NO_PAIR_FOUND.value

    def test_from_attributes_config_set(self):
        assert QuestionResponse.model_config.get("from_attributes") is True


# ---------------------------------------------------------------------------
# QuestionListItem
# ---------------------------------------------------------------------------

class TestQuestionListItem:
    """QuestionListItem — lightweight summary for list views."""

    def test_minimal_instantiation(self):
        item = QuestionListItem(id=5)
        assert item.id == 5
        assert item.topic_tags == []
        assert item.thumbnail_url is None
        assert item.has_mark_scheme is False

    def test_all_list_fields(self):
        item = QuestionListItem(
            id=99,
            question_number="2b",
            question_type=QuestionType.STRUCTURED.value,
            marks=3,
            exam_board=ExamBoard.OCR,
            subject="Physics",
            year=2022,
            session="MayJune",
            tier="Higher",
            component="2",
            qualification_level=QualificationLevel.GCSE,
            is_pre_reform=False,
            topic_tags=["Physics > Forces"],
            spec_point_ids=[201],
            extraction_confidence=0.85,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            is_flagged_for_review=False,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            has_mark_scheme=True,
        )
        assert item.id == 99
        assert item.has_mark_scheme is True
        assert item.topic_tags == ["Physics > Forces"]

    def test_topic_tags_empty_default(self):
        item = QuestionListItem(id=1)
        assert item.topic_tags == []

    def test_spec_point_ids_empty_default(self):
        item = QuestionListItem(id=1)
        assert item.spec_point_ids == []

    def test_from_attributes_config_set(self):
        assert QuestionListItem.model_config.get("from_attributes") is True


# ---------------------------------------------------------------------------
# QuestionFilterParams
# ---------------------------------------------------------------------------

class TestQuestionFilterParams:
    """QuestionFilterParams — validated query parameters."""

    def test_defaults(self):
        params = QuestionFilterParams()
        assert params.page == 1
        assert params.page_size == 50
        assert params.board is None
        assert params.marks_min is None
        assert params.marks_max is None
        assert params.not_used_months is None

    def test_board_enum_validation(self):
        params = QuestionFilterParams(board=ExamBoard.AQA)
        assert params.board == ExamBoard.AQA

    def test_marks_min_ge_zero(self):
        with pytest.raises(ValidationError):
            QuestionFilterParams(marks_min=-1)

    def test_marks_max_ge_zero(self):
        with pytest.raises(ValidationError):
            QuestionFilterParams(marks_max=-1)

    def test_marks_min_zero_accepted(self):
        params = QuestionFilterParams(marks_min=0)
        assert params.marks_min == 0

    def test_not_used_months_ge_one(self):
        with pytest.raises(ValidationError):
            QuestionFilterParams(not_used_months=0)

    def test_not_used_months_one_accepted(self):
        params = QuestionFilterParams(not_used_months=1)
        assert params.not_used_months == 1

    def test_page_ge_one(self):
        with pytest.raises(ValidationError):
            QuestionFilterParams(page=0)

    def test_page_size_bounds(self):
        with pytest.raises(ValidationError):
            QuestionFilterParams(page_size=0)
        with pytest.raises(ValidationError):
            QuestionFilterParams(page_size=201)

    def test_page_size_boundary_valid(self):
        params = QuestionFilterParams(page_size=200)
        assert params.page_size == 200

    def test_has_diagram_bool(self):
        params = QuestionFilterParams(has_diagram=True)
        assert params.has_diagram is True

    def test_has_equation_bool(self):
        params = QuestionFilterParams(has_equation=False)
        assert params.has_equation is False

    def test_has_mark_scheme_bool(self):
        params = QuestionFilterParams(has_mark_scheme=True)
        assert params.has_mark_scheme is True

    def test_is_pre_reform_filter(self):
        params = QuestionFilterParams(is_pre_reform=True)
        assert params.is_pre_reform is True

    def test_all_optional_fields_none(self):
        """All filter fields are optional."""
        params = QuestionFilterParams()
        for field_name in [
            "board", "subject", "year", "session", "tier", "component",
            "qualification_level", "question_type", "topic", "spec_point_id",
            "marks_min", "marks_max", "has_diagram", "has_equation",
            "has_mark_scheme", "is_pre_reform", "not_used_months",
        ]:
            assert getattr(params, field_name) is None, f"{field_name} should default to None"
