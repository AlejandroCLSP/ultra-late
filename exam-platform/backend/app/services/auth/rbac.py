"""
app/services/auth/rbac.py — Role-Based Access Control (RBAC) middleware.

Provides:
  get_current_user  — FastAPI dependency: extracts User from Bearer token
  require_role      — FastAPI dependency factory: requires one of the listed roles

Usage in route handlers:
    @router.get("/admin/something")
    def admin_endpoint(user = Depends(require_role([UserRole.ADMINISTRATOR]))):
        ...

Token extraction:
    The Authorization header must be "Bearer <token>". The token is looked up
    in the user_sessions table. If absent or inactive, 401 is raised. If the
    user's role is not in the allowed list, 403 is raised.

Role hierarchy (ascending privilege):
    Student < Teacher < ElevatedTeacher < Administrator

Note: The hierarchy is NOT encoded here — routes declare exactly which roles
are permitted. This keeps the policy explicit and auditable.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_db
from app.models import UserRole
from app.models.user import User
from app.services.auth.auth_service import validate_session

logger = logging.getLogger(__name__)

# HTTPBearer extracts "Bearer <token>" from the Authorization header.
# auto_error=False means it returns None (not 401) when the header is absent;
# we raise our own 401 so the error message is consistent.
_bearer_scheme = HTTPBearer(auto_error=False)

# Role privilege hierarchy (higher index = higher privilege).
# Administrator implicitly satisfies any lower-privilege role check.
_ROLE_HIERARCHY: list[str] = [
    UserRole.STUDENT.value,
    UserRole.TEACHER.value,
    UserRole.ELEVATED_TEACHER.value,
    UserRole.ADMINISTRATOR.value,
]


def _user_satisfies_role(user_role: str, allowed_values: set[str]) -> bool:
    """Return True if user_role is in allowed_values OR outranks all of them.

    Administrator always passes. Otherwise, the user's role must be explicitly
    listed (the hierarchy is used only to grant Administrator blanket access).
    """
    if user_role == UserRole.ADMINISTRATOR.value:
        return True
    return user_role in allowed_values


# ---------------------------------------------------------------------------
# get_current_user dependency
# ---------------------------------------------------------------------------


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db=Depends(get_db),
) -> User:
    """FastAPI dependency: resolve Bearer token to an authenticated User.

    Raises:
        401 HTTPException if token is missing, invalid, or session is inactive.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    user = validate_session(token, db)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# ---------------------------------------------------------------------------
# require_role dependency factory
# ---------------------------------------------------------------------------


def require_role(allowed_roles: list[UserRole]):
    """FastAPI dependency factory: require the current user to have one of the listed roles.

    Args:
        allowed_roles: List of UserRole values that are permitted for the route.

    Returns:
        A FastAPI dependency function that returns the User if authorised.

    Raises:
        401: If the request is unauthenticated.
        403: If the authenticated user's role is not in allowed_roles.

    Example:
        @router.get("/builder/papers")
        def list_papers(user = Depends(require_role([UserRole.TEACHER, UserRole.ADMINISTRATOR]))):
            ...
    """
    allowed_values = {role.value for role in allowed_roles}

    def _check_role(user: User = Depends(get_current_user)) -> User:
        if not _user_satisfies_role(user.role, allowed_values):
            logger.warning(
                "Access denied for user id=%s role=%r to route requiring %s",
                user.id,
                user.role,
                [r.value for r in allowed_roles],
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Your account role ({user.role}) does not have permission "
                    f"to access this resource."
                ),
            )
        return user

    return _check_role


# ---------------------------------------------------------------------------
# get_current_user_optional dependency
# ---------------------------------------------------------------------------


def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db=Depends(get_db),
) -> Optional[User]:
    """FastAPI dependency: resolve Bearer token to User, or return None if not authenticated.

    Does NOT raise on missing/invalid token — returns None instead.
    Useful for public endpoints that behave differently for authenticated users.
    """
    if credentials is None:
        return None
    try:
        user = validate_session(credentials.credentials, db)
        return user
    except Exception:
        return None
