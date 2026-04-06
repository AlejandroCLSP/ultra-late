"""
schemas/system.py — Pydantic response schemas for system status endpoint.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class ActiveCrawlInfo(BaseModel):
    """Brief info about a currently running crawl."""
    crawl_id: int
    board: str
    status: str


class SystemStatusResponse(BaseModel):
    """Response schema for GET /api/system/status."""
    is_first_run: bool
    has_admin_user: bool
    has_real_resources: bool
    total_users: int
    total_resources: int
    fixture_resource_count: int
    real_resource_count: int
    total_questions: int
    reviewed_question_count: int
    paper_count: int
    distinct_subjects: int
    active_crawl: Optional[ActiveCrawlInfo] = None
