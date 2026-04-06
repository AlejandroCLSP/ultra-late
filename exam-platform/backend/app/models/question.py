"""
models/question.py — Question, Equation, and ImageAsset ORM models.

Question represents a single extracted exam question with all its extracted
content: text stem, equations, images, tables, MCQ options, and mark scheme.

Equation and ImageAsset are associated entities linked to a Question.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import (
    EquationDisplayType,
    EquationFormat,
    ExtractionStatus,
    ExamBoard,
    ImageType,
    MarkSchemeStatus,
    QualificationLevel,
    QuestionType,
    Region,
    ReviewStatus,
    Session as ExamSession,
    Tier,
)
from app.models.types import JSONField


# ---------------------------------------------------------------------------
# Question model
# ---------------------------------------------------------------------------

class Question(Base):
    """A single exam question extracted from a past paper PDF.

    Relationships:
    - source_resource: the Resource (PDF) this question came from.
    - question_group: optional QuestionGroup (multi-part or shared-stimulus).
    - equations: list of Equation objects found in this question.
    - images: list of ImageAsset objects found in this question.
    """

    __tablename__ = "questions"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Source
    source_resource_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_group_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("question_groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Question identification
    question_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True, index=True)
    question_stem: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    question_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True, index=True)

    # Marks
    marks: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Inherited metadata — populated by assign_metadata() from parent Resource
    exam_board: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    subject: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    subject_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    qualification_level: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    session: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    tier: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    component: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # Mark scheme
    mark_scheme_content: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)
    mark_scheme_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=MarkSchemeStatus.NO_PAIR_FOUND.value,
    )

    # Classification tags
    topic_tags: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)
    spec_point_ids: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # MCQ options stored as JSON list of {label, text} dicts
    mcq_options: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # Tables extracted from this question stored as JSON
    tables: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # Answer space override (e.g. custom line count)
    answer_space_override: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # Content presence flags (Phase 6) — derived from extraction pipeline
    has_diagram: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_equation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_mark_scheme: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Extraction metadata
    extraction_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extraction_rule_version: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    is_pre_reform: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_flagged_for_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ReviewStatus.PENDING_REVIEW.value,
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

    # Relationships
    equations: Mapped[list[Equation]] = relationship(
        "Equation",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="Equation.position_index",
    )
    images: Mapped[list[ImageAsset]] = relationship(
        "ImageAsset",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="ImageAsset.position_index",
    )
    examiner_insights: Mapped[list["ExaminerInsight"]] = relationship(  # noqa: F821
        "ExaminerInsight",
        back_populates="question",
        cascade="all, delete-orphan",
        foreign_keys="ExaminerInsight.question_id",
    )

    def __repr__(self) -> str:
        return (
            f"<Question id={self.id} num={self.question_number!r} "
            f"marks={self.marks} type={self.question_type}>"
        )


# ---------------------------------------------------------------------------
# Equation model
# ---------------------------------------------------------------------------

class Equation(Base):
    """A mathematical equation extracted from a question."""

    __tablename__ = "equations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    question_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Format and content
    format: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=EquationFormat.LATEX.value,
    )
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=EquationDisplayType.INLINE.value,
    )

    # Positioning
    position_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Fallback image path (when LaTeX extraction failed)
    fallback_image_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Relationship
    question: Mapped[Question] = relationship("Question", back_populates="equations")

    def __repr__(self) -> str:
        return f"<Equation id={self.id} format={self.format} pos={self.position_index}>"


# ---------------------------------------------------------------------------
# ImageAsset model
# ---------------------------------------------------------------------------

class ImageAsset(Base):
    """An image extracted from a question."""

    __tablename__ = "image_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    question_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Classification and storage
    image_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=ImageType.OTHER.value,
    )
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    alt_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Dimensions
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Positioning
    position_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Relationship
    question: Mapped[Question] = relationship("Question", back_populates="images")

    def __repr__(self) -> str:
        return (
            f"<ImageAsset id={self.id} type={self.image_type} "
            f"pos={self.position_index}>"
        )
