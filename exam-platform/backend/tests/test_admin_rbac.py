"""
tests/test_admin_rbac.py — Tests for RBAC guards on admin user management endpoints.

Phase 16: All seven user management endpoints must require Administrator role.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.user import User
from app.models import UserRole
from app.services.auth.auth_service import register_user, login


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///file:test_admin_rbac?mode=memory&cache=shared&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    session = TestingSession()
    yield session
    session.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db_session):
    return TestClient(app)


@pytest.fixture
def admin_token(db_session, client):
    """Create an admin user and return a valid Bearer token."""
    db = db_session
    user = register_user(
        username="adminuser",
        email="admin@example.com",
        password="adminpass123",
        role=UserRole.ADMINISTRATOR,
        db=db,
    )
    token = login("adminuser", "adminpass123", db)
    return token


@pytest.fixture
def teacher_token(db_session, admin_token):
    """Create a teacher user and return a valid Bearer token.

    admin_token fixture must run first so the DB is not empty.
    """
    db = db_session
    register_user(
        username="teacheruser",
        email="teacher@example.com",
        password="teacherpass123",
        role=UserRole.TEACHER,
        db=db,
    )
    token = login("teacheruser", "teacherpass123", db)
    return token


@pytest.fixture
def other_user_id(db_session, admin_token):
    """Create a target user and return their ID."""
    db = db_session
    user = register_user(
        username="targetuser",
        email="target@example.com",
        password="targetpass123",
        role=UserRole.TEACHER,
        db=db,
    )
    return user.id


# ---------------------------------------------------------------------------
# T007 — list_users requires authentication
# ---------------------------------------------------------------------------

def test_admin_users_requires_auth(client: TestClient, db_session):
    """GET /api/admin/users without token returns 401."""
    resp = client.get("/api/admin/users")
    assert resp.status_code == 401, f"Expected 401, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T008 — list_users requires Administrator role
# ---------------------------------------------------------------------------

def test_admin_users_requires_admin_role(client: TestClient, teacher_token: str):
    """GET /api/admin/users with Teacher token returns 403."""
    resp = client.get(
        "/api/admin/users",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T009 — list_users accessible by Administrator
# ---------------------------------------------------------------------------

def test_admin_users_accessible_by_admin(client: TestClient, admin_token: str):
    """GET /api/admin/users with Administrator token returns 200."""
    resp = client.get(
        "/api/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T010 — assign_role requires Administrator role
# ---------------------------------------------------------------------------

def test_assign_role_requires_admin(
    client: TestClient, teacher_token: str, other_user_id: int
):
    """PUT /api/admin/users/{id}/role with Teacher token returns 403."""
    resp = client.put(
        f"/api/admin/users/{other_user_id}/role",
        json={"role": "Student"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T011 — create_user requires Administrator role
# ---------------------------------------------------------------------------

def test_admin_create_user_requires_admin(client: TestClient, teacher_token: str):
    """POST /api/admin/users with Teacher token returns 403."""
    resp = client.post(
        "/api/admin/users",
        json={"username": "x", "email": "x@x.com", "password": "pass1234", "role": "Teacher"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T012 — disable_user requires Administrator role
# ---------------------------------------------------------------------------

def test_admin_disable_requires_admin(
    client: TestClient, teacher_token: str, other_user_id: int
):
    """PUT /api/admin/users/{id}/disable with Teacher token returns 403."""
    resp = client.put(
        f"/api/admin/users/{other_user_id}/disable",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# T013 — enable_user requires Administrator role
# ---------------------------------------------------------------------------

def test_admin_enable_requires_admin(
    client: TestClient, teacher_token: str, other_user_id: int
):
    """PUT /api/admin/users/{id}/enable with Teacher token returns 403."""
    resp = client.put(
        f"/api/admin/users/{other_user_id}/enable",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert resp.status_code == 403, f"Expected 403, got {resp.status_code}: {resp.text}"
