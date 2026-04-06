"""
tests/integration/test_api_paper_builder.py — Integration tests for paper builder API.

Tests:
- POST /api/builder/papers — create paper build
- GET /api/builder/papers — list user's papers
- GET /api/builder/papers/{id} — get paper detail with sections/questions
- PUT /api/builder/papers/{id} — update paper metadata
- DELETE /api/builder/papers/{id} — delete paper
- POST /api/builder/papers/{id}/sections — add section
- PUT /api/builder/papers/{id}/sections/{sid} — update section
- DELETE /api/builder/papers/{id}/sections/{sid} — delete section
- POST /api/builder/papers/{id}/sections/{sid}/questions — add question
- DELETE /api/builder/papers/{id}/sections/{sid}/questions/{qid} — remove question
- PUT /api/builder/papers/{id}/sections/{sid}/questions/reorder — reorder questions
- PUT /api/builder/papers/{id}/sections/reorder — reorder sections
- Role enforcement: only Teacher+ can access
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base


# ---------------------------------------------------------------------------
# Module-scoped test client and DB session (uses real file DB like other tests)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    application = create_app()
    return TestClient(application)


@pytest.fixture(scope="module")
def db_session(test_client):
    """Real DB session — depends on test_client to ensure app is fully initialised first."""
    from app.database import engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def teacher_token(test_client):
    """Register a teacher and return auth token."""
    import uuid
    username = f"builder_teacher_{uuid.uuid4().hex[:8]}"
    test_client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": "SecurePass123!",
        "role": "Teacher",
    })
    resp = test_client.post("/api/auth/login", json={
        "username": username,
        "password": "SecurePass123!",
    })
    data = resp.json()
    token = data.get("token") or data.get("access_token", "")
    return token


@pytest.fixture(scope="module")
def teacher_headers(teacher_token):
    return {"Authorization": f"Bearer {teacher_token}"}


@pytest.fixture(scope="module")
def sample_question_id(db_session):
    """Create a question in the real DB and return its ID."""
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models import (
        ExamBoard, DocumentType, AvailabilityStatus,
        ExtractionStatus, Segment, QuestionType, MarkSchemeStatus, ReviewStatus,
    )
    import uuid
    resource = Resource(
        title=f"Builder Test Paper {uuid.uuid4().hex[:6]}",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url=f"https://example.com/paper_{uuid.uuid4().hex}.pdf",
    )
    db_session.add(resource)
    db_session.commit()

    question = Question(
        source_resource_id=resource.id,
        question_number="1",
        question_stem="Calculate the area of a circle with radius 5cm.",
        question_type=QuestionType.STRUCTURED.value,
        marks=3,
        extraction_confidence=0.95,
        extraction_rule_version="v1",
        mark_scheme_status=MarkSchemeStatus.PAIRED.value,
        review_status=ReviewStatus.ADMIN_APPROVED.value,
        exam_board=ExamBoard.AQA.value,
        subject="Mathematics",
    )
    db_session.add(question)
    db_session.commit()
    return question.id


# ---------------------------------------------------------------------------
# Paper CRUD Tests
# ---------------------------------------------------------------------------

class TestCreatePaper:
    def test_create_paper_returns_201(self, test_client, teacher_headers):
        """POST /api/builder/papers creates a paper and returns 201."""
        resp = test_client.post(
            "/api/builder/papers",
            json={"title": "AQA Mock Paper 1", "subject": "Mathematics"},
            headers=teacher_headers,
        )
        assert resp.status_code in (200, 201), resp.text
        data = resp.json()
        assert data["title"] == "AQA Mock Paper 1"
        assert data["status"] == "Draft"

    def test_create_paper_default_marks_zero(self, test_client, teacher_headers):
        """Newly created paper has total_marks = 0."""
        resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Empty Paper Builder Test"},
            headers=teacher_headers,
        )
        assert resp.status_code in (200, 201), resp.text
        assert resp.json()["total_marks"] == 0

    def test_create_paper_full_metadata(self, test_client, teacher_headers):
        """Paper can be created with all optional metadata fields."""
        payload = {
            "title": "OCR Biology A-Level Paper",
            "subject": "Biology",
            "board_attribution": "OCR",
            "qualification_level": "A_LEVEL",
            "duration_minutes": 120,
            "instructions": "Answer all questions.",
        }
        resp = test_client.post(
            "/api/builder/papers",
            json=payload,
            headers=teacher_headers,
        )
        assert resp.status_code in (200, 201), resp.text
        data = resp.json()
        assert data["subject"] == "Biology"
        assert data["duration_minutes"] == 120

    def test_create_paper_requires_auth(self, test_client):
        """Creating a paper without auth returns 401."""
        resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Unauthorised Paper"},
        )
        assert resp.status_code == 401


class TestListPapers:
    def test_list_papers_returns_list(self, test_client, teacher_headers):
        """GET /api/builder/papers returns a list."""
        resp = test_client.get("/api/builder/papers", headers=teacher_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_list_papers_shows_created_papers(self, test_client, teacher_headers):
        """GET /api/builder/papers lists papers created by the current user."""
        import uuid
        title = f"List Test Paper {uuid.uuid4().hex[:6]}"
        test_client.post(
            "/api/builder/papers",
            json={"title": title},
            headers=teacher_headers,
        )
        resp = test_client.get("/api/builder/papers", headers=teacher_headers)
        assert resp.status_code == 200
        titles = [p["title"] for p in resp.json()]
        assert title in titles


class TestGetPaper:
    def test_get_paper_returns_full_detail(self, test_client, teacher_headers):
        """GET /api/builder/papers/{id} returns paper with sections list."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Detail Test Paper"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        resp = test_client.get(f"/api/builder/papers/{paper_id}", headers=teacher_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == paper_id
        assert "sections" in data

    def test_get_paper_404_for_nonexistent(self, test_client, teacher_headers):
        """GET /api/builder/papers/9999999 returns 404."""
        resp = test_client.get("/api/builder/papers/9999999", headers=teacher_headers)
        assert resp.status_code == 404


class TestUpdatePaper:
    def test_update_paper_metadata(self, test_client, teacher_headers):
        """PUT /api/builder/papers/{id} updates paper fields."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Original Title"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        resp = test_client.put(
            f"/api/builder/papers/{paper_id}",
            json={"title": "Updated Title", "duration_minutes": 90},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Updated Title"
        assert data["duration_minutes"] == 90


class TestDeletePaper:
    def test_delete_paper(self, test_client, teacher_headers):
        """DELETE /api/builder/papers/{id} removes the paper."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "To Be Deleted"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        del_resp = test_client.delete(
            f"/api/builder/papers/{paper_id}", headers=teacher_headers
        )
        assert del_resp.status_code in (200, 204)
        get_resp = test_client.get(f"/api/builder/papers/{paper_id}", headers=teacher_headers)
        assert get_resp.status_code == 404


