"""
tests/integration/test_api_catalogue.py — Integration tests for catalogue search API.

Tests:
- GET /api/catalogue/search — basic search
- Filter by board, subject, qualification_level, year, session, tier, document_type
- AND logic across multiple filters
- Pagination (page, page_size, total count)
- Free-text search on title and metadata
- ResourceGroup grouping
- Result count in response
- GET /api/catalogue/{id} — resource detail
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.models import (
    AvailabilityStatus,
    DocumentType,
    ExamBoard,
    ExtractionStatus,
    QualificationLevel,
    Segment,
    Session as ExamSession,
    Tier,
)
from app.models.resource import Resource, ResourceGroup


# ---------------------------------------------------------------------------
# Test client fixture
# Uses the real file-based DB (exam-platform.db) to avoid in-memory
# table creation ordering issues with the TestClient.
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    app = create_app()
    return TestClient(app)


@pytest.fixture(scope="module")
def db_session():
    """Return the real DB session for seeding and assertions."""
    from app.database import engine, SessionLocal
    from app.models import resource, crawl_log, question, question_group, reference_document
    from app.models import specification, examiner_insight, user
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module", autouse=True)
def seed_resources(db_session):
    """Seed test resources for catalogue search tests."""
    # Resource group 1: AQA Biology A-Level 2023
    rg1 = ResourceGroup(
        board=ExamBoard.AQA.value,
        subject="Biology",
        year=2023,
        component="Paper 1",
    )
    db_session.add(rg1)
    db_session.flush()

    r1 = Resource(
        title="AQA A-Level Biology Paper 1 June 2023",
        original_filename="AQA-7402-QP-JUN23.PDF",
        exam_board=ExamBoard.AQA.value,
        subject="Biology",
        qualification_level=QualificationLevel.A_LEVEL.value,
        year=2023,
        session=ExamSession.MAY_JUNE.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        segment=Segment.PUBLIC.value,
        extraction_status=ExtractionStatus.PENDING.value,
        resource_group_id=rg1.id,
        subject_code="7402",
        local_path="/exam-platform-data/public/AQA/Biology/2023/paper1.pdf",
        source_url="https://www.aqa.org.uk/7402/paper1/2023",
    )
    r2 = Resource(
        title="AQA A-Level Biology Mark Scheme June 2023",
        original_filename="AQA-7402-MS-JUN23.PDF",
        exam_board=ExamBoard.AQA.value,
        subject="Biology",
        qualification_level=QualificationLevel.A_LEVEL.value,
        year=2023,
        session=ExamSession.MAY_JUNE.value,
        document_type=DocumentType.MARK_SCHEME.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        segment=Segment.PUBLIC.value,
        extraction_status=ExtractionStatus.PENDING.value,
        resource_group_id=rg1.id,
        subject_code="7402",
        local_path="/exam-platform-data/public/AQA/Biology/2023/ms.pdf",
        source_url="https://www.aqa.org.uk/7402/ms/2023",
    )
    db_session.add_all([r1, r2])

    # Resource group 2: OCR Chemistry GCSE Foundation 2022
    rg2 = ResourceGroup(
        board=ExamBoard.OCR.value,
        subject="Chemistry",
        year=2022,
        component="Paper 1",
    )
    db_session.add(rg2)
    db_session.flush()

    r3 = Resource(
        title="OCR GCSE Chemistry Foundation Paper 1 2022",
        original_filename="OCR-J248-01F-QP-2022.PDF",
        exam_board=ExamBoard.OCR.value,
        subject="Chemistry",
        qualification_level=QualificationLevel.GCSE.value,
        year=2022,
        session=ExamSession.MAY_JUNE.value,
        tier=Tier.FOUNDATION.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        segment=Segment.PUBLIC.value,
        extraction_status=ExtractionStatus.PENDING.value,
        resource_group_id=rg2.id,
        subject_code="J248",
        local_path="/exam-platform-data/public/OCR/Chemistry/2022/paper1.pdf",
        source_url="https://www.ocr.org.uk/J248/paper1/2022",
    )
    db_session.add(r3)

    # Resource group 3: AQA Physics A-Level 2022 (older, for year filtering)
    rg3 = ResourceGroup(
        board=ExamBoard.AQA.value,
        subject="Physics",
        year=2022,
        component="Paper 2",
    )
    db_session.add(rg3)
    db_session.flush()

    r4 = Resource(
        title="AQA A-Level Physics Paper 2 June 2022",
        original_filename="AQA-7408-QP-JUN22.PDF",
        exam_board=ExamBoard.AQA.value,
        subject="Physics",
        qualification_level=QualificationLevel.A_LEVEL.value,
        year=2022,
        session=ExamSession.MAY_JUNE.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        segment=Segment.PUBLIC.value,
        extraction_status=ExtractionStatus.PENDING.value,
        resource_group_id=rg3.id,
        subject_code="7408",
        local_path="/exam-platform-data/public/AQA/Physics/2022/paper2.pdf",
        source_url="https://www.aqa.org.uk/7408/paper2/2022",
    )
    db_session.add(r4)

    # Resource group 4: Edexcel Biology GCSE 2021
    rg4 = ResourceGroup(
        board=ExamBoard.EDEXCEL.value,
        subject="Biology",
        year=2021,
        component="Paper 1",
    )
    db_session.add(rg4)
    db_session.flush()

    r5 = Resource(
        title="Edexcel GCSE Biology Paper 1 2021",
        original_filename="EDEXCEL-1BI0-1F-QP-2021.PDF",
        exam_board=ExamBoard.EDEXCEL.value,
        subject="Biology",
        qualification_level=QualificationLevel.GCSE.value,
        year=2021,
        session=ExamSession.MAY_JUNE.value,
        tier=Tier.FOUNDATION.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        segment=Segment.PUBLIC.value,
        extraction_status=ExtractionStatus.PENDING.value,
        resource_group_id=rg4.id,
        subject_code="1BI0",
        local_path="/exam-platform-data/public/EDEXCEL/Biology/2021/paper1.pdf",
        source_url="https://qualifications.pearson.com/1BI0/paper1/2021",
    )
    db_session.add(r5)

    db_session.commit()
    yield
    # No teardown needed — module scope


# ---------------------------------------------------------------------------
# GET /api/catalogue/search — basic
# ---------------------------------------------------------------------------

class TestCatalogueSearch:
    def test_search_returns_all_resources_by_default(self, test_client):
        """No filters returns all resources."""
        resp = test_client.get("/api/catalogue/search")
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data
        assert "total" in data
        assert data["total"] >= 5

    def test_search_filter_by_board_aqa(self, test_client):
        """Filter by board=AQA returns only AQA resources."""
        resp = test_client.get("/api/catalogue/search?board=AQA")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["exam_board"] == "AQA"

    def test_search_filter_by_board_ocr(self, test_client):
        """Filter by board=OCR returns only OCR resources."""
        resp = test_client.get("/api/catalogue/search?board=OCR")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        for r in data["results"]:
            assert r["exam_board"] == "OCR"

    def test_search_filter_by_subject(self, test_client):
        """Filter by subject=Biology returns only Biology resources."""
        resp = test_client.get("/api/catalogue/search?subject=Biology")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        for r in data["results"]:
            assert "biology" in r["subject"].lower()

    def test_search_filter_by_qualification_level(self, test_client):
        """Filter by qualification_level=A_LEVEL returns only A-Level resources."""
        resp = test_client.get("/api/catalogue/search?qualification_level=A_LEVEL")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["qualification_level"] == "A_LEVEL"

    def test_search_filter_by_year(self, test_client):
        """Filter by year=2023 returns only 2023 resources."""
        resp = test_client.get("/api/catalogue/search?year=2023")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["year"] == 2023

    def test_search_filter_by_document_type(self, test_client):
        """Filter by document_type=MarkScheme returns only mark schemes."""
        resp = test_client.get("/api/catalogue/search?document_type=MarkScheme")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["document_type"] == "MarkScheme"

    def test_search_and_logic_board_and_subject(self, test_client):
        """Filters are ANDed: AQA + Biology returns only AQA Biology."""
        resp = test_client.get("/api/catalogue/search?board=AQA&subject=Biology")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["exam_board"] == "AQA"
            assert "biology" in r["subject"].lower()

    def test_search_and_logic_board_and_year(self, test_client):
        """Filters ANDed: AQA + year=2022 returns only AQA 2022 resources."""
        resp = test_client.get("/api/catalogue/search?board=AQA&year=2022")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r["exam_board"] == "AQA"
            assert r["year"] == 2022

    def test_search_no_results_returns_empty(self, test_client):
        """Filter with no matches returns empty list with total=0."""
        resp = test_client.get("/api/catalogue/search?board=CCEA&year=1800")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["results"] == []

    def test_search_pagination_page_size(self, test_client):
        """page_size=2 returns at most 2 results."""
        resp = test_client.get("/api/catalogue/search?page_size=2")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["results"]) <= 2

    def test_search_pagination_page_2(self, test_client):
        """Page 2 returns different results than page 1."""
        resp1 = test_client.get("/api/catalogue/search?page=1&page_size=2")
        resp2 = test_client.get("/api/catalogue/search?page=2&page_size=2")
        data1 = resp1.json()
        data2 = resp2.json()
        if data1["total"] > 2:
            ids1 = {r["id"] for r in data1["results"]}
            ids2 = {r["id"] for r in data2["results"]}
            assert ids1.isdisjoint(ids2), "Page 1 and page 2 should have different results"

    def test_search_total_count_reflects_all_matches(self, test_client):
        """total field reflects total matching records, not just page results."""
        resp_all = test_client.get("/api/catalogue/search")
        resp_paged = test_client.get("/api/catalogue/search?page=1&page_size=2")
        total_all = resp_all.json()["total"]
        total_paged = resp_paged.json()["total"]
        assert total_all == total_paged  # same total regardless of page_size

    def test_search_free_text_on_title(self, test_client):
        """Free-text query param searches in title."""
        resp = test_client.get("/api/catalogue/search?q=Physics")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        for r in data["results"]:
            assert "physics" in r["title"].lower() or "physics" in r.get("subject", "").lower()

    def test_search_tier_filter(self, test_client):
        """Filter by tier=Foundation returns only foundation-tier resources."""
        resp = test_client.get("/api/catalogue/search?tier=Foundation")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r.get("tier") == "Foundation"

    def test_search_session_filter(self, test_client):
        """Filter by session=MayJune returns only May/June resources."""
        resp = test_client.get("/api/catalogue/search?session=MayJune")
        assert resp.status_code == 200
        data = resp.json()
        for r in data["results"]:
            assert r.get("session") == "MayJune"


# ---------------------------------------------------------------------------
# GET /api/catalogue/{id} — resource detail
# ---------------------------------------------------------------------------

class TestResourceDetail:
    def test_get_resource_by_id(self, test_client, db_session):
        """GET /api/catalogue/{id} returns full resource metadata."""
        resource = db_session.query(Resource).first()
        assert resource is not None
        resp = test_client.get(f"/api/catalogue/{resource.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == resource.id
        assert data["title"] == resource.title
        assert data["exam_board"] == resource.exam_board

    def test_get_resource_not_found(self, test_client):
        """GET /api/catalogue/99999 returns 404."""
        resp = test_client.get("/api/catalogue/99999")
        assert resp.status_code == 404

    def test_get_resource_includes_related(self, test_client, db_session):
        """Resource detail includes related resources in the same group."""
        # Find r1 (AQA Biology paper — has r2 mark scheme in same group)
        r1 = db_session.query(Resource).filter_by(
            exam_board="AQA", subject="Biology", document_type="PastPaper"
        ).first()
        assert r1 is not None
        resp = test_client.get(f"/api/catalogue/{r1.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert "related_resources" in data
        related_ids = [r["id"] for r in data["related_resources"]]
        # The mark scheme (r2) should be in related resources
        r2 = db_session.query(Resource).filter_by(
            exam_board="AQA", subject="Biology", document_type="MarkScheme"
        ).first()
        assert r2.id in related_ids

    def test_get_resource_includes_download_url(self, test_client, db_session):
        """Resource detail includes a download_url field."""
        resource = db_session.query(Resource).first()
        resp = test_client.get(f"/api/catalogue/{resource.id}")
        data = resp.json()
        assert "download_url" in data
