"""
models/specification.py — SpecificationPoint ORM model.

SpecificationPoint represents a single numbered item from an official exam
board curriculum specification document (e.g. OCR Economics A-Level point
"4.1.1 — Understand how markets allocate resources").

Key design decisions:
- Codes follow board-specific formats: OCR uses "4.1.1" / "4.1.1a",
  AQA uses "3.1.1" / "3.1.2a".
- parent_code stores the code of the immediate parent (e.g. "4.1" for "4.1.1"),
  enabling hierarchical tree construction without a self-referential FK
  (avoids circular dependency issues in SQLite and simplifies seed loading).
- spec_version separates pre-reform (pre-2017) from post-reform specifications
  so legacy questions are never incorrectly mapped to current spec points.
- Composite index on (exam_board, subject, qualification_level, spec_version)
  supports the most common query pattern used by the spec mapper.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models import ExamBoard, QualificationLevel, SpecVersion


class SpecificationPoint(Base):
    """A single point from an official exam board curriculum specification.

    Hierarchical:  parent_code references code of the immediate parent
    (None for top-level sections).  Sub-points with letter suffixes (e.g.
    '4.3.2a') have parent_code='4.3.2'.

    Version-tracked:  spec_version distinguishes PreReform2017 / Current so
    the spec mapper can restrict candidate matches by question.is_pre_reform.
    """

    __tablename__ = "specification_points"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Board, subject, level — the three axes that scope a specification
    exam_board: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
        comment="ExamBoard enum value, e.g. 'OCR', 'AQA'",
    )
    subject: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
        comment="Human-readable subject name, e.g. 'Economics', 'Mathematics'",
    )
    qualification_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
        comment="QualificationLevel enum value, e.g. 'GCSE', 'A_LEVEL'",
    )

    # Spec point identification
    code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="Board-specific code, e.g. '4.1.1', '4.3.2a', 'N1'",
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Full description text of the specification point",
    )

    # Version tracking
    spec_version: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=SpecVersion.CURRENT.value,
        index=True,
        comment="SpecVersion enum value: PreReform2017 | PostReform2017 | Current",
    )

    # Hierarchy — stores parent's code string rather than FK to avoid
    # ordering constraints during seed loading
    parent_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        index=True,
        comment="Code of the immediate parent spec point; None for top-level sections",
    )

    # Lifecycle
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        comment="False for deprecated/withdrawn spec points",
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Composite index for the most common query pattern in spec_mapper.py:
    # "find all spec points for board X, subject Y, level Z, version V"
    __table_args__ = (
        Index(
            "ix_specpoint_board_subject_level_version",
            "exam_board",
            "subject",
            "qualification_level",
            "spec_version",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<SpecificationPoint id={self.id} board={self.exam_board!r} "
            f"code={self.code!r} version={self.spec_version!r} "
            f"active={self.is_active}>"
        )
