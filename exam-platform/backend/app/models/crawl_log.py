"""
models/crawl_log.py — CrawlLog ORM model.

Records a single crawl run — either a full re-crawl of all known URLs
or an incremental crawl that only checks for new/changed resources.

One CrawlLog is created per board per crawl invocation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.types import JSONField as JSONDict


# ---------------------------------------------------------------------------
# CrawlType enum values (stored as strings to keep SQLite simple)
# ---------------------------------------------------------------------------

CRAWL_TYPE_FULL = "Full"
CRAWL_TYPE_INCREMENTAL = "Incremental"

CRAWL_STATUS_RUNNING = "Running"
CRAWL_STATUS_COMPLETED = "Completed"
CRAWL_STATUS_FAILED = "Failed"
CRAWL_STATUS_PARTIAL = "Partial"  # Completed with some errors


# ---------------------------------------------------------------------------
# CrawlLog model
# ---------------------------------------------------------------------------

class CrawlLog(Base):
    """Audit record for a single crawl execution.

    Fields:
    - board: Which exam board was crawled (e.g., "AQA", "OCR")
    - crawl_type: "Full" (re-crawl all known URLs) or "Incremental" (new/changed only)
    - started_at: UTC timestamp when the crawl began
    - completed_at: UTC timestamp when the crawl ended (NULL if still running)
    - status: Running / Completed / Failed / Partial
    - duration_seconds: Wall-clock time of the crawl
    - resources_discovered: Total PDF URLs found during discovery
    - resources_downloaded: PDFs successfully downloaded
    - resources_updated: Existing records updated (content change detected)
    - resources_failed: Downloads that failed (HTTP error, hash mismatch, etc.)
    - errors: JSON list of {url, error_type, message} for failed resources
    - anomalies_detected: JSON list of anomaly descriptions flagged during crawl
      (e.g., >20% deviation in resource count, unexpected URL pattern change)
    """

    __tablename__ = "crawl_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Board and type
    board: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    crawl_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=CRAWL_TYPE_FULL,
    )

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=CRAWL_STATUS_RUNNING,
    )

    # Counters
    resources_discovered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resources_downloaded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resources_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    resources_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Structured data (JSON)
    errors: Mapped[Any] = mapped_column(JSONDict, nullable=True)
    anomalies_detected: Mapped[Any] = mapped_column(JSONDict, nullable=True)

    def __repr__(self) -> str:
        return (
            f"<CrawlLog id={self.id} board={self.board} "
            f"type={self.crawl_type} status={self.status} "
            f"started={self.started_at}>"
        )

    def mark_complete(
        self,
        status: str = CRAWL_STATUS_COMPLETED,
        errors: list | None = None,
        anomalies: list | None = None,
    ) -> None:
        """Convenience method to finalise a crawl log entry."""
        self.completed_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_seconds = (
                self.completed_at - self.started_at
            ).total_seconds()
        self.status = status
        if errors is not None:
            self.errors = errors
        if anomalies is not None:
            self.anomalies_detected = anomalies
