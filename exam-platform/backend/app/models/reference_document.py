"""
models/reference_document.py — ReferenceDocument and FormulaLibraryEntry ORM models.

ReferenceDocument represents a classified reference supplement PDF
(formula sheet, data booklet, periodic table, etc.).

FormulaLibraryEntry represents a single formula extracted from a
ReferenceDocument and tagged with subject/topic metadata.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text  # noqa: F401
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ReferenceDocument(Base):
    """A reference supplement PDF (formula sheet, data booklet, etc.)

    Linked to the Resource that was classified as a ReferenceSupplement.
    """

    __tablename__ = "reference_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Link to source PDF resource
    resource_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("resources.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Classification
    document_subtype: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    board: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)

    # Admin verification
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Examiner report fallback — True when a free-text examiner report could not
    # be per-question parsed (confidence < 0.4) and the full document is stored here.
    fallback_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Full text stored when fallback_used=True
    full_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationship to extracted formulas
    formula_entries: Mapped[list[FormulaLibraryEntry]] = relationship(
        "FormulaLibraryEntry",
        back_populates="reference_document",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<ReferenceDocument id={self.id} subtype={self.document_subtype!r} "
            f"subject={self.subject!r} board={self.board!r}>"
        )


class FormulaLibraryEntry(Base):
    """A single formula extracted from a formula sheet or data booklet.

    Each entry is tagged with subject, topic, and board for later retrieval
    and display in the formula library feature.
    """

    __tablename__ = "formula_library_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Source reference document
    reference_document_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("reference_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Formula content
    formula_latex: Mapped[str] = mapped_column(Text, nullable=False)
    formula_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Classification metadata
    subject: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    topic: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    board: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)

    # Admin verification
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationship
    reference_document: Mapped[ReferenceDocument] = relationship(
        "ReferenceDocument",
        back_populates="formula_entries",
    )

    def __repr__(self) -> str:
        preview = self.formula_latex[:40] if self.formula_latex else ""
        return (
            f"<FormulaLibraryEntry id={self.id} subject={self.subject!r} "
            f"topic={self.topic!r} formula={preview!r}>"
        )
