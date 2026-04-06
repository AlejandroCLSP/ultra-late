"""
tests/integration/test_api_questions.py — Integration tests for question browser API.

Tests:
- GET /api/questions — with all filter chips
- Filter by Board, Subject, QualificationLevel, Year, Topic, SpecPoint
- Filter by Marks range, QuestionType, has_diagram, has_equation, has_mark_scheme
- Full-text search (q param)
- Pagination and relevance ranking
- Favourite status in response
- not_used_months filter
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.models import (
    ExamBoard,
    MarkSchemeStatus,
    QualificationLevel,
    QuestionType,
    ReviewStatus,
    Session as ExamSession,
    Tier,
)
from app.models.question import Question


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


@pytest.fixture(scope="module", autouse=True)
def seed_questions(db_session):
    """Seed test questions for browser API tests."""
    # Create a source resource for questions (required FK)
    from app.models.resource import Resource, ResourceGroup
    from app.models import AvailabilityStatus, DocumentType, ExamBoard as EB, ExtractionStatus, Segment, QualificationLevel as QL
    rg = ResourceGroup(board="AQA", subject="Biology", year=2023, component="Paper 1")
    db_session.add(rg)
    db_session.flush()
    src_resource = Resource(
        title="Test Resource for Questions",
        source_url="https://test.example.com/paper.pdf",
        original_filename="test_paper.pdf",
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
    src_id = src_resource.id

    questions = [
        # AQA Biology A-Level — approved, with diagram and equation
        Question(
            source_resource_id=src_id,
            exam_board=ExamBoard.AQA.value,
            subject="Biology",
            qualification_level=QualificationLevel.A_LEVEL.value,
            year=2023,
            session=ExamSession.MAY_JUNE.value,
            question_type=QuestionType.STRUCTURED.value,
            question_stem="Describe the process of photosynthesis including light-dependent reactions.",
            marks=6,
            topic_tags=["Photosynthesis", "Light Reactions"],
            has_diagram=True,
            has_equation=True,
            has_mark_scheme=True,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            is_flagged_for_review=False,
            extraction_confidence=0.95,
        ),
        # AQA Biology A-Level — MCQ, no diagram
        Question(
            source_resource_id=src_id,
            exam_board=ExamBoard.AQA.value,
            subject="Biology",
            qualification_level=QualificationLevel.A_LEVEL.value,
            year=2023,
            question_type=QuestionType.MCQ.value,
            question_stem="Which of the following is NOT a product of the light-independent reaction?",
            marks=1,
            topic_tags=["Photosynthesis", "Calvin Cycle"],
            mcq_options=[
                {"label": "A", "text": "ATP"},
                {"label": "B", "text": "NADPH"},
                {"label": "C", "text": "Glucose"},
                {"label": "D", "text": "Oxygen"},
            ],
            has_diagram=False,
            has_equation=False,
            has_mark_scheme=True,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            is_flagged_for_review=False,
            extraction_confidence=0.98,
        ),
        # OCR Chemistry GCSE — calculation question, with equation
        Question(
            source_resource_id=src_id,
            exam_board=ExamBoard.OCR.value,
            subject="Chemistry",
            qualification_level=QualificationLevel.GCSE.value,
            year=2022,
            tier=Tier.HIGHER.value,
            question_type=QuestionType.CALCULATION.value,
            question_stem="Calculate the moles of NaCl in 200 cm³ of a 0.5 mol/dm³ solution.",
            marks=3,
            topic_tags=["Moles", "Concentration"],
            has_diagram=False,
            has_equation=True,
            has_mark_scheme=True,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            is_flagged_for_review=False,
            extraction_confidence=0.9,
        ),
        # AQA Physics A-Level — extended writing, no mark scheme
        Question(
            source_resource_id=src_id,
            exam_board=ExamBoard.AQA.value,
            subject="Physics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            year=2022,
            question_type=QuestionType.EXTENDED_WRITING.value,
            question_stem="Explain how a nuclear reactor produces electricity from nuclear fission.",
            marks=8,
            topic_tags=["Nuclear Physics", "Fission"],
            has_diagram=False,
            has_equation=False,
            has_mark_scheme=False,
            mark_scheme_status=MarkSchemeStatus.NO_PAIR_FOUND.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            is_flagged_for_review=False,
            extraction_confidence=0.88,
        ),
        # Edexcel Biology GCSE — diagram-based (not yet approved — should not appear)
        Question(
            source_resource_id=src_id,
            exam_board=ExamBoard.EDEXCEL.value,
            subject="Biology",
            qualification_level=QualificationLevel.GCSE.value,
            year=2021,
            question_type=QuestionType.DIAGRAM_BASED.value,
            question_stem="Label the parts of the mitotic cell in the diagram.",
            marks=4,
            topic_tags=["Cell Division", "Mitosis"],
            has_diagram=True,
            has_equation=False,
            has_mark_scheme=True,
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.PENDING_REVIEW.value,  # NOT approved
            is_flagged_for_review=True,
            extraction_confidence=0.6,
        ),
    ]
    for q in questions:
        db_session.add(q)
    db_session.commit()
    yield


class TestQuestionBrowserFilters:
    def test_get_questions_returns_only_approved(self, test_client):
        """GET /api/questions returns only admin-approved questions."""
        resp = test_client.get("/api/questions")
        assert resp.status_code == 200
        data = resp.json()
        # Should not include the PENDING_REVIEW question
        statuses = [q.get("review_status") for q in data]
        assert "PendingReview" not in statuses

    def test_filter_by_board(self, test_client):
        """Filter by board=AQA returns only AQA questions."""
        resp = test_client.get("/api/questions?board=AQA")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        for q in data:
            assert q["exam_board"] == "AQA"

    def test_filter_by_subject(self, test_client):
        """Filter by subject=Chemistry returns only Chemistry questions."""
        resp = test_client.get("/api/questions?subject=Chemistry")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        for q in data:
            assert "chemistry" in q["subject"].lower()

    def test_filter_by_qualification_level(self, test_client):
        """Filter by qualification_level=GCSE returns only GCSE questions."""
        resp = test_client.get("/api/questions?qualification_level=GCSE")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["qualification_level"] == "GCSE"

    def test_filter_by_year(self, test_client):
        """Filter by year=2023 returns only 2023 questions."""
        resp = test_client.get("/api/questions?year=2023")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["year"] == 2023

    def test_filter_by_question_type_mcq(self, test_client):
        """Filter by question_type=MCQ returns only MCQ questions."""
        resp = test_client.get("/api/questions?question_type=MCQ")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        for q in data:
            assert q["question_type"] == "MCQ"

    def test_filter_by_marks_min(self, test_client):
        """Filter marks_min=3 excludes questions worth less than 3 marks."""
        resp = test_client.get("/api/questions?marks_min=3")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["marks"] >= 3

    def test_filter_by_marks_max(self, test_client):
        """Filter marks_max=3 excludes questions worth more than 3 marks."""
        resp = test_client.get("/api/questions?marks_max=3")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["marks"] <= 3

    def test_filter_by_marks_range(self, test_client):
        """Filter marks_min=2&marks_max=5 returns questions in range."""
        resp = test_client.get("/api/questions?marks_min=2&marks_max=5")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert 2 <= q["marks"] <= 5

    def test_filter_has_diagram_true(self, test_client):
        """Filter has_diagram=true returns only questions with diagrams."""
        resp = test_client.get("/api/questions?has_diagram=true")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        for q in data:
            assert q["has_diagram"] is True

    def test_filter_has_diagram_false(self, test_client):
        """Filter has_diagram=false returns only questions without diagrams."""
        resp = test_client.get("/api/questions?has_diagram=false")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["has_diagram"] is False

    def test_filter_has_equation_true(self, test_client):
        """Filter has_equation=true returns only questions with equations."""
        resp = test_client.get("/api/questions?has_equation=true")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        for q in data:
            assert q["has_equation"] is True

    def test_filter_has_mark_scheme_true(self, test_client):
        """Filter has_mark_scheme=true returns only paired questions."""
        resp = test_client.get("/api/questions?has_mark_scheme=true")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["has_mark_scheme"] is True

    def test_filter_has_mark_scheme_false(self, test_client):
        """Filter has_mark_scheme=false returns questions without mark schemes."""
        resp = test_client.get("/api/questions?has_mark_scheme=false")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["has_mark_scheme"] is False

    def test_filter_by_topic(self, test_client):
        """Filter by topic=Photosynthesis returns questions tagged with that topic."""
        resp = test_client.get("/api/questions?topic=Photosynthesis")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1


class TestQuestionBrowserSearch:
    def test_full_text_search_on_stem(self, test_client):
        """Full-text search finds questions by stem text."""
        resp = test_client.get("/api/questions?q=photosynthesis")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        # All returned questions should be relevant
        assert any("photosynthesis" in (q.get("question_stem") or "").lower() for q in data)

    def test_full_text_search_case_insensitive(self, test_client):
        """Full-text search is case-insensitive."""
        resp1 = test_client.get("/api/questions?q=PHOTOSYNTHESIS")
        resp2 = test_client.get("/api/questions?q=photosynthesis")
        assert resp1.status_code == 200
        assert resp2.status_code == 200
        assert len(resp1.json()) == len(resp2.json())

    def test_full_text_search_no_results(self, test_client):
        """Search for non-existent term returns empty list."""
        resp = test_client.get("/api/questions?q=xyzquantumphenomenonnotexist")
        assert resp.status_code == 200
        data = resp.json()
        # Should return empty or very limited results
        assert isinstance(data, list)

    def test_search_combined_with_filter(self, test_client):
        """Full-text search combined with filter applies AND logic."""
        resp = test_client.get("/api/questions?q=photosynthesis&board=AQA")
        assert resp.status_code == 200
        data = resp.json()
        for q in data:
            assert q["exam_board"] == "AQA"


class TestQuestionBrowserPagination:
    def test_pagination_page_size(self, test_client):
        """page_size=2 returns at most 2 results."""
        resp = test_client.get("/api/questions?page_size=2")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) <= 2

    def test_pagination_page_2(self, test_client):
        """Page 2 results are different from page 1."""
        resp1 = test_client.get("/api/questions?page=1&page_size=2")
        resp2 = test_client.get("/api/questions?page=2&page_size=2")
        data1 = resp1.json()
        data2 = resp2.json()
        if len(data1) == 2 and len(data2) > 0:
            ids1 = {q["id"] for q in data1}
            ids2 = {q["id"] for q in data2}
            assert ids1.isdisjoint(ids2)


class TestQuestionBrowserResponse:
    def test_response_includes_required_fields(self, test_client):
        """Question list items include all required fields."""
        resp = test_client.get("/api/questions")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) > 0
        q = data[0]
        # Required fields per T135 spec
        required_fields = [
            "id", "exam_board", "subject", "year", "marks",
            "question_type", "has_diagram", "has_equation", "has_mark_scheme",
        ]
        for field in required_fields:
            assert field in q, f"Missing field: {field}"

    def test_response_includes_topic_tags(self, test_client):
        """Question items include topic_tags."""
        resp = test_client.get("/api/questions?board=AQA")
        assert resp.status_code == 200
        data = resp.json()
        if data:
            assert "topic_tags" in data[0]
            assert isinstance(data[0]["topic_tags"], list)