# ---------------------------------------------------------------------------
# Section CRUD Tests
# ---------------------------------------------------------------------------

class TestSectionCRUD:
    def _create_paper(self, client, headers):
        resp = client.post(
            "/api/builder/papers",
            json={"title": "Section Test Paper"},
            headers=headers,
        )
        return resp.json()["id"]

    def test_add_section(self, test_client, teacher_headers):
        """POST /api/builder/papers/{id}/sections adds a section."""
        paper_id = self._create_paper(test_client, teacher_headers)
        resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A", "order_index": 0},
            headers=teacher_headers,
        )
        assert resp.status_code in (200, 201), resp.text
        data = resp.json()
        assert data["title"] == "Section A"

    def test_update_section(self, test_client, teacher_headers):
        """PUT /api/builder/papers/{id}/sections/{sid} updates a section."""
        paper_id = self._create_paper(test_client, teacher_headers)
        add_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A"},
            headers=teacher_headers,
        )
        section_id = add_resp.json()["id"]
        resp = test_client.put(
            f"/api/builder/papers/{paper_id}/sections/{section_id}",
            json={"title": "Section A — Mechanics", "instructions": "Answer all."},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "Section A — Mechanics"

    def test_delete_section(self, test_client, teacher_headers):
        """DELETE /api/builder/papers/{id}/sections/{sid} removes a section."""
        paper_id = self._create_paper(test_client, teacher_headers)
        add_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Delete Me"},
            headers=teacher_headers,
        )
        section_id = add_resp.json()["id"]
        del_resp = test_client.delete(
            f"/api/builder/papers/{paper_id}/sections/{section_id}",
            headers=teacher_headers,
        )
        assert del_resp.status_code in (200, 204)

    def test_reorder_sections(self, test_client, teacher_headers):
        """PUT /api/builder/papers/{id}/sections/reorder reorders sections."""
        paper_id = self._create_paper(test_client, teacher_headers)
        s1 = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A", "order_index": 0},
            headers=teacher_headers,
        ).json()["id"]
        s2 = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section B", "order_index": 1},
            headers=teacher_headers,
        ).json()["id"]
        resp = test_client.put(
            f"/api/builder/papers/{paper_id}/sections/reorder",
            json={"ordered_ids": [s2, s1]},
            headers=teacher_headers,
        )
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Question CRUD Tests
# ---------------------------------------------------------------------------

