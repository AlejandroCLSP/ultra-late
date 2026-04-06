"""
app/schemas/resource.py — Pydantic schemas for Resource and ResourceGroup.

Schemas:
  ResourceBase         — shared fields
  ResourceCreate       — for creating a new resource
  ResourceResponse     — full resource in API responses
  ResourceListItem     — lightweight list item
  ResourceFilterParams — query parameters for filtering resources
  ResourceGroupResponse — ResourceGroup with nested resources list
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models import (
    AvailabilityStatus,
    DocumentType,
    ExamBoard,
    ExtractionStatus,
    QualificationLevel,
    Region,
    Segment,
    Session as ExamSession,
    Tier,
)


class ResourceBase(BaseModel):
    """Fields shared by create and response schemas."""

    title: str | None = None
    original_filename: str | None = None
    exam_board: ExamBoard | None = None
    subject: str | None = None
    subject_code: str | None = None
    qualification_level: QualificationLevel | None = None
    year: int | None = None
    session: ExamSession | None = None
    tier: Tier | None = None
    component: str | None = None
    document_type: DocumentType | None = None
    source_url: str | None = None
    alternate_urls: list[str] = Field(default_factory=list)
    local_path: str | None = None
    segment: Segment | None = None
    file_hash: str | None = None
    file_hash_history: list[str] = Field(default_factory=list)
    file_size_bytes: int | None = None
    availability_status: AvailabilityStatus | None = None
    metadata_confidence: float | None = None
    extraction_status: ExtractionStatus | None = None
    region: Region | None = None
    is_pre_reform: bool = False


class ResourceCreate(ResourceBase):
    """Schema for creating a new Resource."""

    source_url: str  # required on create

    model_config = {"from_attributes": True}


class ResourceResponse(ResourceBase):
    """Full Resource schema for API responses."""

    id: int
    first_discovered: datetime | None = None
    last_verified: datetime | None = None

    model_config = {"from_attributes": True}


class ResourceListItem(BaseModel):
    """Lightweight resource representation for list endpoints."""

    id: int
    title: str | None = None
    exam_board: ExamBoard | None = None
    subject: str | None = None
    subject_code: str | None = None
    qualification_level: QualificationLevel | None = None
    year: int | None = None
    session: ExamSession | None = None
    tier: Tier | None = None
    document_type: DocumentType | None = None
    availability_status: AvailabilityStatus | None = None
    metadata_confidence: float | None = None
    extraction_status: ExtractionStatus | None = None
    local_path: str | None = None
    resource_group_id: int | None = None
    duplicate_count: int = 1  # Phase 15: deduplication count

    model_config = {"from_attributes": True}


class ResourceCopyItem(BaseModel):
    """Lightweight copy record for copies endpoint."""
    id: int
    source_url: str | None = None
    first_discovered: datetime | None = None
    file_hash: str | None = None
    file_size_bytes: int | None = None

    model_config = {"from_attributes": True}


class ResourceFilterParams(BaseModel):
    """Query parameters for filtering resources."""

    board: ExamBoard | None = None
    subject: str | None = None
    year: int | None = None
    document_type: DocumentType | None = None
    availability_status: AvailabilityStatus | None = None
    extraction_status: ExtractionStatus | None = None
    is_pre_reform: bool | None = None
    min_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class ResourceGroupResponse(BaseModel):
    """ResourceGroup with its nested resources."""

    id: int
    board: str
    subject: str
    year: int
    component: str | None
    resources: list[ResourceListItem] = Field(default_factory=list)

    model_config = {"from_attributes": True}
