"""
app/schemas/question.py — Pydantic schemas for Question API responses and filters.

Schemas:
  QuestionBase         — shared fields (used internally)
  QuestionResponse     — full Question record in API responses
  QuestionListItem     — lightweight summary for list/search views
  QuestionFilterParams — validated query parameters for filtering questions

Design notes:
- All enum fields accept their string values (StrEnum members).
- topic_tags and spec_point_ids are JSON arrays stored as lists.
- mcq_options is a JSON list of {label: str, text: str} dicts.
- marks_min/marks_max are inclusive bounds for filtering.
- not_used_months (Phase 6): filter out questions used in a paper within N months.
  Stored here as a schema field; the filter is implemented fully in Phase 6.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models import (
    ExamBoard,
    MarkSchemeStatus,
    QualificationLevel,
    QuestionType,
    Region,
    ReviewStatus,
    Session as ExamSession,
    Tier,
)


# ---------------------------------------------------------------------------
# Shared base
# ---------------------------------------------------------------------------

class QuestionBase(BaseModel):
    """Fields shared across Question schemas."""

    source_resource_id: int | None = None
    question_group_id: int | None = None

    # Identification
    question_number: str | None = None
    question_stem: str | None = None
    question_type: str | None = None

    # Marks
    marks: int | None = None

    # Inherited metadata (from parent Resource)
    exam_board: ExamBoard | None = None
    subject: str | None = None
    subject_code: str | None = None
    qualification_level: QualificationLevel | None = None
    year: int | None = None
    session: ExamSession | None = None
    tier: Tier | None = None
    component: str | None = None
    region: Region | None = None
    is_pre_reform: bool = False

    # Classification tags
    topic_tags: list[str] = Field(default_factory=list)
    spec_point_ids: list[int] = Field(default_factory=list)

    # MCQ content
    mcq_options: list[dict[str, Any]] = Field(default_factory=list)

    # Tables (JSON)
    tables: list[dict[str, Any]] = Field(default_factory=list)

    # Mark scheme
    mark_scheme_content: dict[str, Any] | None = None
    mark_scheme_status: str = MarkSchemeStatus.NO_PAIR_FOUND.value

    # Extraction quality
    extraction_confidence: float | None = None
    extraction_rule_version: str | None = None
    is_flagged_for_review: bool = False
    review_status: str = ReviewStatus.PENDING_REVIEW.value


# ---------------------------------------------------------------------------
# Full response schema
# ---------------------------------------------------------------------------

class QuestionResponse(QuestionBase):
    """Full Question record returned in individual question API responses."""

    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# List item schema (lightweight)
# ---------------------------------------------------------------------------

class QuestionListItem(BaseModel):
    """Lightweight Question summary for list and search views.

    Omits large text fields (question_stem, mark_scheme_content) to keep
    list payloads small. Clients fetch the full QuestionResponse for detail.

    Phase 6 additions (T123+):
      - thumbnail_url: str | None
      - has_mark_scheme: bool derived from mark_scheme_status
      - favourite_status: bool (requires user context)
    """

    id: int
    question_number: str | None = None
    question_type: str | None = None
    marks: int | None = None
    exam_board: ExamBoard | None = None
    subject: str | None = None
    year: int | None = None
    session: ExamSession | None = None
    tier: Tier | None = None
    component: str | None = None
    qualification_level: QualificationLevel | None = None
    is_pre_reform: bool = False
    topic_tags: list[str] = Field(default_factory=list)
    spec_point_ids: list[int] = Field(default_factory=list)

    @classmethod
    def model_validate(cls, obj, *args, **kwargs):
        """Override to handle None JSON fields from SQLite."""
        if hasattr(obj, "__dict__") or hasattr(obj, "__table__"):
            # Coerce None list fields to empty lists
            if getattr(obj, "topic_tags", None) is None:
                obj.topic_tags = []
            if getattr(obj, "spec_point_ids", None) is None:
                obj.spec_point_ids = []
            if getattr(obj, "mcq_options", None) is None:
                obj.mcq_options = []
        return super().model_validate(obj, *args, **kwargs)
    extraction_confidence: float | None = None
    review_status: str = ReviewStatus.PENDING_REVIEW.value
    is_flagged_for_review: bool = False
    mark_scheme_status: str = MarkSchemeStatus.NO_PAIR_FOUND.value

    # Content flags (Phase 6)
    has_diagram: bool = False
    has_equation: bool = False
    has_mark_scheme: bool = False

    # Phase 6 additions
    thumbnail_url: str | None = None
    question_stem: str | None = None  # included for search result previews
    is_favourite: bool = False         # requires user context — default False

    # Phase 12 — usage tracking fields
    usage_count: int = 0               # number of times used in built papers
    last_used_at: datetime | None = None  # timestamp of most recent use

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Filter parameters schema
# ---------------------------------------------------------------------------

class QuestionFilterParams(BaseModel):
    """Validated query parameters for filtering the question catalogue.

    Used by ``GET /api/questions`` and ``GET /api/admin/review/questions``.
    All fields are optional — omitted fields are not applied as filters.

    Phase 6 fields:
      - not_used_months: exclude questions used in a paper within N months.
        Full implementation in Phase 6 (T123+).
    """

    board: ExamBoard | None = None
    subject: str | None = None
    year: int | None = None
    session: ExamSession | None = None
    tier: Tier | None = None
    component: str | None = None
    qualification_level: QualificationLevel | None = None

    # Question classification
    question_type: QuestionType | None = None
    topic: str | None = None
    spec_point_id: int | None = None

    # Marks range (inclusive)
    marks_min: int | None = Field(default=None, ge=0)
    marks_max: int | None = Field(default=None, ge=0)

    # Content flags
    has_diagram: bool | None = None
    has_equation: bool | None = None
    has_mark_scheme: bool | None = None

    # Pre-reform filter
    is_pre_reform: bool | None = None

    # Phase 6: exclude questions recently used in a built paper
    not_used_months: int | None = Field(
        default=None,
        ge=1,
        description="Exclude questions used in any built paper within N months",
    )

    # Pagination
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
