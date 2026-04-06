"""
tests/integration/test_api_user_management.py — Integration tests for admin user management API.

Tests:
  - List users (GET /api/admin/users)
  - Create user (POST /api/admin/users)
  - Edit user (PUT /api/admin/users/{id})
  - Disable user (PUT /api/admin/users/{id}/disable)
  - Enable user (PUT /api/admin/users/{id}/enable)
  - Assign role (PUT /api/admin/users/{id}/role)
  - Get user (GET /api/admin/users/{id})
  - Storage stats (GET /api/admin/storage)
  - Private upload (POST /api/admin/upload)
  - Review queues (GET /api/admin/review/*)
"""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.user import User
from app.models import UserRole
from app.services.auth.auth_service import register_user, login


# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///file:test_admin_users?mode=memory&cache=shared&uri=true",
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
def admin_headers(db_session):
    """Create an admin user and return auth headers dict."""
    db = db_session
    register_user(
        username="testadmin",
        email="testadmin@example.com",
        password="adminpass123",
        role=UserRole.ADMINISTRATOR,
        db=db,
    )
    token = login("testadmin", "adminpass123", db)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# List users
# ---------------------------------------------------------------------------

class TestListUsers:
    def test_list_users_returns_200(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """GET /api/admin/users returns 200 with list."""
        resp = client.get("/api/admin/users", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_list_users_empty(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """Empty database (after admin) returns list with just admin."""
        resp = client.get("/api/admin/users", headers=admin_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_list_users_with_data(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """Returns all users when data exists."""
        user = User(
            username="testuser",
            email="test@example.com",
            password_hash="hashed",
            role=UserRole.TEACHER.value,
        )
        db_session.add(user)
        db_session.commit()

        resp = client.get("/api/admin/users", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert any(u["username"] == "testuser" for u in data)

    def test_list_users_role_filter(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """Filter by role returns only matching users."""
        teacher = User(username="teacher1", email="t1@example.com",
                       password_hash="h", role=UserRole.TEACHER.value)
        student = User(username="student1", email="s1@example.com",
                       password_hash="h", role=UserRole.STUDENT.value)
        db_session.add_all([teacher, student])
        db_session.commit()

        resp = client.get("/api/admin/users?role=Teacher", headers=admin_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert all(u["role"] == "Teacher" for u in data)


# ---------------------------------------------------------------------------
# Create user
# ---------------------------------------------------------------------------

class TestCreateUser:
    def test_create_user_success(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """POST /api/admin/users creates a user and returns 201."""
        payload = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "SecurePass123",
            "role": "Teacher",
        }
        resp = client.post("/api/admin/users", json=payload, headers=admin_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["username"] == "newuser"
        assert data["email"] == "newuser@example.com"
        assert data["role"] == "Teacher"
        assert "id" in data
        assert "password" not in data
        assert "password_hash" not in data

    def test_create_user_duplicate_username(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """Duplicate username returns 409."""
        user = User(username="existing", email="e@example.com",
                    password_hash="h", role=UserRole.TEACHER.value)
        db_session.add(user)
        db_session.commit()

        payload = {"username": "existing", "email": "other@example.com",
                   "password": "pass", "role": "Teacher"}
        resp = client.post("/api/admin/users", json=payload, headers=admin_headers)
        assert resp.status_code == 409

    def test_create_user_invalid_role(self, client: TestClient, admin_headers: dict) -> None:
        """Invalid role returns 422."""
        payload = {"username": "u", "email": "u@e.com",
                   "password": "pass", "role": "InvalidRole"}
        resp = client.post("/api/admin/users", json=payload, headers=admin_headers)
        assert resp.status_code == 422

    def test_create_user_missing_fields(self, client: TestClient, admin_headers: dict) -> None:
        """Missing required fields returns 422."""
        resp = client.post("/api/admin/users", json={"username": "u"}, headers=admin_headers)
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Edit user
# ---------------------------------------------------------------------------

class TestEditUser:
    def test_edit_user_success(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """PUT /api/admin/users/{id} updates user and returns 200."""
        user = User(username="editu", email="editu@example.com",
                    password_hash="h", role=UserRole.TEACHER.value)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        resp = client.put(f"/api/admin/users/{user.id}", json={"email": "updated@example.com"}, headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["email"] == "updated@example.com"

    def test_edit_user_not_found(self, client: TestClient, admin_headers: dict) -> None:
        """Non-existent user returns 404."""
        resp = client.put("/api/admin/users/99999", json={"email": "x@e.com"}, headers=admin_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Disable / Enable user
# ---------------------------------------------------------------------------

class TestDisableEnableUser:
    def test_disable_user(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """PUT /api/admin/users/{id}/disable sets is_active=False."""
        user = User(username="disableme", email="d@e.com",
                    password_hash="h", role=UserRole.TEACHER.value, is_active=True)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        resp = client.put(f"/api/admin/users/{user.id}/disable", headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    def test_enable_user(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """PUT /api/admin/users/{id}/enable sets is_active=True."""
        user = User(username="enableme", email="en@e.com",
                    password_hash="h", role=UserRole.TEACHER.value, is_active=False)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        resp = client.put(f"/api/admin/users/{user.id}/enable", headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["is_active"] is True

    def test_disable_not_found(self, client: TestClient, admin_headers: dict) -> None:
        """Disable non-existent user returns 404."""
        resp = client.put("/api/admin/users/99999/disable", headers=admin_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Assign role
# ---------------------------------------------------------------------------

class TestAssignRole:
    def test_assign_role_success(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """PUT /api/admin/users/{id}/role updates role."""
        user = User(username="roleme", email="r@e.com",
                    password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        resp = client.put(f"/api/admin/users/{user.id}/role", json={"role": "Teacher"}, headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["role"] == "Teacher"

    def test_assign_invalid_role(self, client: TestClient, db_session: Session, admin_headers: dict) -> None:
        """Invalid role returns 422."""
        user = User(username="roleme2", email="r2@e.com",
                    password_hash="h", role=UserRole.STUDENT.value)
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        resp = client.put(f"/api/admin/users/{user.id}/role", json={"role": "InvalidRole"}, headers=admin_headers)
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Storage stats
# ---------------------------------------------------------------------------

class TestStorageStats:
    def test_get_storage_returns_200(self, client: TestClient) -> None:
        """GET /api/admin/storage returns 200 with storage breakdown."""
        resp = client.get("/api/admin/storage")
        assert resp.status_code == 200
        data = resp.json()
        assert "segments" in data
        assert "total_used_bytes" in data
        assert "warning_threshold" in data
        assert "critical_threshold" in data
        assert data["warning_threshold"] == 0.8
        assert data["critical_threshold"] == 0.95

    def test_storage_has_segments(self, client: TestClient) -> None:
        """Storage response includes expected segment names."""
        resp = client.get("/api/admin/storage")
        assert resp.status_code == 200
        data = resp.json()
        segment_names = [s["name"] for s in data["segments"]]
        assert "public_pdfs" in segment_names
        assert "private_pdfs" in segment_names
        assert "database" in segment_names


# ---------------------------------------------------------------------------
# Private upload
# ---------------------------------------------------------------------------

class TestPrivateUpload:
    def test_upload_pdf_success(self, client: TestClient, db_session: Session, tmp_path, monkeypatch) -> None:
        """POST /api/admin/upload with a PDF file returns 201."""
        # Override DATA_ROOT to use tmp_path so we don't need /exam-platform-data
        from app.config import get_settings
        settings = get_settings()
        monkeypatch.setattr(settings, "DATA_ROOT", str(tmp_path))

        # Also patch get_settings to return the patched instance
        import app.api.admin as admin_module
        monkeypatch.setattr(admin_module, "get_settings" if hasattr(admin_module, "get_settings") else "__name__",
                            lambda: settings, raising=False)

        # Create a minimal PDF bytes
        pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
        pdf_file = io.BytesIO(pdf_content)

        with monkeypatch.context() as m:
            # Patch get_settings inside upload handler
            import app.config
            original = app.config.get_settings
            m.setattr(app.config, "get_settings", lambda: settings)

            resp = client.post(
                "/api/admin/upload",
                files={"file": ("test_paper.pdf", pdf_file, "application/pdf")},
                data={
                    "board": "AQA",
                    "subject": "Economics",
                    "qualification_level": "A_Level",
                    "document_type": "PastPaper",
                    "year": "2023",
                    "session": "MayJune",
                },
            )
        assert resp.status_code == 201
        data = resp.json()
        assert "resource_id" in data
        assert data["extraction_status"] in ("Pending", "InProgress", "Completed")

    def test_upload_non_pdf_rejected(self, client: TestClient) -> None:
        """Non-PDF file returns 400."""
        resp = client.post(
            "/api/admin/upload",
            files={"file": ("test.txt", b"not a pdf", "text/plain")},
            data={"board": "AQA", "subject": "Maths", "qualification_level": "A_Level"},
        )
        assert resp.status_code == 400

    def test_upload_missing_required_fields(self, client: TestClient) -> None:
        """Missing board/subject/level returns 422."""
        pdf_content = b"%PDF-1.4\n%%EOF"
        resp = client.post(
            "/api/admin/upload",
            files={"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")},
            data={"board": "AQA"},  # missing subject and level
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Review queues (smoke tests)
# ---------------------------------------------------------------------------

class TestReviewQueueEndpoints:
    def test_resource_review_queue(self, client: TestClient) -> None:
        """GET /api/admin/review/resources returns 200."""
        resp = client.get("/api/admin/review/resources")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert "total" in data

    def test_question_review_queue(self, client: TestClient) -> None:
        """GET /api/admin/review/questions returns 200."""
        resp = client.get("/api/admin/review/questions")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data

    def test_spec_mapping_review_queue(self, client: TestClient) -> None:
        """GET /api/admin/review/spec-mappings returns 200."""
        resp = client.get("/api/admin/review/spec-mappings")
        assert resp.status_code == 200

    def test_examiner_insight_review_queue(self, client: TestClient) -> None:
        """GET /api/admin/review/examiner-insights returns 200."""
        resp = client.get("/api/admin/review/examiner-insights")
        assert resp.status_code == 200

    def test_spec_points_list(self, client: TestClient) -> None:
        """GET /api/admin/spec-points returns 200."""
        resp = client.get("/api/admin/spec-points")
        assert resp.status_code == 200
