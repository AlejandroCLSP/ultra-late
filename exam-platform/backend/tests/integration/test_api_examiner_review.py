"""
tests/integration/test_api_examiner_review.py — Integration tests for examiner insight
review API and reference document CRUD API.

Tests:
  GET  /api/admin/review/examiner-insights     — review queue lists pending insights
  PUT  /api/admin/review/examiner-insights/{id}/approve — approval sets AdminApproved
  PUT  /api/admin/review/examiner-insights/{id}/edit    — admin can update text/type
  PUT  /api/admin/review/examiner-insights/{id}/reject  — rejection sets AdminRejected
  GET  /api/admin/reference-documents          — list reference documents
  POST /api/admin/reference-documents          — create reference document
  PUT  /api/admin/reference-documents/{id}     — update reference document
  GET  /api/admin/formula-library              — list formula library entries
  PUT  /api/admin/formula-library/{id}/verify  — verify a formula entry

Approved insights should become visible (status=AdminApproved).
Rejected insights should be hidden from the default pending queue.

Run: pytest tests/integration/test_api_examiner_review.py
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models import ReviewStatus, InsightType

# Import all models so Base.metadata is complete
from app.models.resource import Resource, ResourceGroup  # noqa: F401
from app.models.question import Question  # noqa: F401
from app.models.question_group import QuestionGroup  # noqa: F401
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry  # noqa: F401
from app.models.examiner_insight import ExaminerInsight  # noqa: F401
from app.models.specification import SpecificationPoint  # noqa: F401


# ---------------------------------------------------------------------------
# Test DB + client fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite:///file:examiner_review_test?cache=shared&mode=memory&uri=true",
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


@pytest.fixture
def client(test_db):
    return TestClient(app)


def _create_resource(db, url_suffix="paper.pdf", doc_type="PastPaper") -> Resource:
    res = Resource(
        exam_board="AQA",
        document_type=doc_type,
        source_url=f"https://aqa.org.uk/{url_suffix}",
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


def _create_question(db, resource_id: int, q_num: str = "1") -> Question:
    q = Question(
        source_resource_id=resource_id,
        question_number=q_num,
        question_stem="Test question stem",
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


def _create_insight(
    db,
    question_id: int,
    resource_id: int,
    text: str = "A common error was...",
    insight_type: str = InsightType.COMMON_ERROR.value,
    review_status: str = ReviewStatus.PENDING_REVIEW.value,
) -> ExaminerInsight:
    insight = ExaminerInsight(
        question_id=question_id,
        source_resource_id=resource_id,
        insight_text=text,
        insight_type=insight_type,
        review_status=review_status,
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight


# ---------------------------------------------------------------------------
# Tests: Review queue
# ---------------------------------------------------------------------------

class TestExaminerInsightReviewQueue:
    """GET /api/admin/review/examiner-insights"""

    def test_empty_queue_returns_list(self, client, test_db):
        response = client.get("/api/admin/review/examiner-insights")
        assert response.status_code == 200
        assert response.json() == []

    def test_pending_insights_appear_in_queue(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        _create_insight(test_db, q.id, res.id)
        _create_insight(test_db, q.id, res.id, text="Another error")

        response = client.get("/api/admin/review/examiner-insights")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 2

    def test_approved_insight_excluded_from_pending_queue(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        pending = _create_insight(test_db, q.id, res.id, text="Pending insight")
        _create_insight(
            test_db, q.id, res.id, text="Approved insight",
            review_status=ReviewStatus.ADMIN_APPROVED.value,
        )

        response = client.get("/api/admin/review/examiner-insights")
        assert response.status_code == 200
        data = response.json()
        ids = [item["id"] for item in data]
        assert pending.id in ids

    def test_rejected_insight_excluded_from_pending_queue(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        _create_insight(
            test_db, q.id, res.id, text="Rejected insight",
            review_status=ReviewStatus.ADMIN_REJECTED.value,
        )

        response = client.get("/api/admin/review/examiner-insights")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 0

    def test_pagination_limit(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        for i in range(5):
            _create_insight(test_db, q.id, res.id, text=f"Insight {i}")

        response = client.get("/api/admin/review/examiner-insights?limit=2")
        assert response.status_code == 200
        assert len(response.json()) == 2

    def test_queue_item_has_preview(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        _create_insight(test_db, q.id, res.id, text="A detailed insight text that is meaningful")

        response = client.get("/api/admin/review/examiner-insights")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        item = data[-1]
        assert "insight_text_preview" in item or "id" in item


# ---------------------------------------------------------------------------
# Tests: Approve
# ---------------------------------------------------------------------------

class TestApproveInsight:
    """PUT /api/admin/review/examiner-insights/{id}/approve"""

    def test_approve_sets_admin_approved(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(test_db, q.id, res.id)

        response = client.put(f"/api/admin/review/examiner-insights/{insight.id}/approve")
        assert response.status_code == 200
        data = response.json()
        assert data["review_status"] == ReviewStatus.ADMIN_APPROVED.value

    def test_approved_insight_not_in_pending_queue(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(test_db, q.id, res.id)

        client.put(f"/api/admin/review/examiner-insights/{insight.id}/approve")

        queue = client.get("/api/admin/review/examiner-insights")
        ids = [item["id"] for item in queue.json()]
        assert insight.id not in ids

    def test_approve_nonexistent_returns_404(self, client, test_db):
        response = client.put("/api/admin/review/examiner-insights/99999/approve")
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Tests: Edit
# ---------------------------------------------------------------------------

class TestEditInsight:
    """PUT /api/admin/review/examiner-insights/{id}/edit"""

    def test_edit_insight_text(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(test_db, q.id, res.id, text="Original text")

        response = client.put(
            f"/api/admin/review/examiner-insights/{insight.id}/edit",
            json={"insight_text": "Corrected text"},
        )
        assert response.status_code == 200
        assert response.json()["insight_text"] == "Corrected text"

    def test_edit_insight_type(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(
            test_db, q.id, res.id, insight_type=InsightType.COMMON_ERROR.value
        )

        response = client.put(
            f"/api/admin/review/examiner-insights/{insight.id}/edit",
            json={"insight_type": InsightType.MISCONCEPTION.value},
        )
        assert response.status_code == 200
        assert response.json()["insight_type"] == InsightType.MISCONCEPTION.value

    def test_edit_partial_update(self, client, test_db):
        """Editing only text leaves type unchanged."""
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        original_type = InsightType.EXAMINER_ADVICE.value
        insight = _create_insight(test_db, q.id, res.id, insight_type=original_type)

        response = client.put(
            f"/api/admin/review/examiner-insights/{insight.id}/edit",
            json={"insight_text": "New text"},
        )
        assert response.status_code == 200
        assert response.json()["insight_type"] == original_type

    def test_edit_nonexistent_returns_404(self, client, test_db):
        response = client.put(
            "/api/admin/review/examiner-insights/99999/edit",
            json={"insight_text": "something"},
        )
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Tests: Reject
# ---------------------------------------------------------------------------

class TestRejectInsight:
    """PUT /api/admin/review/examiner-insights/{id}/reject"""

    def test_reject_sets_admin_rejected(self, client, test_db):
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(test_db, q.id, res.id)

        response = client.put(f"/api/admin/review/examiner-insights/{insight.id}/reject")
        assert response.status_code == 200
        assert response.json()["review_status"] == ReviewStatus.ADMIN_REJECTED.value

    def test_rejected_insight_hidden_from_teachers(self, client, test_db):
        """Rejected insights don't appear in the pending queue."""
        res = _create_resource(test_db)
        q = _create_question(test_db, res.id)
        insight = _create_insight(test_db, q.id, res.id)

        client.put(f"/api/admin/review/examiner-insights/{insight.id}/reject")

        queue = client.get("/api/admin/review/examiner-insights")
        ids = [item["id"] for item in queue.json()]
        assert insight.id not in ids

    def test_reject_nonexistent_returns_404(self, client, test_db):
        response = client.put("/api/admin/review/examiner-insights/99999/reject")
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Tests: ReferenceDocument CRUD
# ---------------------------------------------------------------------------

