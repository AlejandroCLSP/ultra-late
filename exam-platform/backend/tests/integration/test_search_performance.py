"""
tests/integration/test_search_performance.py — Performance tests for search at scale.

Goal: Verify that search remains within acceptable response times under load.

Note: These tests use synthetic in-memory data and time actual query execution.
Full load testing with 200K resources / 10M questions requires a dedicated
performance environment. These tests cover the core query patterns and
verify sub-second response at smaller scale (5K resources, 50K questions).

For true at-scale validation, run with the dedicated load test harness
(see DEPLOYMENT.md for instructions).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.resource import Resource
from app.models.question import Question


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def perf_db() -> Generator[Session, None, None]:
    """Module-scoped in-memory DB with synthetic data loaded once."""
    engine = create_engine(
        "sqlite:///file:perf_test_search?mode=memory&cache=shared&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    PerfSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        db = PerfSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    session = PerfSession()

    # Seed 5,000 resources
    RESOURCE_COUNT = 5_000
    boards = ["AQA", "OCR", "Edexcel"]
    subjects = ["Biology", "Chemistry", "Physics", "Economics", "History", "Mathematics"]
    levels = ["A_LEVEL", "GCSE", "AS_LEVEL"]

    resources = []
    for i in range(RESOURCE_COUNT):
        board = boards[i % len(boards)]
        subject = subjects[i % len(subjects)]
        level = levels[i % len(levels)]
        r = Resource(
            title=f"{board} {subject} Paper {i}",
            original_filename=f"paper_{i}.pdf",
            exam_board=board,
            subject=subject,
            qualification_level=level,
            year=2020 + (i % 4),
            session="MayJune",
            document_type="PastPaper",
            source_url=f"https://example.com/paper_{i}.pdf",
            segment="Public",
            file_hash=f"hash_{i:08d}",
            availability_status="Available",
            extraction_status="Pending",
            metadata_confidence=0.9,
        )
        resources.append(r)

    session.bulk_save_objects(resources)
    session.commit()

    # Seed 50,000 questions (10 per resource)
    QUESTION_COUNT = 50_000
    questions = []
    for i in range(QUESTION_COUNT):
        questions.append(
            Question(
                source_resource_id=(i % RESOURCE_COUNT) + 1,
                question_number=str((i % 10) + 1),
                question_stem=f"Question text {i}: analyse the impact of economic factors on markets.",
                question_type="Structured",
                marks=(i % 6) + 1,
                extraction_confidence=0.85,
                is_flagged_for_review=False,
                review_status="AdminApproved",
                mark_scheme_status="Paired",
            )
        )

    # Batch insert in chunks to avoid memory pressure
    CHUNK_SIZE = 5_000
    for chunk_start in range(0, QUESTION_COUNT, CHUNK_SIZE):
        session.bulk_save_objects(questions[chunk_start:chunk_start + CHUNK_SIZE])
        session.commit()

    yield session

    session.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="module")
def perf_client(perf_db) -> TestClient:
    return TestClient(app)


# ---------------------------------------------------------------------------
# Catalogue search performance
# ---------------------------------------------------------------------------

class TestCatalogueSearchPerformance:
    """Verify catalogue search responds within 1 second on synthetic data."""

    CATALOGUE_THRESHOLD_SECONDS = 1.0

    def test_catalogue_list_no_filter(self, perf_client: TestClient) -> None:
        """GET /api/catalogue (no filter) must respond in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/catalogue/search?page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.CATALOGUE_THRESHOLD_SECONDS, (
            f"Catalogue list took {elapsed:.3f}s (threshold: {self.CATALOGUE_THRESHOLD_SECONDS}s)"
        )

    def test_catalogue_filter_by_board(self, perf_client: TestClient) -> None:
        """Catalogue filtered by board responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/catalogue/search?board=AQA&page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.CATALOGUE_THRESHOLD_SECONDS, (
            f"Board-filtered catalogue took {elapsed:.3f}s"
        )

    def test_catalogue_filter_by_subject(self, perf_client: TestClient) -> None:
        """Catalogue filtered by subject responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/catalogue/search?subject=Economics&page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.CATALOGUE_THRESHOLD_SECONDS, (
            f"Subject-filtered catalogue took {elapsed:.3f}s"
        )

    def test_catalogue_multiple_filters(self, perf_client: TestClient) -> None:
        """Catalogue with combined filters responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get(
            "/api/catalogue/search?board=AQA&subject=Biology&qualification_level=A_Level&page_size=20"
        )
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.CATALOGUE_THRESHOLD_SECONDS, (
            f"Multi-filter catalogue took {elapsed:.3f}s"
        )


# ---------------------------------------------------------------------------
# Question search performance
# ---------------------------------------------------------------------------

class TestQuestionSearchPerformance:
    """Verify question search responds within 1 second on synthetic data."""

    QUESTION_THRESHOLD_SECONDS = 1.0

    def test_question_list_no_filter(self, perf_client: TestClient) -> None:
        """GET /api/questions (no filter) must respond in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/questions?page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.QUESTION_THRESHOLD_SECONDS, (
            f"Question list took {elapsed:.3f}s"
        )

    def test_question_filter_by_board(self, perf_client: TestClient) -> None:
        """Question search filtered by board responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/questions?board=AQA&page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.QUESTION_THRESHOLD_SECONDS, (
            f"Board-filtered question search took {elapsed:.3f}s"
        )

    def test_question_filter_by_type(self, perf_client: TestClient) -> None:
        """Question search filtered by type responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/questions?question_type=Structured&page_size=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.QUESTION_THRESHOLD_SECONDS, (
            f"Type-filtered question search took {elapsed:.3f}s"
        )

    def test_question_count_query(self, perf_client: TestClient) -> None:
        """Question count query responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/questions?board=AQA&page_size=1")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.QUESTION_THRESHOLD_SECONDS, (
            f"Question count took {elapsed:.3f}s"
        )


# ---------------------------------------------------------------------------
# Admin dashboard performance
# ---------------------------------------------------------------------------

class TestAdminDashboardPerformance:
    """Admin dashboard aggregate counts must be fast."""

    ADMIN_THRESHOLD_SECONDS = 2.0

    def test_admin_dashboard_response_time(self, perf_client: TestClient) -> None:
        """GET /api/admin/dashboard responds in < 2s with 50K questions."""
        start = time.perf_counter()
        resp = perf_client.get("/api/admin/dashboard")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < self.ADMIN_THRESHOLD_SECONDS, (
            f"Admin dashboard took {elapsed:.3f}s"
        )

    def test_resource_review_queue_performance(self, perf_client: TestClient) -> None:
        """Resource review queue query responds in < 1s."""
        start = time.perf_counter()
        resp = perf_client.get("/api/admin/review/resources?limit=20")
        elapsed = time.perf_counter() - start

        assert resp.status_code == 200
        assert elapsed < 1.0, f"Review queue took {elapsed:.3f}s"


# ---------------------------------------------------------------------------
# Concurrent-style performance (sequential, but measures repeated access)
# ---------------------------------------------------------------------------

class TestRepeatedAccessPerformance:
    """Simulate multiple sequential requests to measure steady-state performance."""

    def test_catalogue_repeated_10_times(self, perf_client: TestClient) -> None:
        """10 repeated catalogue requests all complete under 1s each."""
        times = []
        for _ in range(10):
            start = time.perf_counter()
            resp = perf_client.get("/api/catalogue/search?page_size=20")
            elapsed = time.perf_counter() - start
            times.append(elapsed)
            assert resp.status_code == 200

        avg_time = sum(times) / len(times)
        max_time = max(times)
        assert max_time < 1.0, (
            f"Slowest of 10 catalogue requests: {max_time:.3f}s "
            f"(average: {avg_time:.3f}s)"
        )

    def test_question_search_repeated_10_times(self, perf_client: TestClient) -> None:
        """10 repeated question search requests all complete under 1s each."""
        times = []
        for _ in range(10):
            start = time.perf_counter()
            resp = perf_client.get("/api/questions?page_size=20")
            elapsed = time.perf_counter() - start
            times.append(elapsed)
            assert resp.status_code == 200

        avg_time = sum(times) / len(times)
        max_time = max(times)
        assert max_time < 1.0, (
            f"Slowest of 10 question requests: {max_time:.3f}s "
            f"(average: {avg_time:.3f}s)"
        )
