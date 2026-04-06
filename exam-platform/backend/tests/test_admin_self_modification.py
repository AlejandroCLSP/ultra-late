"""
tests/test_admin_self_modification.py — Tests for self-modification guards.

Phase 16: Administrators cannot change their own role or disable their own account.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models import UserRole
from app.services.auth.auth_service import register_user, login


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///file:test_admin_self_mod?mode=memory&cache=shared&uri=true",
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
def admin_user_and_token(db_session):
    """Create an admin user and return (user, token)."""
    db = db_session
    user = register_user(
        username="selfadmin",
        email="selfadmin@example.com",
        password="adminpass123",
        role=UserRole.ADMINISTRATOR,
        db=db,
    )
    token = login("selfadmin", "adminpass123", db)
    return user, token


@pytest.fixture
def other_user_id(db_session, admin_user_and_token):
    """Create a second user for positive-path tests."""
    db = db_session
    user = register_user(
        username="otheruser",
        email="other@example.com",
        password="otherpass123",
        role=UserRole.TEACHER,
        db=db,
    )
    return user.id


# ---------------------------------------------------------------------------
# T023 — assign_role blocks self-change
# ---------------------------------------------------------------------------

def test_assign_role_blocks_self_change(client: TestClient, admin_user_and_token):
    """PUT /api/admin/users/{own_id}/role returns 400 for self."""
    admin_user, token = admin_user_and_token
    resp = client.put(
        f"/api/admin/users/{admin_user.id}/role",
        json={"role": "Teacher"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400, f"Expected 400, got {resp.status_code}: {resp.text}"
    detail = resp.json().get("detail", "")
    assert "cannot change your own role" in detail.lower(), (
        f"Expected 'cannot change your own role' in detail, got: {detail}"
    )


# ---------------------------------------------------------------------------
# T024 — disable_user blocks self-disable
# ---------------------------------------------------------------------------

def test_disable_user_blocks_self(client: TestClient, admin_user_and_token):
    """PUT /api/admin/users/{own_id}/disable returns 400 for self."""
    admin_user, token = admin_user_and_token
    resp = client.put(
        f"/api/admin/users/{admin_user.id}/disable",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400, f"Expected 400, got {resp.status_code}: {resp.text}"
    detail = resp.json().get("detail", "")
    assert "cannot disable your own account" in detail.lower(), (
        f"Expected 'cannot disable your own account' in detail, got: {detail}"
    )


# ---------------------------------------------------------------------------
# Positive paths — other users are unaffected
# ---------------------------------------------------------------------------

def test_assign_role_other_user_succeeds(
    client: TestClient, admin_user_and_token, other_user_id: int
):
    """Admin can change another user's role (200)."""
    _, token = admin_user_and_token
    resp = client.put(
        f"/api/admin/users/{other_user_id}/role",
        json={"role": "ElevatedTeacher"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"


def test_disable_other_user_succeeds(
    client: TestClient, admin_user_and_token, other_user_id: int
):
    """Admin can disable another user's account (200)."""
    _, token = admin_user_and_token
    resp = client.put(
        f"/api/admin/users/{other_user_id}/disable",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
