"""
models/collection.py — Collection ORM model.

A Collection is a named, user-owned set of question IDs that a teacher
can curate for later use (e.g. for a particular topic or class).

Sharing is explicitly DEFERRED — the ``is_shared`` and ``shared_with``
fields are reserved for a future phase and are not active yet.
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
from app.models.types import JSONList


# ---------------------------------------------------------------------------
# Collection
# ---------------------------------------------------------------------------

class Collection(Base):
    """A named, user-owned collection of question IDs.

    Teachers use collections to group questions for later paper building or
    sharing with students.

    Sharing notes:
        ``is_shared`` and ``shared_with`` are DEFERRED fields.
        They are defined in the schema and persisted to the database so that
        the Phase 12 sharing implementation does not require a migration.
        They must NOT be exposed via the public API until Phase 12 is
        implemented.  The fields are marked with comments below.
    """

    __tablename__ = "collection"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Display name for the collection
    name: Mapped[str] = mapped_column(String(300), nullable=False)

    # Optional description shown to the owner
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Owner of this collection
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )

    # Ordered list of question IDs in this collection
    question_ids: Mapped[list] = mapped_column(JSONList, default=list, nullable=False)

    # DEFERRED: sharing not implemented — fields reserved for future use (Phase 12)
    is_shared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # DEFERRED: sharing not implemented — fields reserved for future use (Phase 12)
    # Stores a list of user IDs or role strings that have read access
    shared_with: Mapped[list] = mapped_column(JSONList, default=list, nullable=False)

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
    owner: Mapped[Optional[Any]] = relationship(
        "User", foreign_keys=[user_id], lazy="select"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Collection id={self.id} name={self.name!r} "
            f"owner={self.user_id} questions={len(self.question_ids)}>"
        )
