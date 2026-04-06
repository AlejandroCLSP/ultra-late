"""
models/examiner_insight.py — ExaminerInsight ORM model.

ExaminerInsight records a single extracted comment from an examiner report,
linked to a specific Question.  All insights enter PendingReview status on
creation and must be approved by an admin before being visible to teachers.

Teacher visibility:  only AdminApproved insights are served to teachers.
Students never see examiner insights.

Fallback:  when a free-text examiner report cannot be per-question parsed
(confidence < 0.4), the full document is stored as a ReferenceSupplement.
The ExaminerInsight table is NOT populated in that case.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import InsightType, ReviewStatus


class ExaminerInsight(Base):
    """A single insight extracted from an examiner report.

    Linked to a Question record via question_id, and to the source
    Resource (the examiner report PDF) via source_resource_id.

    Fields:
        id:                  Primary key.
        question_id:         FK to questions.id — the question this insight relates to.
        source_resource_id:  FK to resources.id — the examiner report PDF.
        insight_text:        The extracted comment text.
        insight_type:        Classification (CommonError, Misconception, etc.).
        review_status:       Admin review state (default PendingReview).
        created_at:          UTC timestamp when the record was created.
    """

    __tablename__ = "examiner_insights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Question this insight is about (required)
    question_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Source examiner report resource
    source_resource_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("resources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Content
    insight_text: Mapped[str] = mapped_column(Text, nullable=False)

    # Classification
    insight_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=InsightType.OTHER.value,
    )

    # Admin review state — always starts as PendingReview
    review_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ReviewStatus.PENDING_REVIEW.value,
    )

    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    question: Mapped["Question"] = relationship(  # noqa: F821
        "Question",
        back_populates="examiner_insights",
        foreign_keys=[question_id],
    )

    def __repr__(self) -> str:
        return (
            f"<ExaminerInsight id={self.id} q={self.question_id} "
            f"type={self.insight_type} status={self.review_status}>"
        )
