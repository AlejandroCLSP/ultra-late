"""
services/paper_builder/usage_tracker.py — Question usage tracking.

Records when a question is used in a paper export.  Usage records are stored
in the ``question_usage_records`` table so that the "not used in N months"
filter can exclude recently-used questions from the question browser.

QuestionUsageRecord fields:
  question_id   — FK to Question
  paper_build_id — FK to PaperBuild
  user_id        — FK to User (the teacher who exported)
  used_at        — timestamp of the export event
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import Column, DateTime, ForeignKey, Integer, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database import Base

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# ORM Model
# ---------------------------------------------------------------------------

class QuestionUsageRecord(Base):
    """Records a question being used in an exported paper.

    Phase 12 addition: student_profile_id links the record to a specific
    StudentProfile so per-student usage tracking is possible.
    """

    __tablename__ = "question_usage_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    question_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    paper_build_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("paper_build.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Phase 12: optional link to a StudentProfile for per-student tracking
    student_profile_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("student_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<QuestionUsageRecord id={self.id} q={self.question_id} "
            f"paper={self.paper_build_id} user={self.user_id} "
            f"student={self.student_profile_id}>"
        )


# ---------------------------------------------------------------------------
# Service functions
# ---------------------------------------------------------------------------

def record_usage(
    db: Session,
    paper_id: int,
    user_id: Optional[int] = None,
    student_profile_id: Optional[int] = None,
) -> list[QuestionUsageRecord]:
    """Record usage for all questions in a paper (called on export).

    Creates one QuestionUsageRecord per question currently on the paper.
    If student_profile_id is provided, each record is linked to that student.

    Args:
        db: Database session.
        paper_id: PaperBuild ID.
        user_id: Optional user (teacher) ID.
        student_profile_id: Optional StudentProfile ID for per-student tracking.

    Returns:
        List of created QuestionUsageRecord objects.
    """
    from app.models.paper_build import PaperQuestion, PaperSection

    pqs = db.execute(
        select(PaperQuestion)
        .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
        .where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()

    records = []
    for pq in pqs:
        record = QuestionUsageRecord(
            question_id=pq.question_id,
            paper_build_id=paper_id,
            user_id=user_id,
            student_profile_id=student_profile_id,
        )
        db.add(record)
        records.append(record)

    if records:
        db.commit()
        for r in records:
            db.refresh(r)
        logger.info(
            "Recorded usage for %d questions in paper %d (user %s, student %s)",
            len(records), paper_id, user_id, student_profile_id,
        )

    return records


def get_usage_by_user(
    db: Session,
    user_id: int,
    months: int = 12,
) -> list[QuestionUsageRecord]:
    """Return all usage records for a user within the last N months."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=months * 30)
    records = db.execute(
        select(QuestionUsageRecord)
        .where(QuestionUsageRecord.user_id == user_id)
        .where(QuestionUsageRecord.used_at >= cutoff)
        .order_by(QuestionUsageRecord.used_at.desc())
    ).scalars().all()
    return list(records)


def get_question_ids_used_recently(
    db: Session,
    user_id: int,
    months: int,
) -> set[int]:
    """Return set of question IDs used by the given user in the last N months."""
    records = get_usage_by_user(db, user_id, months)
    return {r.question_id for r in records}


def get_question_ids_used_with_student(
    db: Session,
    student_profile_id: int,
    months: int,
) -> set[int]:
    """Return set of question IDs used with a specific student in the last N months.

    Args:
        db: Database session.
        student_profile_id: The StudentProfile to filter by.
        months: Lookback window in months.

    Returns:
        Set of question IDs used with this student within the window.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=months * 30)
    records = db.execute(
        select(QuestionUsageRecord)
        .where(QuestionUsageRecord.student_profile_id == student_profile_id)
        .where(QuestionUsageRecord.used_at >= cutoff)
    ).scalars().all()
    return {r.question_id for r in records}
