"""
schemas/examiner_insight.py — Pydantic schemas for ExaminerInsight API.

Schemas:
  ExaminerInsightResponse    — Full insight record response
  ExaminerInsightEditRequest — Admin update request (text + type)
  ExaminerInsightListItem    — Compact listing for review queue
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ExaminerInsightResponse(BaseModel):
    """Full ExaminerInsight response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    source_resource_id: Optional[int] = None
    insight_text: str
    insight_type: str
    review_status: str
    created_at: datetime


class ExaminerInsightListItem(BaseModel):
    """Compact schema for listing insights in the review queue."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    insight_type: str
    review_status: str
    insight_text_preview: Optional[str] = None

    @classmethod
    def from_insight(cls, insight) -> "ExaminerInsightListItem":
        """Create from an ExaminerInsight ORM object with truncated text."""
        preview = insight.insight_text[:120] if insight.insight_text else None
        return cls(
            id=insight.id,
            question_id=insight.question_id,
            insight_type=insight.insight_type,
            review_status=insight.review_status,
            insight_text_preview=preview,
        )


class ExaminerInsightEditRequest(BaseModel):
    """Admin edit request — update text and/or type of an insight."""

    insight_text: Optional[str] = None
    insight_type: Optional[str] = None
