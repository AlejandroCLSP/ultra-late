"""
models/resource.py — Resource and ResourceGroup ORM models.

Resource represents a single PDF document (past paper, mark scheme, etc.)
discovered and stored by the crawler.

ResourceGroup links related documents together (e.g., the question paper +
mark scheme + examiner report for the same component/year/session).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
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
from app.models.types import JSONList


# ---------------------------------------------------------------------------
# ResourceGroup model
# ---------------------------------------------------------------------------

class ResourceGroup(Base):
    """Groups related PDF documents for the same exam component.

    For example: AQA Chemistry Paper 1, June 2023 would group:
    - The question paper
    - The mark scheme
    - The examiner report (if available)

    Groups are identified by (board, subject, year, component).
    """

    __tablename__ = "resource_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    board: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    component: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationship — one group has many resources
    resources: Mapped[list[Resource]] = relationship(
        "Resource",
        back_populates="resource_group",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<ResourceGroup id={self.id} board={self.board} "
            f"subject={self.subject!r} year={self.year}>"
        )


# ---------------------------------------------------------------------------
# Resource model
# ---------------------------------------------------------------------------

class Resource(Base):
    """A single PDF document (past paper, mark scheme, examiner report, etc.)
    discovered by the crawler and stored locally.

    Field design decisions:
    - alternate_urls: stored as JSON list — tracks URL migrations over time
    - file_hash_history: JSON list of {hash, detected_at} dicts — tracks
      content changes at the same URL
    - metadata_confidence: 0.0–1.0 confidence score produced by the metadata
      extraction service; values below METADATA_CONFIDENCE_THRESHOLD are
      flagged for manual review
    - extraction_status: lifecycle state of the question extraction pipeline
    """

    __tablename__ = "resources"

    # Primary key
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Basic identification
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)

    # Exam metadata
    exam_board: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    subject: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    subject_code: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    qualification_level: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    session: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    tier: Mapped[str | None] = mapped_column(String(20), nullable=True)
    component: Mapped[str | None] = mapped_column(String(100), nullable=True)
    document_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    region: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_pre_reform: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Fixture flag — test/seed data hidden from public catalogue by default
    is_fixture: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text('0')
    )

    # URL and storage
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)
    alternate_urls: Mapped[list] = mapped_column(JSONList, nullable=False, default=list)
    local_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    segment: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=Segment.PUBLIC.value,
    )

    # Deduplication
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    file_hash_history: Mapped[list] = mapped_column(JSONList, nullable=False, default=list)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Status
    availability_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=AvailabilityStatus.AVAILABLE.value,
    )
    extraction_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=ExtractionStatus.PENDING.value,
    )

    # Confidence
    metadata_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Timestamps
    first_discovered: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    last_verified: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Foreign key to ResourceGroup
    resource_group_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("resource_groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Relationship to ResourceGroup
    resource_group: Mapped[ResourceGroup | None] = relationship(
        "ResourceGroup",
        back_populates="resources",
    )

    def __repr__(self) -> str:
        return (
            f"<Resource id={self.id} board={self.exam_board} "
            f"type={self.document_type} url={self.source_url!r}>"
        )
