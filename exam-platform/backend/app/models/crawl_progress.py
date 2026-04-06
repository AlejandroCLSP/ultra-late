"""
models/crawl_progress.py — CrawlProgress ORM model.

Tracks the per-phase progress of a crawl run. One row per phase
(discovery, download, extraction, indexing) per crawl.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base


class CrawlProgress(Base):
    """Per-phase progress record for a single crawl run.

    Phases: discovery | download | extraction | indexing
    Statuses: pending | running | completed | failed
    """

    __tablename__ = "crawl_progress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crawl_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("crawl_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    phase: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detail_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<CrawlProgress crawl_id={self.crawl_id} "
            f"phase={self.phase!r} status={self.status!r}>"
        )
