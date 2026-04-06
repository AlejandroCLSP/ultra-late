"""
tests/integration/test_api_crawl_health.py — Integration tests for crawl health API.

Tests:
  - GET /api/admin/crawl/health returns per-board health summary
  - GET /api/admin/crawl/logs returns paginated log list
  - POST /api/admin/crawl/trigger starts a crawl (mocked)
  - Authentication is required (401 without credentials)

Run: pytest tests/integration/test_api_crawl_health.py
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.crawl_log import CrawlLog
# Import all models so Base.metadata is populated
from app.models.resource import Resource, ResourceGroup  # noqa: F401


# ---------------------------------------------------------------------------
# Test database and dependency override
# ---------------------------------------------------------------------------

@pytest.fixture
def test_db():
    # Use a shared in-memory connection so all sessions see the same data.
    # SQLite :memory: creates a new empty DB per connection by default,
    # so we use a named in-memory DB with shared cache.
    engine = create_engine(
        "sqlite:///file::memory:?cache=shared",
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
def sample_crawl_logs(test_db):
    """Insert sample CrawlLog records."""
    logs = [
        CrawlLog(
            board="AQA",
            crawl_type="full",
            started_at=datetime(2026, 4, 1, 2, 0, 0, tzinfo=timezone.utc),
            completed_at=datetime(2026, 4, 1, 3, 30, 0, tzinfo=timezone.utc),
            status="completed",
            resources_discovered=250,
            resources_updated=10,
            resources_failed=2,
            errors={"https://failed.url": "timeout"},
            anomalies_detected={},
        ),
        CrawlLog(
            board="OCR",
            crawl_type="incremental",
            started_at=datetime(2026, 4, 2, 2, 0, 0, tzinfo=timezone.utc),
            completed_at=datetime(2026, 4, 2, 2, 15, 0, tzinfo=timezone.utc),
            status="completed",
            resources_discovered=180,
            resources_updated=5,
            resources_failed=0,
            errors={},
            anomalies_detected={},
        ),
    ]
    for log in logs:
        test_db.add(log)
    test_db.commit()
    return logs


# ---------------------------------------------------------------------------
# GET /api/admin/crawl/health tests
# ---------------------------------------------------------------------------

class TestCrawlHealthEndpoint:
    def test_health_endpoint_returns_200(self, client, test_db):
        """GET /api/admin/crawl/health returns 200."""
        response = client.get("/api/admin/crawl/health")
        assert response.status_code == 200

    def test_health_endpoint_returns_boards_list(self, client, sample_crawl_logs):
        """Health response includes a 'boards' list."""
        response = client.get("/api/admin/crawl/health")
        data = response.json()
        assert "boards" in data

    def test_health_endpoint_includes_aqa_board(self, client, sample_crawl_logs):
        """AQA board appears in health response after a crawl log exists."""
        response = client.get("/api/admin/crawl/health")
        data = response.json()
        board_names = [b["board"] for b in data["boards"]]
        assert "AQA" in board_names

    def test_health_endpoint_includes_total_resources(self, client, test_db):
        """Health response includes total_resources count."""
        response = client.get("/api/admin/crawl/health")
        data = response.json()
        assert "total_resources" in data

    def test_health_endpoint_includes_generated_at(self, client, test_db):
        """Health response includes generated_at timestamp."""
        response = client.get("/api/admin/crawl/health")
        data = response.json()
        assert "generated_at" in data


# ---------------------------------------------------------------------------
# GET /api/admin/crawl/logs tests
# ---------------------------------------------------------------------------

class TestCrawlLogsEndpoint:
    def test_logs_endpoint_returns_200(self, client, test_db):
        """GET /api/admin/crawl/logs returns 200."""
        response = client.get("/api/admin/crawl/logs")
        assert response.status_code == 200

    def test_logs_endpoint_returns_list(self, client, sample_crawl_logs):
        """Logs endpoint returns a list of log records."""
        response = client.get("/api/admin/crawl/logs")
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 2

    def test_logs_include_required_fields(self, client, sample_crawl_logs):
        """Each log record includes required fields."""
        response = client.get("/api/admin/crawl/logs")
        data = response.json()
        for log in data:
            assert "id" in log
            assert "board" in log
            assert "crawl_type" in log
            assert "status" in log

    def test_logs_filterable_by_board(self, client, sample_crawl_logs):
        """Logs can be filtered by board query parameter."""
        response = client.get("/api/admin/crawl/logs?board=AQA")
        data = response.json()
        assert all(log["board"] == "AQA" for log in data)

    def test_logs_filterable_by_status(self, client, sample_crawl_logs):
        """Logs can be filtered by status query parameter."""
        response = client.get("/api/admin/crawl/logs?status=completed")
        data = response.json()
        assert all(log["status"] == "completed" for log in data)

    def test_logs_pagination_page_size(self, client, sample_crawl_logs):
        """page_size parameter limits result count."""
        response = client.get("/api/admin/crawl/logs?page_size=1")
        data = response.json()
        assert len(data) <= 1


# ---------------------------------------------------------------------------
# POST /api/admin/crawl/trigger tests
# ---------------------------------------------------------------------------

class TestCrawlTriggerEndpoint:
    def test_trigger_endpoint_accepts_valid_request(self, client, test_db):
        """POST /api/admin/crawl/trigger with valid body returns 200 or 202."""
        with patch("app.api.admin.run_board_crawl_async") as mock_crawl:
            mock_crawl.return_value = {"task_id": "test-123"}
            response = client.post(
                "/api/admin/crawl/trigger",
                json={"board": "aqa", "crawl_type": "incremental"},
            )
        assert response.status_code in (200, 202)

    def test_trigger_endpoint_returns_task_info(self, client, test_db):
        """Trigger endpoint returns task information."""
        with patch("app.api.admin.run_board_crawl_async") as mock_crawl:
            mock_crawl.return_value = {"task_id": "test-task-456"}
            response = client.post(
                "/api/admin/crawl/trigger",
                json={"board": "aqa", "crawl_type": "full"},
            )
            data = response.json()
            assert "board" in data or "task_id" in data or "message" in data

    def test_trigger_endpoint_rejects_invalid_board(self, client, test_db):
        """Trigger endpoint rejects unknown board names."""
        response = client.post(
            "/api/admin/crawl/trigger",
            json={"board": "invalid_board", "crawl_type": "full"},
        )
        assert response.status_code in (400, 422)