class TestQuestionCRUD:
    def _setup_paper_and_section(self, client, headers):
        paper_resp = client.post(
            "/api/builder/papers",
            json={"title": "Q Test Paper"},
            headers=headers,
        )
        paper_id = paper_resp.json()["id"]
        section_resp = client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A"},
            headers=headers,
        )
        section_id = section_resp.json()["id"]
        return paper_id, section_id

    def test_add_question_to_section(self, test_client, teacher_headers, sample_question_id):
        """POST /api/builder/.../questions adds a question to a section."""
        paper_id, section_id = self._setup_paper_and_section(test_client, teacher_headers)
        resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": sample_question_id, "order_index": 0},
            headers=teacher_headers,
        )
        assert resp.status_code in (200, 201), resp.text
        data = resp.json()
        assert data["question_id"] == sample_question_id

    def test_remove_question_from_section(self, test_client, teacher_headers, sample_question_id):
        """DELETE /api/builder/.../questions/{qid} removes a question."""
        paper_id, section_id = self._setup_paper_and_section(test_client, teacher_headers)
        add_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": sample_question_id},
            headers=teacher_headers,
        )
        pq_id = add_resp.json()["id"]
        del_resp = test_client.delete(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions/{pq_id}",
            headers=teacher_headers,
        )
        assert del_resp.status_code in (200, 204)

    def test_reorder_questions(self, test_client, teacher_headers, db_session):
        """PUT /api/builder/.../questions/reorder reorders questions in a section."""
        from app.models.resource import Resource
        from app.models.question import Question
        from app.models import (
            ExamBoard, DocumentType, AvailabilityStatus,
            ExtractionStatus, Segment, QuestionType, MarkSchemeStatus, ReviewStatus,
        )
        import uuid
        resource = Resource(
            title=f"Reorder Resource {uuid.uuid4().hex[:6]}",
            exam_board=ExamBoard.AQA.value,
            document_type=DocumentType.PAST_PAPER.value,
            availability_status=AvailabilityStatus.AVAILABLE.value,
            extraction_status=ExtractionStatus.COMPLETED.value,
            segment=Segment.PUBLIC.value,
            source_url=f"https://example.com/reo_{uuid.uuid4().hex}.pdf",
        )
        db_session.add(resource)
        db_session.commit()
        q1 = Question(
            source_resource_id=resource.id, question_number="1",
            question_stem="First question", question_type=QuestionType.STRUCTURED.value,
            marks=2, extraction_confidence=0.9, extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value, review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        q2 = Question(
            source_resource_id=resource.id, question_number="2",
            question_stem="Second question", question_type=QuestionType.STRUCTURED.value,
            marks=3, extraction_confidence=0.9, extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value, review_status=ReviewStatus.ADMIN_APPROVED.value,
        )
        db_session.add_all([q1, q2])
        db_session.commit()
        q1_id, q2_id = q1.id, q2.id

        paper_id, section_id = self._setup_paper_and_section(test_client, teacher_headers)
        pq1 = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": q1_id, "order_index": 0},
            headers=teacher_headers,
        ).json()["id"]
        pq2 = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": q2_id, "order_index": 1},
            headers=teacher_headers,
        ).json()["id"]
        resp = test_client.put(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions/reorder",
            json={"ordered_ids": [pq2, pq1]},
            headers=teacher_headers,
        )
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Marks Computation Tests
# ---------------------------------------------------------------------------

class TestMarksComputation:
    def test_total_marks_updates_on_add_question(
        self, test_client, teacher_headers, sample_question_id
    ):
        """Total marks updates when a question (3 marks) is added."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Marks Computation Test"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        section_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A"},
            headers=teacher_headers,
        )
        section_id = section_resp.json()["id"]
        test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": sample_question_id},
            headers=teacher_headers,
        )
        detail = test_client.get(f"/api/builder/papers/{paper_id}", headers=teacher_headers).json()
        assert detail["total_marks"] == 3


# ---------------------------------------------------------------------------
# Smart Suggest and Duplicate Check Tests
# ---------------------------------------------------------------------------

class TestSmartSuggestEndpoint:
    def test_smart_suggest_returns_response(self, test_client, teacher_headers):
        """GET /api/builder/papers/{id}/suggest returns a valid response."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Suggest Test Paper"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        resp = test_client.get(
            f"/api/builder/papers/{paper_id}/suggest",
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "suggestions" in data
        assert "total_suggestions" in data


class TestDuplicateCheckEndpoint:
    def test_duplicate_check_no_duplicate(
        self, test_client, teacher_headers, sample_question_id
    ):
        """POST /api/builder/papers/{id}/check-duplicate returns is_duplicate=False for new question."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Dup Check Test Paper"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        resp = test_client.post(
            f"/api/builder/papers/{paper_id}/check-duplicate",
            json={"question_id": sample_question_id},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["is_duplicate"] is False

    def test_duplicate_check_exact_duplicate(
        self, test_client, teacher_headers, sample_question_id
    ):
        """POST /api/builder/papers/{id}/check-duplicate returns is_duplicate=True for exact duplicate."""
        create_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Exact Dup Test Paper"},
            headers=teacher_headers,
        )
        paper_id = create_resp.json()["id"]
        section_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A"},
            headers=teacher_headers,
        )
        section_id = section_resp.json()["id"]
        test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": sample_question_id},
            headers=teacher_headers,
        )
        resp = test_client.post(
            f"/api/builder/papers/{paper_id}/check-duplicate",
            json={"question_id": sample_question_id},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["is_duplicate"] is True
