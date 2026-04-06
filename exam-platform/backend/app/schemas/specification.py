"""
schemas/specification.py — Pydantic schemas for SpecificationPoint API.

Schemas:
  SpecPointResponse     — Full spec point response
  SpecPointCreate       — Create request payload
  SpecPointUpdate       — Partial update (all fields optional)
  SpecMappingReviewItem — A question pending spec mapping review
  SpecPointFilterParams — Query parameters for filtering spec points
  SpecMappingApprove    — Approve spec mapping with optional adjusted spec_point_ids
"""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class SpecPointBase(BaseModel):
    """Shared fields between create and response schemas."""
    exam_board: str
    subject: str
    qualification_level: str
    code: str
    description: str
    spec_version: str = "Current"
    parent_code: Optional[str] = None
    is_active: bool = True


class SpecPointCreate(SpecPointBase):
    """Request body for POST /api/admin/specpoints."""
    pass


class SpecPointUpdate(BaseModel):
    """Request body for PUT /api/admin/specpoints/{id}.

    All fields are optional — only provided fields are updated.
    """
    exam_board: Optional[str] = None
    subject: Optional[str] = None
    qualification_level: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    spec_version: Optional[str] = None
    parent_code: Optional[str] = None
    is_active: Optional[bool] = None


class SpecPointResponse(SpecPointBase):
    """Response model for a single SpecificationPoint."""
    id: int

    model_config = {"from_attributes": True}


class SpecMappingReviewItem(BaseModel):
    """A question pending spec mapping review.

    Returned by GET /api/admin/review/specmappings.
    """
    id: int
    question_number: Optional[str] = None
    question_stem: Optional[str] = None
    marks: Optional[int] = None
    exam_board: Optional[str] = None
    subject: Optional[str] = None
    qualification_level: Optional[str] = None
    year: Optional[int] = None
    is_pre_reform: bool = False
    spec_point_ids: Optional[List[int]] = None
    review_status: str

    model_config = {"from_attributes": True}


class SpecMappingApprove(BaseModel):
    """Request body for PUT /api/admin/review/specmappings/{id}/approve."""
    spec_point_ids: List[int] = Field(
        default_factory=list,
        description="IDs of approved SpecificationPoint records to assign to this question.",
    )


class SpecPointFilterParams(BaseModel):
    """Query parameters for GET /api/admin/specpoints."""
    board: Optional[str] = None
    subject: Optional[str] = None
    level: Optional[str] = None
    spec_version: Optional[str] = None
    is_active: Optional[bool] = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
