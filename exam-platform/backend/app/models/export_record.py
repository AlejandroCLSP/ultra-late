"""
models/export_record.py — ExportRecord ORM model.

Phase 8: Records each export operation for audit and re-download support.

ExportRecord
  - Links an export to a PaperBuild and the user who triggered it
  - Stores the list of formats generated (JSON list)
  - Stores file paths for all generated files (JSON dict: format -> path)
  - Used by the zip packer and download endpoints
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import JSONField


# ---------------------------------------------------------------------------
# ExportRecord model
# ---------------------------------------------------------------------------

class ExportRecord(Base):
    """Records a single export operation for a paper build.

    Created by the export API endpoint (POST /api/builder/papers/{id}/export)
    on every successful export. Used for:
      - Audit trail (who exported what, when)
      - Re-download links (ExportFileResult.download_url)
      - ZIP packing (all formats for one export operation)

    File paths stored as JSON dict: { "pdf_print": "/path/to/file.pdf", ... }
    Formats generated stored as JSON list: ["pdf_print", "docx", "json"]
    """

    __tablename__ = "export_record"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # The paper that was exported
    paper_build_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("paper_build.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The user who triggered the export
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # List of format strings generated (e.g. ["pdf_print", "docx"])
    formats_generated: Mapped[Any] = mapped_column(JSONField, nullable=False, default=list)

    # Dict: format string -> absolute file path on disk
    # e.g. {"pdf_print": "/exam-platform-data/exports/1/42/Paper_20260404.pdf"}
    file_paths: Mapped[Any] = mapped_column(JSONField, nullable=True, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ExportRecord id={self.id} paper_build_id={self.paper_build_id} "
            f"user_id={self.user_id} formats={self.formats_generated}>"
        )