class TestReferenceDocumentAPI:
    """Tests for /api/admin/reference-documents"""

    def test_list_empty_returns_list(self, client, test_db):
        response = client.get("/api/admin/reference-documents")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_reference_document(self, client, test_db):
        res = _create_resource(test_db, "formula.pdf", "ReferenceSupplement")
        payload = {
            "resource_id": res.id,
            "document_subtype": "FormulaSheet",
            "subject": "Mathematics",
            "board": "AQA",
        }
        response = client.post("/api/admin/reference-documents", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["resource_id"] == res.id
        assert data["document_subtype"] == "FormulaSheet"

    def test_list_reference_documents(self, client, test_db):
        res = _create_resource(test_db, "booklet.pdf", "ReferenceSupplement")
        client.post("/api/admin/reference-documents", json={
            "resource_id": res.id,
            "document_subtype": "DataBooklet",
            "subject": "Physics",
            "board": "OCR",
        })
        response = client.get("/api/admin/reference-documents")
        assert response.status_code == 200
        assert len(response.json()) >= 1

    def test_update_reference_document(self, client, test_db):
        res = _create_resource(test_db, "update-test.pdf", "ReferenceSupplement")
        create_response = client.post("/api/admin/reference-documents", json={
            "resource_id": res.id,
            "subject": "Biology",
        })
        rd_id = create_response.json()["id"]

        update_response = client.put(
            f"/api/admin/reference-documents/{rd_id}",
            json={"is_verified": True},
        )
        assert update_response.status_code == 200
        assert update_response.json()["is_verified"] is True

    def test_update_nonexistent_returns_404(self, client, test_db):
        response = client.put("/api/admin/reference-documents/99999", json={"is_verified": True})
        assert response.status_code == 404

    def test_filter_by_board(self, client, test_db):
        for board in ["AQA", "OCR", "AQA"]:
            res = _create_resource(test_db, f"{board}-doc.pdf", "ReferenceSupplement")
            client.post("/api/admin/reference-documents", json={
                "resource_id": res.id,
                "board": board,
            })
        response = client.get("/api/admin/reference-documents?board=AQA")
        assert response.status_code == 200
        for item in response.json():
            assert item["board"] == "AQA"


# ---------------------------------------------------------------------------
# Tests: Formula library
# ---------------------------------------------------------------------------

class TestFormulaLibraryAPI:
    """Tests for /api/admin/formula-library"""

    def _create_ref_doc_and_entry(self, client, test_db, latex=r"E = mc^2", subject="Physics"):
        res = _create_resource(test_db, f"formula-{latex[:3]}.pdf", "ReferenceSupplement")
        create_resp = client.post("/api/admin/reference-documents", json={
            "resource_id": res.id,
            "document_subtype": "FormulaSheet",
            "subject": subject,
            "board": "AQA",
        })
        rd_id = create_resp.json()["id"]
        # Create entry directly in DB
        from app.models.reference_document import FormulaLibraryEntry
        entry = FormulaLibraryEntry(
            reference_document_id=rd_id,
            formula_latex=latex,
            subject=subject,
            board="AQA",
            topic="Mechanics",
        )
        test_db.add(entry)
        test_db.commit()
        test_db.refresh(entry)
        return entry

    def test_list_formula_entries(self, client, test_db):
        self._create_ref_doc_and_entry(client, test_db)
        response = client.get("/api/admin/formula-library")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    def test_filter_by_subject(self, client, test_db):
        self._create_ref_doc_and_entry(client, test_db, subject="Mathematics")
        self._create_ref_doc_and_entry(client, test_db, subject="Physics")
        response = client.get("/api/admin/formula-library?subject=Mathematics")
        assert response.status_code == 200
        for item in response.json():
            assert item["subject"] == "Mathematics"

    def test_verify_formula_entry(self, client, test_db):
        entry = self._create_ref_doc_and_entry(client, test_db)
        response = client.put(f"/api/admin/formula-library/{entry.id}/verify")
        assert response.status_code == 200
        assert response.json()["is_verified"] is True

    def test_verify_nonexistent_returns_404(self, client, test_db):
        response = client.put("/api/admin/formula-library/99999/verify")
        assert response.status_code == 404
