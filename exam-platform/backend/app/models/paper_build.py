"""
models/paper_build.py — PaperBuild, PaperSection, PaperQuestion, PaperVersion ORM models.

PaperBuild    — a custom exam paper being assembled by a teacher
PaperSection  — a named section within a paper (e.g. Section A, Section B)
PaperQuestion — a question placed within a section, with ordering and overrides
PaperVersion  — a snapshot of a paper at a point in time (version history)

Phase 7: These models support the three-panel paper builder UI.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import (
    ExamBoard,
    PaperStatus,
    QualificationLevel,
    Tier,
)
from app.models.types import JSONField
# Ensure reference_documents table is registered in metadata before PaperBuild FK resolves
import app.models.reference_document  # noqa: F401


# ---------------------------------------------------------------------------
# PaperBuild
# ---------------------------------------------------------------------------

class PaperBuild(Base):
    """A custom exam paper assembled by a teacher.

    A paper has a title, configuration metadata (subject, board, level, tier),
    and is composed of one or more PaperSection records, each containing
    PaperQuestion records.

    The ``status`` field drives the lifecycle:
      Draft   — actively being edited; visible only to the owner
      Final   — locked for export; can still be duplicated
      Archived — hidden from default views; kept for record

    ``current_version_id`` points to the most recent PaperVersion snapshot
    (updated each time the user manually saves a version).
    """

    __tablename__ = "paper_build"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Displayed title on the exam paper cover page
    title: Mapped[str] = mapped_column(String(500), nullable=False)

    # Subject label (free text, e.g. "Mathematics", "Biology")
    subject: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Board attribution shown on the cover page (not necessarily the crawled board)
    board_attribution: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Qualification level for filtering / cover page display
    qualification_level: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )

    # Tier (Foundation/Higher/Core/Extended) or None for untired subjects
    tier: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # When True, the paper has both Foundation and Higher tier questions;
    # tier_assignment on each PaperQuestion determines the target tier.
    tiered_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Date to print on the cover page (YYYY-MM-DD string, stored as text)
    date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # Duration in minutes (auto-estimated at 1 mark/minute; overridable)
    duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Instructions text for the front cover
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Total marks — kept as a stored value for fast retrieval;
    # recomputed by builder_service.compute_total_marks()
    total_marks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Paper lifecycle status
    status: Mapped[str] = mapped_column(
        String(20), default=PaperStatus.DRAFT.value, nullable=False
    )

    # Optional watermark text (e.g. "DRAFT", "PRACTICE ONLY")
    watermark_text: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Cover page configuration (JSON dict: logo_url, school_name, exam_date, etc.)
    cover_page_config: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # FK to a ReferenceDocument (formula sheet / data booklet) appended as appendix
    reference_supplement_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("reference_documents.id", ondelete="SET NULL"), nullable=True
    )

    # Owner user
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # FK to the most recent PaperVersion snapshot
    # (nullable: None until first version saved)
    current_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    sections: Mapped[list["PaperSection"]] = relationship(
        "PaperSection",
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PaperSection.order_index",
    )
    versions: Mapped[list["PaperVersion"]] = relationship(
        "PaperVersion",
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PaperVersion.version_number",
    )
    creator: Mapped[Optional[Any]] = relationship(
        "User", foreign_keys=[created_by], lazy="select"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<PaperBuild id={self.id} title={self.title!r} "
            f"status={self.status} marks={self.total_marks}>"
        )


# ---------------------------------------------------------------------------
# PaperSection
# ---------------------------------------------------------------------------

class PaperSection(Base):
    """A named section within a PaperBuild (e.g. 'Section A — Multiple Choice').

    Sections are ordered by ``order_index``.  Question numbering is sequential
    across sections (not reset per section).
    """

    __tablename__ = "paper_section"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    paper_build_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("paper_build.id", ondelete="CASCADE"), nullable=False
    )

    # Section label, e.g. "Section A", "Section B — Essay Questions"
    title: Mapped[str] = mapped_column(String(300), nullable=False, default="Section A")

    # Optional per-section instructions shown below the section header
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Optional descriptor for question type in this section, e.g. "All questions are MCQ"
    question_type_descriptor: Mapped[Optional[str]] = mapped_column(
        String(300), nullable=True
    )

    # Position of this section within the paper (0-indexed)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Section total marks — computed field; recomputed when questions are added/removed
    marks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    paper: Mapped["PaperBuild"] = relationship("PaperBuild", back_populates="sections")
    questions: Mapped[list["PaperQuestion"]] = relationship(
        "PaperQuestion",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="PaperQuestion.order_index",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<PaperSection id={self.id} title={self.title!r} "
            f"order={self.order_index} marks={self.marks}>"
        )


# ---------------------------------------------------------------------------
# PaperQuestion
# ---------------------------------------------------------------------------

class PaperQuestion(Base):
    """A question placed within a PaperSection.

    ``question_id`` references the canonical Question record from the
    extraction pipeline.  ``order_index`` controls display order within
    the section.  ``custom_marks`` overrides the question's default marks
    for this paper only.

    For tiered papers, ``tier_assignment`` indicates whether the question
    is targeted at Foundation, Higher, or Shared (shown in both tiers).
    """

    __tablename__ = "paper_question"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    paper_section_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("paper_section.id", ondelete="CASCADE"), nullable=False
    )

    # The canonical question from the question bank
    question_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )

    # Display order within the section (0-indexed)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Override for the answer space (JSON dict: type, lines, etc.)
    # None means use the auto-calibrated default from AnswerSpace constants
    answer_space_override: Mapped[Optional[Any]] = mapped_column(
        JSONField, nullable=True
    )

    # For tiered papers: which tier this question belongs to
    # Values: "Foundation", "Higher", "Shared" (or None for non-tiered papers)
    tier_assignment: Mapped[Optional[str]] = mapped_column(
        String(20), nullable=True
    )

    # Mark override for this paper only (None = use question.marks)
    custom_marks: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Relationships
    section: Mapped["PaperSection"] = relationship(
        "PaperSection", back_populates="questions"
    )
    question: Mapped[Any] = relationship("Question", foreign_keys=[question_id], lazy="joined")

    @property
    def question_text(self) -> Optional[str]:
        return getattr(self.question, "question_text", None) if self.question else None

    @property
    def question_type(self) -> Optional[str]:
        qt = getattr(self.question, "question_type", None) if self.question else None
        return qt.value if hasattr(qt, "value") else qt

    @property
    def marks(self) -> Optional[int]:
        return getattr(self.question, "marks", None) if self.question else None

    @property
    def exam_board(self) -> Optional[str]:
        eb = getattr(self.question, "exam_board", None) if self.question else None
        return eb.value if hasattr(eb, "value") else eb

    @property
    def subject(self) -> Optional[str]:
        return getattr(self.question, "subject", None) if self.question else None

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<PaperQuestion id={self.id} question_id={self.question_id} "
            f"order={self.order_index}>"
        )


# ---------------------------------------------------------------------------
# PaperVersion
# ---------------------------------------------------------------------------

class PaperVersion(Base):
    """A point-in-time snapshot of a PaperBuild.

    Snapshots are stored as JSON so the full paper state can be reconstructed
    without relying on current PaperQuestion/PaperSection records.  This
    allows version comparison and rollback.
    """

    __tablename__ = "paper_version"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    paper_build_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("paper_build.id", ondelete="CASCADE"), nullable=False
    )

    # Sequential version number within this paper (1, 2, 3, ...)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Human-readable label (e.g. "Before adding calculus section")
    version_label: Mapped[Optional[str]] = mapped_column(
        String(300), nullable=True
    )

    # Full JSON snapshot of the paper at this version
    snapshot: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # User who saved this version
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    paper: Mapped["PaperBuild"] = relationship(
        "PaperBuild", back_populates="versions"
    )
    creator: Mapped[Optional[Any]] = relationship(
        "User", foreign_keys=[created_by], lazy="select"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<PaperVersion id={self.id} paper_id={self.paper_build_id} "
            f"v={self.version_number} label={self.version_label!r}>"
        )
