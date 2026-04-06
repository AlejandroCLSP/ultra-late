"""
models/system_config.py — SystemConfig ORM model.

Stores key-value configuration settings for the platform.
Used by the setup wizard and admin panel for persistent settings.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base


class SystemConfig(Base):
    """Platform configuration key-value store.

    Keys:
      show_fixtures_in_catalogue — "true"/"false"
      crawl_subjects             — JSON array of selected subjects
      onboarding_completed       — "true"/"false"
      platform_name              — display name for the platform
    """

    __tablename__ = "system_config"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        return f"<SystemConfig key={self.key!r} value={self.value!r}>"
