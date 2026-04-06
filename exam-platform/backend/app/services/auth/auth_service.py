"""
app/services/auth/auth_service.py — Authentication service.

Functions:
  register_user  — create a new user with bcrypt-hashed password
  login          — verify credentials and return a session token
  validate_session — look up a token and return the associated User (or None)
  logout         — mark a session token as inactive

Session tokens are opaque 64-character hex strings (32 random bytes) stored
in the user_sessions table. This is simple and auditable; Phase 14 may
migrate to short-lived JWTs while keeping this as the refresh mechanism.

Error handling:
  - ValueError raised for invalid credentials, duplicate users, inactive accounts.
  - All errors have user-friendly messages safe to surface in API responses.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import UserRole
from app.models.user import User, UserPreference, UserSession

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------


def register_user(
    username: str,
    email: str,
    password: str,
    role: UserRole,
    db: Session,
) -> User:
    """Create a new platform user account.

    If this is the very first user on the platform (user_count == 0),
    the role is automatically overridden to Administrator regardless of
    what was requested. The returned User will have a ``was_auto_promoted``
    attribute set to True in that case.

    Args:
        username: Unique display name (max 150 chars).
        email:    Unique email address.
        password: Plaintext password — stored only as bcrypt hash.
        role:     UserRole enum value.
        db:       Active SQLAlchemy session.

    Returns:
        The newly created User ORM object (flushed and committed).
        The object has a transient `was_auto_promoted` boolean attribute.

    Raises:
        ValueError: If username or email already exists.
    """
    # Check for existing username / email before attempting INSERT so we can
    # return a clean error rather than letting IntegrityError bubble up.
    if db.query(User).filter_by(username=username).first():
        raise ValueError(f"Username '{username}' is already taken.")
    if db.query(User).filter_by(email=email).first():
        raise ValueError(f"An account with email '{email}' already exists.")

    # Auto-promote first user to Administrator
    user_count = db.query(User).count()
    was_auto_promoted = False
    if user_count == 0:
        role = UserRole.ADMINISTRATOR
        was_auto_promoted = True
        logger.info(
            "First user registration — auto-promoting '%s' to Administrator", username
        )

    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    user = User(
        username=username,
        email=email,
        password_hash=password_hash,
        role=role.value,
    )
    db.add(user)
    db.flush()  # get user.id before creating preference

    # Auto-create UserPreference so it always exists
    pref = UserPreference(user_id=user.id)
    db.add(pref)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        msg = str(exc).lower()
        if "username" in msg:
            raise ValueError(f"Username '{username}' is already taken.") from exc
        if "email" in msg:
            raise ValueError(f"An account with email '{email}' already exists.") from exc
        raise ValueError(f"Registration failed: {exc}") from exc

    db.refresh(user)
    logger.info("Registered user id=%s username=%r role=%s", user.id, username, role.value)
    # Attach transient attribute for caller to detect auto-promotion
    user.was_auto_promoted = was_auto_promoted  # type: ignore[attr-defined]
    return user


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


def login(username: str, password: str, db: Session) -> str:
    """Verify credentials and return a session token.

    Args:
        username: The user's username.
        password: The plaintext password to verify.
        db:       Active SQLAlchemy session.

    Returns:
        A 64-character hex session token string.

    Raises:
        ValueError: For invalid credentials or inactive account.
    """
    user = db.query(User).filter_by(username=username).first()
    if user is None:
        # Avoid leaking whether username exists — generic message
        raise ValueError("Invalid credentials. Please check your username and password.")

    if not user.is_active:
        raise ValueError("This account has been deactivated. Please contact an administrator.")

    if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        raise ValueError("Invalid credentials. Please check your username and password.")

    # Generate a secure, unique token
    token = secrets.token_hex(32)  # 64 hex chars

    session = UserSession(
        user_id=user.id,
        token=token,
        expires_at=datetime.utcnow() + timedelta(days=30),
    )
    db.add(session)
    db.commit()

    logger.info("Login successful for user id=%s username=%r", user.id, username)
    return token


# ---------------------------------------------------------------------------
# Validate session
# ---------------------------------------------------------------------------


def validate_session(token: str, db: Session) -> Optional[User]:
    """Look up a session token and return the associated User.

    Args:
        token: Session token string.
        db:    Active SQLAlchemy session.

    Returns:
        The User if the token is valid and the session is active, else None.
    """
    session = (
        db.query(UserSession)
        .filter(UserSession.token == token, UserSession.is_active.is_(True))
        .first()
    )
    if session is None:
        return None

    # Enforce expiry: deactivate the session as a cleanup side effect
    if session.expires_at is not None and session.expires_at < datetime.utcnow():
        session.is_active = False
        db.commit()
        return None

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        return None

    return user


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------


def logout(token: str, db: Session) -> None:
    """Mark a session token as inactive (invalidate it).

    Safe to call with a non-existent token (no-op).

    Args:
        token: Session token to invalidate.
        db:    Active SQLAlchemy session.
    """
    session = db.query(UserSession).filter_by(token=token).first()
    if session is not None:
        session.is_active = False
        db.commit()
        logger.info("Logged out session for user_id=%s", session.user_id)
