"""
tests/integration/test_api_spec_mapping.py — Integration tests for spec mapping admin API.

Tests:
  - GET /api/admin/specpoints — list spec points with filtering
  - POST /api/admin/specpoints — create a spec point
  - PUT /api/admin/specpoints/{id} — update a spec point
  - DELETE /api/admin/specpoints/{id} — delete a spec point
  - GET /api/admin/review/specmappings — pending review queue
  - PUT /api/admin/review/specmappings/{question_id}/approve — approve mapping
  - PUT /api/admin/review/specmappings/{question_id}/reject — reject mapping

Run: pytest tests/integration/test_api_spec_mapping.py
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models import ExamBoard, QualificationLevel, SpecVersion, MarkSchemeStatus, ReviewStatus
from app.models.specification import SpecificationPoint

# Import all models so Base.metadata is complete
from app.models.resource import Resource, ResourceGroup  # noqa: F401
from app.models.question import Question  # noqa: F401
from app.models.question_group import QuestionGroup  # noqa: F401
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry  # noqa: F401


# ---------------------------------------------------------------------------
# Test DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite:///file:specmap_test?cache=shared&mode=memory&uri=true",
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
def client(test_db):
    return TestClient(app)


@pytest.fixture
def sample_spec_point(test_db):
    sp = SpecificationPoint(
        exam_board=ExamBoard.OCR.value,
        subject="Economics",
        qualification_level=QualificationLevel.A_LEVEL.value,
        code="2.4",
        description="Price elasticity of demand: definition, formula, determinants.",
        spec_version=SpecVersion.CURRENT.value,
        parent_code="2",
        is_active=True,
    )
    test_db.add(sp)
    test_db.commit()
    test_db.refresh(sp)
    return sp


@pytest.fixture
def sample_resource(test_db):
    """Create a minimal Resource for questions to reference."""
    from app.models.resource import Resource
    from app.models import DocumentType, AvailabilityStatus, ExtractionStatus, Segment
    r = Resource(
        title="OCR Economics A-Level 2023",
        exam_board=ExamBoard.OCR.value,
        subject="Economics",
        qualification_level=QualificationLevel.A_LEVEL.value,
        year=2023,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        segment=Segment.PUBLIC.value,
        source_url="http://example.com/test.pdf",
    )
    test_db.add(r)
    test_db.commit()
    test_db.refresh(r)
    return r


@pytest.fixture
def sample_question_pending_review(test_db, sample_resource):
    """Create a question with PendingReview status and no spec mapping."""
    q = Question(
        source_resource_id=sample_resource.id,
        question_number="1",
        question_stem="Calculate the price elasticity of demand for this good.",
        marks=4,
        exam_board=ExamBoard.OCR.value,
        subject="Economics",
        qualification_level=QualificationLevel.A_LEVEL.value,
        year=2023,
        is_pre_reform=False,
        is_flagged_for_review=True,
        review_status=ReviewStatus.PENDING_REVIEW.value,
        mark_scheme_status=MarkSchemeStatus.NO_PAIR_FOUND.value,
        spec_point_ids=None,
    )
    test_db.add(q)
    test_db.commit()
    test_db.refresh(q)
    return q


# ---------------------------------------------------------------------------
# SpecificationPoint CRUD tests
# ---------------------------------------------------------------------------

class TestSpecPointList:
    def test_list_specpoints_returns_200(self, client, sample_spec_point):
        response = client.get("/api/admin/specpoints")
        assert response.status_code == 200

    def test_list_specpoints_returns_list(self, client, sample_spec_point):
        response = client.get("/api/admin/specpoints")
        data = response.json()
        assert isinstance(data, (list, dict))

    def test_list_specpoints_filter_by_board(self, client, sample_spec_point):
        response = client.get("/api/admin/specpoints?board=OCR")
        assert response.status_code == 200

    def test_list_specpoints_filter_by_subject(self, client, sample_spec_point):
        response = client.get("/api/admin/specpoints?subject=Economics")
        assert response.status_code == 200

    def test_list_specpoints_filter_by_level(self, client, sample_spec_point):
        response = client.get("/api/admin/specpoints?level=A_LEVEL")
        assert response.status_code == 200


class TestSpecPointCreate:
    def test_create_specpoint_returns_201(self, client):
        payload = {
            "exam_board": "OCR",
            "subject": "Economics",
            "qualification_level": "A_LEVEL",
            "code": "2.5",
            "description": "Price elasticity of supply: definition and determinants.",
            "spec_version": "Current",
            "parent_code": "2",
            "is_active": True,
        }
        response = client.post("/api/admin/specpoints", json=payload)
        assert response.status_code in (200, 201)

    def test_create_specpoint_persists(self, client, test_db):
        payload = {
            "exam_board": "OCR",
            "subject": "Economics",
            "qualification_level": "GCSE",
            "code": "3.1",
            "description": "Indirect taxes: effects on equilibrium price.",
            "spec_version": "Current",
            "parent_code": "3",
            "is_active": True,
        }
        response = client.post("/api/admin/specpoints", json=payload)
        assert response.status_code in (200, 201)

        # Verify in DB
        sp = test_db.query(SpecificationPoint).filter_by(code="3.1").first()
        assert sp is not None
        assert sp.description == "Indirect taxes: effects on equilibrium price."


class TestSpecPointUpdate:
    def test_update_specpoint_returns_200(self, client, sample_spec_point):
        update = {"description": "Updated PED description for testing."}
        response = client.put(
            f"/api/admin/specpoints/{sample_spec_point.id}",
            json=update,
        )
        assert response.status_code == 200

    def test_update_nonexistent_returns_404(self, client):
        response = client.put("/api/admin/specpoints/99999", json={"description": "x"})
        assert response.status_code == 404


class TestSpecPointDelete:
    def test_delete_specpoint_returns_200_or_204(self, client, sample_spec_point):
        response = client.delete(f"/api/admin/specpoints/{sample_spec_point.id}")
        assert response.status_code in (200, 204)

    def test_delete_nonexistent_returns_404(self, client):
        response = client.delete("/api/admin/specpoints/99999")
        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Spec mapping review queue tests
# ---------------------------------------------------------------------------

class TestSpecMappingReviewQueue:
    def test_review_queue_returns_200(self, client):
        response = client.get("/api/admin/review/specmappings")
        assert response.status_code == 200

    def test_review_queue_returns_list(self, client, sample_question_pending_review):
        response = client.get("/api/admin/review/specmappings")
        data = response.json()
        # Should be a list or paginated dict
        assert isinstance(data, (list, dict))

    def test_review_queue_contains_pending_questions(
        self, client, test_db, sample_question_pending_review
    ):
        response = client.get("/api/admin/review/specmappings")
        assert response.status_code == 200
        data = response.json()
        # The pending question should appear in the queue
        items = data if isinstance(data, list) else data.get("items", [])
        ids = [item.get("id") or item.get("question_id") for item in items]
        assert sample_question_pending_review.id in ids


class TestSpecMappingApprove:
    def test_approve_mapping_returns_200(
        self, client, sample_question_pending_review, sample_spec_point
    ):
        response = client.put(
            f"/api/admin/review/specmappings/{sample_question_pending_review.id}/approve",
            json={"spec_point_ids": [sample_spec_point.id]},
        )
        assert response.status_code == 200

    def test_approve_mapping_updates_review_status(
        self, client, test_db, sample_question_pending_review, sample_spec_point
    ):
        client.put(
            f"/api/admin/review/specmappings/{sample_question_pending_review.id}/approve",
            json={"spec_point_ids": [sample_spec_point.id]},
        )
        test_db.refresh(sample_question_pending_review)
        assert sample_question_pending_review.review_status == ReviewStatus.ADMIN_APPROVED.value

    def test_approve_mapping_sets_spec_point_ids(
        self, client, test_db, sample_question_pending_review, sample_spec_point
    ):
        client.put(
            f"/api/admin/review/specmappings/{sample_question_pending_review.id}/approve",
            json={"spec_point_ids": [sample_spec_point.id]},
        )
        test_db.refresh(sample_question_pending_review)
        assert sample_question_pending_review.spec_point_ids is not None
        assert sample_spec_point.id in (
            sample_question_pending_review.spec_point_ids
            if isinstance(sample_question_pending_review.spec_point_ids, list)
            else []
        )

    def test_approve_nonexistent_question_returns_404(self, client):
        response = client.put(
            "/api/admin/review/specmappings/99999/approve",
            json={"spec_point_ids": []},
        )
        assert response.status_code == 404


class TestSpecMappingReject:
    def test_reject_mapping_returns_200(
        self, client, sample_question_pending_review
    ):
        response = client.put(
            f"/api/admin/review/specmappings/{sample_question_pending_review.id}/reject",
        )
        assert response.status_code == 200

    def test_reject_mapping_updates_review_status(
        self, client, test_db, sample_question_pending_review
    ):
        client.put(
            f"/api/admin/review/specmappings/{sample_question_pending_review.id}/reject",
        )
        test_db.refresh(sample_question_pending_review)
        assert sample_question_pending_review.review_status == ReviewStatus.ADMIN_REJECTED.value

    def test_reject_nonexistent_returns_404(self, client):
        response = client.put("/api/admin/review/specmappings/99999/reject")
        assert response.status_code == 404
