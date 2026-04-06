"""
app/api/auth.py — Authentication API endpoints.

Endpoints:
  POST /api/auth/register  — create a new user account
  POST /api/auth/login     — authenticate and receive a session token
  POST /api/auth/logout    — invalidate the current session
  GET  /api/auth/me        — return the current authenticated user's profile

All endpoints return standard JSON. Errors use HTTPException with appropriate
status codes (400 Bad Request for validation failures, 401 for auth failures).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import UserRole
from app.models.user import User
from app.services.auth.auth_service import login, logout, register_user, validate_session
from app.services.auth.rbac import get_current_user

_bearer = HTTPBearer(auto_error=False)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=200)


class SetupRequest(BaseModel):
    """Request body for POST /api/auth/setup (first-run admin creation)."""
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=200)


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthTokenResponse(BaseModel):
    token: str
    user_id: int
    username: str
    role: str
    was_auto_promoted: bool = False


class UserMeResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str
    is_active: bool

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# POST /api/auth/register
# ---------------------------------------------------------------------------


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Create a new user account and return a session token.

    All registrations create Teacher accounts. The first user on the
    platform is auto-promoted to Administrator in the service layer.
    Administrator and ElevatedTeacher accounts can only be created
    by an existing admin via the admin panel.

    Raises:
        400: If username or email already exists.
    """
    try:
        user = register_user(
            username=body.username,
            email=body.email,
            password=body.password,
            role=UserRole.TEACHER,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    was_auto_promoted = getattr(user, 'was_auto_promoted', False)

    # Auto-login after registration
    token = login(body.username, body.password, db)

    return AuthTokenResponse(
        token=token,
        user_id=user.id,
        username=user.username,
        role=user.role,
        was_auto_promoted=was_auto_promoted,
    )


# ---------------------------------------------------------------------------
# POST /api/auth/login
# ---------------------------------------------------------------------------


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Login and receive a session token",
)
def do_login(
    body: LoginRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Verify credentials and return a session token.

    The token must be included in subsequent requests as:
        Authorization: Bearer <token>

    Raises:
        401: If credentials are invalid or the account is inactive.
    """
    try:
        token = login(body.username, body.password, db)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = validate_session(token, db)
    if user is None:
        raise HTTPException(status_code=500, detail="Session creation failed unexpectedly.")

    return AuthTokenResponse(
        token=token,
        user_id=user.id,
        username=user.username,
        role=user.role,
    )


# ---------------------------------------------------------------------------
# POST /api/auth/logout
# ---------------------------------------------------------------------------


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout and invalidate session",
)
def do_logout(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Invalidate the current session token.

    After logout, the Bearer token is no longer accepted. The user must login
    again to obtain a new token.
    """
    token = credentials.credentials
    logout(token, db)
    logger.info("User id=%s logged out", current_user.id)
    return MessageResponse(message="Logged out successfully.")


# ---------------------------------------------------------------------------
# GET /api/auth/me
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=UserMeResponse,
    summary="Get current user profile",
)
def get_me(
    current_user: User = Depends(get_current_user),
) -> UserMeResponse:
    """Return the profile of the currently authenticated user.

    Used by the frontend to restore session state on page load.

    Raises:
        401: If no valid session token is provided.
    """
    return UserMeResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# POST /api/auth/setup
# ---------------------------------------------------------------------------


@router.post(
    "/setup",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="First-run admin account creation (setup wizard)",
)
def setup_admin(
    body: SetupRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Create the first administrator account.

    This endpoint only works when no Administrator account exists.
    Once an admin is created, this endpoint returns 409 Conflict.

    Used exclusively by the first-run setup wizard at /setup.

    Raises:
        409: If an administrator account already exists.
        422: If validation fails (username too short, bad email, etc.)
    """
    # Check if an administrator already exists
    admin_count = db.query(User).filter_by(role=UserRole.ADMINISTRATOR.value).count()
    if admin_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An administrator account already exists.",
        )

    try:
        user = register_user(
            username=body.username,
            email=body.email,
            password=body.password,
            role=UserRole.ADMINISTRATOR,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    token = login(body.username, body.password, db)

    logger.info(
        "Setup wizard created admin user id=%s username=%r", user.id, user.username
    )

    return AuthTokenResponse(
        token=token,
        user_id=user.id,
        username=user.username,
        role=user.role,
        was_auto_promoted=False,
    )
