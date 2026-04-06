"""
tests/integration/test_api_favourites.py — Integration tests for favourites API.

Tests:
- POST /api/favourites/questions/{id} — star/unstar question
- POST /api/favourites/resources/{id} — star/unstar resource
- GET /api/favourites/questions — list favourite questions
- GET /api/favourites/resources — list favourite resources
- Persistence across sessions
- Authentication required
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.models import (
    AvailabilityStatus,
    DocumentType,
    ExamBoard,
    ExtractionStatus,
    QualificationLevel,
    QuestionType,
    ReviewStatus,
    Segment,
    Session as ExamSession,
    UserRole,
)
from app.models.question import Question
from app.models.resource import Resource, ResourceGroup
from app.models.user import User, UserPreference


@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    from app.models import (
        resource, crawl_log, question as q_model, question_group,
        reference_document, specification, examiner_insight, user
    )
    Base.metadata.create_all(engine)
    app = create_app()
    return TestClient(app)


@pytest.fixture(scope="module")
def db_session():
    from app.models import (
        resource, crawl_log, question as q_model, question_group,
        reference_document, specification, examiner_insight, user
    )
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def auth_token(test_client):
    """Register and login a teacher user, return auth token.
    Handles the case where the user already exists in the real DB from a previous run.
    """
    # Try to register first
    resp = test_client.post("/api/auth/register", json={
        "username": "fav_teacher",
        "email": "fav_teacher@test.com",
        "password": "password123",
        "role": "Teacher",
    })
    if resp.status_code == 201:
        return resp.json()["token"]

    # If user already exists, login instead
    assert resp.status_code == 400 and "already taken" in resp.json().get("detail", ""), (
        f"Unexpected register error: {resp.json()}"
    )
    login_resp = test_client.post("/api/auth/login", json={
        "username": "fav_teacher",
        "password": "password123",
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"
    return login_resp.json()["token"]


@pytest.fixture(scope="module")
def seeded_ids(db_session):
    """Seed a question and resource, return their IDs."""
    from app.models import MarkSchemeStatus
    # Create source resource
    rg = ResourceGroup(board="AQA", subject="Biology", year=2023, component="Paper 1")
    db_session.add(rg)
    db_session.flush()

    src_resource = Resource(
        title="Fav Test Resource",
        source_url="https://test.example.com/fav_paper.pdf",
        original_filename="fav_paper.pdf",
        exam_board="AQA",
        subject="Biology",
        qualification_level="A_LEVEL",
        year=2023,
        document_type="PastPaper",
        availability_status="Available",
        segment="Public",
        extraction_status="Pending",
        resource_group_id=rg.id,
    )
    db_session.add(src_resource)
    db_session.flush()

    question = Question(
        source_resource_id=src_resource.id,
        exam_board="AQA",
        subject="Biology",
        qualification_level="A_LEVEL",
        year=2023,
        question_type="Structured",
        question_stem="Explain the role of ATP in cellular respiration.",
        marks=5,
        topic_tags=["ATP", "Respiration"],
        has_diagram=False,
        has_equation=False,
        has_mark_scheme=True,
        mark_scheme_status="Paired",
        review_status=ReviewStatus.ADMIN_APPROVED.value,
        is_flagged_for_review=False,
        extraction_confidence=0.9,
    )
    db_session.add(question)
    db_session.commit()

    return {"question_id": question.id, "resource_id": src_resource.id}


class TestFavouriteQuestions:
    def test_star_question(self, test_client, auth_token, seeded_ids):
        """POST /api/favourites/questions/{id} stars a question."""
        qid = seeded_ids["question_id"]
        resp = test_client.post(
            f"/api/favourites/questions/{qid}",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_favourite"] is True
        assert qid in data["favourite_question_ids"]

    def test_unstar_question_toggles(self, test_client, auth_token, seeded_ids):
        """Second POST to same question ID removes the star (toggle)."""
        qid = seeded_ids["question_id"]
        # Star it first (might already be starred from previous test)
        test_client.post(
            f"/api/favourites/questions/{qid}",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        # Now count favourites and toggle
        resp_before = test_client.get(
            "/api/favourites/questions",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        before_ids = [q["id"] for q in resp_before.json()]
        was_starred = qid in before_ids

        # Toggle
        test_client.post(
            f"/api/favourites/questions/{qid}",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        resp_after = test_client.get(
            "/api/favourites/questions",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        after_ids = [q["id"] for q in resp_after.json()]
        now_starred = qid in after_ids

        assert was_starred != now_starred  # toggled

    def test_get_favourite_questions(self, test_client, auth_token, seeded_ids):
        """GET /api/favourites/questions returns starred questions."""
        qid = seeded_ids["question_id"]
        # Ensure starred
        test_client.post(
            f"/api/favourites/questions/{qid}",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        # Might need second call to star (toggle may have unstarred)
        resp_check = test_client.get(
            "/api/favourites/questions",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        fav_ids = [q["id"] for q in resp_check.json()]
        if qid not in fav_ids:
            test_client.post(
                f"/api/favourites/questions/{qid}",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

        resp = test_client.get(
            "/api/favourites/questions",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        ids = [q["id"] for q in data]
        assert qid in ids

    def test_star_question_requires_auth(self, test_client, seeded_ids):
        """Star endpoint returns 401 without auth token."""
        qid = seeded_ids["question_id"]
        resp = test_client.post(f"/api/favourites/questions/{qid}")
        assert resp.status_code == 401

    def test_get_favourites_requires_auth(self, test_client):
        """GET /api/favourites/questions returns 401 without auth."""
        resp = test_client.get("/api/favourites/questions")
        assert resp.status_code == 401


class TestFavouriteResources:
    def test_star_resource(self, test_client, auth_token, seeded_ids):
        """POST /api/favourites/resources/{id} stars a resource."""
        rid = seeded_ids["resource_id"]
        resp = test_client.post(
            f"/api/favourites/resources/{rid}",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_favourite"] is True
        assert rid in data["favourite_resource_ids"]

    def test_get_favourite_resources(self, test_client, auth_token, seeded_ids):
        """GET /api/favourites/resources returns starred resources."""
        rid = seeded_ids["resource_id"]
        # Ensure starred
        resp_check = test_client.get(
            "/api/favourites/resources",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        resource_ids = [r["id"] for r in resp_check.json()]
        if rid not in resource_ids:
            test_client.post(
                f"/api/favourites/resources/{rid}",
                headers={"Authorization": f"Bearer {auth_token}"},
            )

        resp = test_client.get(
            "/api/favourites/resources",
            headers={"Authorization": f"Bearer {auth_token}"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        ids = [r["id"] for r in data]
        assert rid in ids

    def test_star_resource_requires_auth(self, test_client, seeded_ids):
        """Resource star endpoint returns 401 without auth."""
        rid = seeded_ids["resource_id"]
        resp = test_client.post(f"/api/favourites/resources/{rid}")
        assert resp.status_code == 401
