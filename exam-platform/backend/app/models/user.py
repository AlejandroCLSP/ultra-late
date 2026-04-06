"""
models/user.py — User, UserPreference, and StudentProfile ORM models.

User      — platform account with role-based access control
UserPreference — per-user settings and favourites (JSON-stored lists)
StudentProfile — student records managed by a teacher user

Phase 6: These models support authentication, RBAC, and favourites.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import UserRole
from app.models.types import JSONField


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class User(Base):
    """Platform user account.

    Roles (ascending privilege):
      Student          — read-only access to public catalogue + question browser
      Teacher          — paper builder access; can add private-corpus questions
      ElevatedTeacher  — Teacher + access to login-gated private corpus
      Administrator    — full access including admin panel and content moderation
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(150), nullable=False, unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=UserRole.STUDENT.value,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    preference: Mapped[Optional["UserPreference"]] = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    student_profiles: Mapped[list["StudentProfile"]] = relationship(
        "StudentProfile",
        back_populates="tutor",
        cascade="all, delete-orphan",
    )
    sessions: Mapped[list["UserSession"]] = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role!r}>"


# ---------------------------------------------------------------------------
# UserPreference
# ---------------------------------------------------------------------------

class UserPreference(Base):
    """Per-user preferences and favourites.

    favourite_question_ids — list of Question.id values starred by this user
    favourite_resource_ids — list of Resource.id values starred by this user
    preferred_boards       — list of ExamBoard string values (user's filter defaults)
    preferred_subjects     — list of subject names (user's filter defaults)
    """

    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    favourite_question_ids: Mapped[list[int]] = mapped_column(
        JSONField, nullable=False, default=list
    )
    favourite_resource_ids: Mapped[list[int]] = mapped_column(
        JSONField, nullable=False, default=list
    )
    preferred_boards: Mapped[list[str]] = mapped_column(
        JSONField, nullable=False, default=list
    )
    preferred_subjects: Mapped[list[str]] = mapped_column(
        JSONField, nullable=False, default=list
    )

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="preference")

    def __repr__(self) -> str:
        return (
            f"<UserPreference user_id={self.user_id} "
            f"fav_questions={len(self.favourite_question_ids or [])}>"
        )


# ---------------------------------------------------------------------------
# StudentProfile
# ---------------------------------------------------------------------------

class StudentProfile(Base):
    """A student record managed by a teacher user.

    Allows teachers to track which papers/questions have been used with
    specific students. Full student management is deferred to Phase 12.
    """

    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="The teacher/tutor who owns this student record",
    )
    student_name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationship
    tutor: Mapped["User"] = relationship("User", back_populates="student_profiles")

    def __repr__(self) -> str:
        return f"<StudentProfile id={self.id} name={self.student_name!r} tutor_id={self.user_id}>"


# ---------------------------------------------------------------------------
# UserSession
# ---------------------------------------------------------------------------

class UserSession(Base):
    """Server-side session token for authentication.

    Tokens are stored server-side so they can be invalidated on logout.
    Phase 6: simple opaque token. Phase 14 may migrate to JWT.
    """

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationship
    user: Mapped["User"] = relationship("User", back_populates="sessions")

    def __repr__(self) -> str:
        return f"<UserSession user_id={self.user_id} active={self.is_active}>"
