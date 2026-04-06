"""
tests/test_auth_registration.py — Tests for registration hardening.

Phase 16: Verify role field is removed from registration and
Teacher is hardcoded; first-user auto-promotion still works.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///file:test_auth_reg?mode=memory&cache=shared&uri=true",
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


# ---------------------------------------------------------------------------
# T001 — registration creates Teacher by default
# ---------------------------------------------------------------------------

def test_register_creates_teacher_by_default(client: TestClient, db_session):
    """POST /api/auth/register without role field creates a Teacher account."""
    # Note: on an empty DB the first user is auto-promoted to Administrator,
    # so we pre-seed one user to make this the SECOND registration.
    from app.models.user import User
    from app.models import UserRole
    seed = User(
        username="seed",
        email="seed@example.com",
        password_hash="hashed",
        role=UserRole.ADMINISTRATOR.value,
    )
    db_session.add(seed)
    db_session.commit()

    response = client.post("/api/auth/register", json={
        "username": "newteacher",
        "email": "teacher@example.com",
        "password": "password123",
    })
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["role"] == "Teacher", f"Expected Teacher, got {data['role']}"


# ---------------------------------------------------------------------------
# T002 — registration ignores role field
# ---------------------------------------------------------------------------

def test_register_ignores_role_field(client: TestClient, db_session):
    """POST /api/auth/register with role=Administrator is ignored; user gets Teacher."""
    from app.models.user import User
    from app.models import UserRole
    seed = User(
        username="seed2",
        email="seed2@example.com",
        password_hash="hashed",
        role=UserRole.ADMINISTRATOR.value,
    )
    db_session.add(seed)
    db_session.commit()

    response = client.post("/api/auth/register", json={
        "username": "attacker",
        "email": "attacker@example.com",
        "password": "password123",
        "role": "Administrator",
    })
    # Should either succeed as Teacher (201) or reject the role field (422/400).
    # The key assertion is: if it succeeds, role must be Teacher.
    if response.status_code == 201:
        data = response.json()
        assert data["role"] == "Teacher", (
            f"role field should be ignored; got {data['role']}"
        )
    else:
        # 422 means the field was removed from the schema (extra fields forbidden
        # or the field is no longer present) — also acceptable
        assert response.status_code in (400, 422), response.text


# ---------------------------------------------------------------------------
# T003 — first user auto-promotes to Administrator
# ---------------------------------------------------------------------------

def test_register_first_user_auto_promotes(client: TestClient, db_session):
    """First user registered on an empty platform is promoted to Administrator."""
    response = client.post("/api/auth/register", json={
        "username": "firstuser",
        "email": "first@example.com",
        "password": "password123",
    })
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["role"] == "Administrator", (
        f"First user should be auto-promoted; got {data['role']}"
    )
    assert data.get("was_auto_promoted") is True
