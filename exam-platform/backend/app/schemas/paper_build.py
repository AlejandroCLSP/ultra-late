"""
schemas/paper_build.py — Pydantic request/response schemas for the paper builder.

Schemas:
  PaperBuildCreate      — payload for POST /api/builder/papers
  PaperBuildUpdate      — payload for PUT /api/builder/papers/{id}
  PaperBuildResponse    — full paper detail including sections
  PaperBuildList        — list-view item (no nested questions)
  PaperSectionCreate    — payload for POST /api/builder/papers/{id}/sections
  PaperSectionUpdate    — payload for PUT /api/builder/papers/{id}/sections/{sid}
  PaperSectionResponse  — section with nested question list
  PaperQuestionAdd      — payload for POST .../questions
  PaperQuestionResponse — question placement response
  ReorderRequest        — payload for PUT .../reorder (sections or questions)
  SmartSuggestResponse  — list of suggestions with reasons
  DuplicateWarning      — returned when a near-duplicate is detected
  PaperVersionResponse  — version snapshot summary
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Section Schemas
# ---------------------------------------------------------------------------

class PaperSectionCreate(BaseModel):
    title: str = Field(default="Section A", max_length=300)
    instructions: Optional[str] = None
    question_type_descriptor: Optional[str] = Field(default=None, max_length=300)
    order_index: Optional[int] = Field(default=None, ge=0)


class PaperSectionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=300)
    instructions: Optional[str] = None
    question_type_descriptor: Optional[str] = Field(default=None, max_length=300)
    order_index: Optional[int] = Field(default=None, ge=0)


class PaperQuestionResponse(BaseModel):
    id: int
    paper_section_id: int
    question_id: int
    order_index: int
    answer_space_override: Optional[Any] = None
    tier_assignment: Optional[str] = None
    custom_marks: Optional[int] = None
    # Enriched from Question table
    question_text: Optional[str] = None
    question_type: Optional[str] = None
    marks: Optional[int] = None
    exam_board: Optional[str] = None
    subject: Optional[str] = None

    model_config = {"from_attributes": True}


class PaperSectionResponse(BaseModel):
    id: int
    paper_build_id: int
    title: str
    instructions: Optional[str] = None
    question_type_descriptor: Optional[str] = None
    order_index: int
    marks: int
    questions: list[PaperQuestionResponse] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Paper Schemas
# ---------------------------------------------------------------------------

class PaperBuildCreate(BaseModel):
    title: str = Field(max_length=500)
    subject: Optional[str] = Field(default=None, max_length=200)
    board_attribution: Optional[str] = Field(default=None, max_length=200)
    qualification_level: Optional[str] = Field(default=None, max_length=50)
    tier: Optional[str] = Field(default=None, max_length=50)
    tiered_mode: bool = False
    date: Optional[str] = Field(default=None, max_length=20)
    duration_minutes: Optional[int] = Field(default=None, ge=1)
    instructions: Optional[str] = None
    watermark_text: Optional[str] = Field(default=None, max_length=200)
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None


class PaperBuildUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=500)
    subject: Optional[str] = Field(default=None, max_length=200)
    board_attribution: Optional[str] = Field(default=None, max_length=200)
    qualification_level: Optional[str] = Field(default=None, max_length=50)
    tier: Optional[str] = Field(default=None, max_length=50)
    tiered_mode: Optional[bool] = None
    date: Optional[str] = Field(default=None, max_length=20)
    duration_minutes: Optional[int] = Field(default=None, ge=1)
    instructions: Optional[str] = None
    watermark_text: Optional[str] = Field(default=None, max_length=200)
    cover_page_config: Optional[dict] = None
    status: Optional[str] = None


class PaperBuildResponse(BaseModel):
    id: int
    title: str
    subject: Optional[str] = None
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = None
    tier: Optional[str] = None
    tiered_mode: bool
    date: Optional[str] = None
    duration_minutes: Optional[int] = None
    instructions: Optional[str] = None
    total_marks: int
    status: str
    watermark_text: Optional[str] = None
    cover_page_config: Optional[Any] = None
    reference_supplement_id: Optional[int] = None
    created_by: Optional[int] = None
    current_version_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    sections: list[PaperSectionResponse] = []

    model_config = {"from_attributes": True}


class PaperBuildList(BaseModel):
    """Lightweight list-view item — no nested questions."""
    id: int
    title: str
    subject: Optional[str] = None
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = None
    total_marks: int
    status: str
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Question Placement Schemas
# ---------------------------------------------------------------------------

class PaperQuestionAdd(BaseModel):
    question_id: int
    order_index: Optional[int] = Field(default=None, ge=0)
    answer_space_override: Optional[dict] = None
    tier_assignment: Optional[str] = Field(default=None, max_length=20)
    custom_marks: Optional[int] = Field(default=None, ge=0)


# ---------------------------------------------------------------------------
# Reorder Schemas
# ---------------------------------------------------------------------------

class ReorderRequest(BaseModel):
    """Generic reorder payload: provide the IDs in the desired new order."""
    ordered_ids: list[int]


# ---------------------------------------------------------------------------
# Smart Suggest Schemas
# ---------------------------------------------------------------------------

class SmartSuggestItem(BaseModel):
    question_id: int
    reason: str
    spec_point_code: Optional[str] = None
    marks: Optional[int] = None
    question_type: Optional[str] = None


class SmartSuggestResponse(BaseModel):
    suggestions: list[SmartSuggestItem]
    total_suggestions: int


# ---------------------------------------------------------------------------
# Duplicate Detection Schemas
# ---------------------------------------------------------------------------

class DuplicateWarning(BaseModel):
    is_duplicate: bool
    similarity_score: float = Field(ge=0.0, le=1.0)
    duplicate_type: str  # "exact" | "similar" | "same_source"
    existing_question_id: Optional[int] = None
    message: str


# ---------------------------------------------------------------------------
# Version Schemas
# ---------------------------------------------------------------------------

class PaperVersionResponse(BaseModel):
    id: int
    paper_build_id: int
    version_number: int
    version_label: Optional[str] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None
    snapshot: Optional[Any] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# QA Report Schemas  (Phase 10)
# ---------------------------------------------------------------------------

class QACheckResultResponse(BaseModel):
    """Result of a single QA check."""
    name: str
    status: str          # "pass" | "warn" | "fail"
    severity: str        # "blocking" | "warning"
    message: str


class QAReportResponse(BaseModel):
    """Full QA report for a paper before export."""
    paper_id: int
    export_blocked: bool
    has_warnings: bool
    pass_count: int
    warn_count: int
    fail_count: int
    checks: list[QACheckResultResponse]


# ---------------------------------------------------------------------------
# Version History Schemas (Phase 10)
# ---------------------------------------------------------------------------

class PaperVersionSave(BaseModel):
    """Payload for explicitly saving a named version."""
    label: str = Field(..., max_length=300, description="Human-readable version label")


class PaperVersionListItem(BaseModel):
    """Summary row for the version history list."""
    id: int
    paper_build_id: int
    version_number: int
    version_label: Optional[str] = None
    trigger: Optional[str] = None   # "auto" | "manual" | "export" | "final"
    question_count: Optional[int] = None
    total_marks: Optional[int] = None
    created_by: Optional[int] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class VersionDiffItem(BaseModel):
    """A single question change between two versions."""
    question_id: int
    change_type: str   # "added" | "removed" | "reordered"
    from_position: Optional[int] = None
    to_position: Optional[int] = None


class VersionDiffResponse(BaseModel):
    """Diff result between two paper versions."""
    version_a_id: int
    version_b_id: int
    added: list[VersionDiffItem]
    removed: list[VersionDiffItem]
    reordered: list[VersionDiffItem]
    metadata_changes: dict[str, Any]


# ---------------------------------------------------------------------------
# Batch Generation Schemas (Phase 10)
# ---------------------------------------------------------------------------

class BatchVariantRequest(BaseModel):
    """Request body for Mode A — randomised variants."""
    num_variants: int = Field(default=2, ge=1, le=10)
    randomise_scope: str = Field(
        default="within_sections",
        description="'within_sections' or 'across_paper'",
    )
    seed: Optional[int] = Field(
        default=None,
        description="Random seed for reproducibility. Omit for true randomness.",
    )


class BatchDifferentRequest(BaseModel):
    """Request body for Mode B — distinct papers."""
    num_papers: int = Field(default=2, ge=1, le=5)
    marks_per_paper: int = Field(default=60, ge=1)
    board: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    qualification_level: Optional[str] = None


class BatchStatusResponse(BaseModel):
    """Status of an async batch generation task."""
    task_id: str
    status: Literal["pending", "running", "complete", "failed"]
    progress: int        # 0–100
    papers_generated: int
    total_requested: int
    paper_ids: list[int]
    error: Optional[str] = None
