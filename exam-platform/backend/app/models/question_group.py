"""
models/question_group.py — QuestionGroup ORM model.

QuestionGroup links related questions together (multi-part sub-questions
or shared-stimulus questions sharing a common preamble/image).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import GroupType
from app.models.types import JSONField


class QuestionGroup(Base):
    """Groups related exam questions together.

    GroupType.MULTI_PART: Q2(a), Q2(b), Q2(c) — sub-parts of one question.
    GroupType.SHARED_STIMULUS: Multiple questions sharing one passage/diagram.

    The stimulus_text field holds the preamble text that precedes sub-parts
    (e.g., "The diagram below shows..." before parts a/b/c).
    stimulus_images is a JSON list of ImageAsset IDs linked to this group.
    """

    __tablename__ = "question_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    group_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=GroupType.MULTI_PART.value,
        index=True,
    )

    # Source resource
    source_resource_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("resources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Stimulus / preamble
    stimulus_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # JSON list of image asset IDs
    stimulus_image_ids: Mapped[Optional[Any]] = mapped_column(JSONField, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationship to questions in this group
    # (back-populated from Question.question_group_id)
    questions: Mapped[list] = relationship(
        "Question",
        foreign_keys="Question.question_group_id",
        primaryjoin="QuestionGroup.id == Question.question_group_id",
        backref="question_group",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<QuestionGroup id={self.id} type={self.group_type}>"
