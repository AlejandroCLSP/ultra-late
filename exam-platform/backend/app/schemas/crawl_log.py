"""
app/schemas/crawl_log.py — Pydantic schemas for CrawlLog.

Schemas:
  CrawlLogResponse     — full crawl log in API responses
  CrawlLogListItem     — lightweight list item
  CrawlTriggerRequest  — request body for POST /api/admin/crawl/trigger
  CrawlHealthResponse  — per-board health summary
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CrawlLogListItem(BaseModel):
    """Lightweight crawl log for list endpoints."""

    id: int
    board: str
    crawl_type: str
    started_at: datetime | None
    completed_at: datetime | None
    status: str | None
    resources_discovered: int | None
    resources_updated: int | None
    resources_failed: int | None

    model_config = {"from_attributes": True}


class CrawlLogResponse(CrawlLogListItem):
    """Full crawl log including error and anomaly details."""

    errors: dict[str, Any] | list | None = None
    anomalies_detected: dict[str, Any] | list | None = None
    duration_seconds: float | None = None

    model_config = {"from_attributes": True}


class CrawlLogFilterParams(BaseModel):
    """Query parameters for filtering crawl logs."""

    board: str | None = None
    crawl_type: str | None = None
    status: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class CrawlTriggerRequest(BaseModel):
    """Request body for triggering a manual crawl."""

    board: str = Field(description="Board identifier: 'aqa' or 'ocr'")
    crawl_type: str = Field(
        default="incremental",
        description="Type of crawl: 'full' or 'incremental'",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"board": "aqa", "crawl_type": "incremental"},
                {"board": "ocr", "crawl_type": "full"},
            ]
        }
    }


class BoardHealthSummary(BaseModel):
    """Per-board crawl health summary."""

    board: str
    last_crawl_started_at: datetime | None
    last_crawl_completed_at: datetime | None
    last_crawl_status: str | None
    last_crawl_resources_discovered: int | None
    last_crawl_errors_count: int
    anomaly_detected: bool
    robots_txt_compliant: bool
    total_resources: int


class CrawlHealthResponse(BaseModel):
    """Response for GET /api/admin/crawl/health."""

    boards: list[BoardHealthSummary]
    total_resources: int
    generated_at: datetime


# ---------------------------------------------------------------------------
# Phase 15: Crawl progress schemas
# ---------------------------------------------------------------------------


class CrawlProgressStep(BaseModel):
    """Single phase progress record."""
    phase: str           # discovery | download | extraction | indexing
    status: str          # pending | running | completed | failed
    message: str
    detail: dict


class CrawlProgressSummary(BaseModel):
    """Aggregated summary across all crawl phases."""
    pdfs_found: int = 0
    pdfs_downloaded: int = 0
    pdfs_failed: int = 0
    questions_extracted: int = 0
    errors: list[str] = []


class CrawlProgressResponse(BaseModel):
    """Response for GET /api/admin/crawl/{crawl_id}/progress."""
    crawl_id: int
    board: str
    subject: str | None = None
    crawl_type: str
    status: str
    started_at: datetime
    elapsed_seconds: int
    steps: list[CrawlProgressStep]
    summary: CrawlProgressSummary


class SubjectSelection(BaseModel):
    """A single board/subject/level combination for targeted crawling."""
    board: str
    subject: str
    level: str


class CrawlTriggerRequestV2(BaseModel):
    """Extended crawl trigger request with subject-level selection."""
    board: str | None = None
    boards: list[str] | None = None
    subjects: list[SubjectSelection] | None = None
    crawl_type: str = "incremental"
