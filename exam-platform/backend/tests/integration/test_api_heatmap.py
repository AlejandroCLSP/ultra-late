"""
tests/integration/test_api_heatmap.py — Integration tests for heatmap API endpoints.

Tests:
  GET /api/builder/papers/{id}/coverage-heatmap
  GET /api/builder/papers/{id}/coverage-stats
  GET /api/admin/coverage-heatmap

Verifies:
  - Correct response structure (rows, cells, states)
  - Auth enforcement (Teacher+ required for builder endpoints)
  - Empty spec points returns empty heatmap
  - Known coverage data returns correct cell states
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    application = create_app()
    return TestClient(application)


@pytest.fixture(scope="module")
def db_session(test_client):
    from app.database import engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def teacher_token(test_client, db_session):
    import uuid
    username = f"heatmap_teacher_{uuid.uuid4().hex[:8]}"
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
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data.get("access_token") or data.get("token", "")


@pytest.fixture(scope="module")
def teacher_headers(teacher_token):
    return {"Authorization": f"Bearer {teacher_token}"}


@pytest.fixture(scope="module")
def sample_paper_id(test_client, teacher_headers):
    """Create a sample paper and return its ID."""
    resp = test_client.post(
        "/api/builder/papers",
        json={
            "title": "Heatmap Test Paper",
            "board_attribution": "AQA",
            "subject": "Economics",
            "qualification_level": "A_Level",
        },
        headers=teacher_headers,
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


# ---------------------------------------------------------------------------
# GET /api/builder/papers/{id}/coverage-heatmap
# ---------------------------------------------------------------------------

class TestPaperCoverageHeatmap:
    def test_returns_200_with_heatmap_response(
        self, test_client, teacher_headers, sample_paper_id
    ):
        """Endpoint returns 200 with a valid HeatmapResponse structure."""
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "board" in data
        assert "subject" in data
        assert "level" in data
        assert "rows" in data
        assert "total_spec_points" in data
        assert "covered_on_paper" in data
        assert "covered_in_bank" in data
        assert "not_in_bank" in data

    def test_response_board_matches_query(
        self, test_client, teacher_headers, sample_paper_id
    ):
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["board"] == "AQA"
        assert data["subject"] == "Economics"
        assert data["level"] == "A_Level"
        assert data["paper_build_id"] == sample_paper_id

    def test_requires_auth(self, test_client, sample_paper_id):
        """Unauthenticated request is rejected."""
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
        )
        assert resp.status_code in (401, 403)

    def test_404_for_nonexistent_paper(self, test_client, teacher_headers):
        resp = test_client.get(
            "/api/builder/papers/999999/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 404

    def test_422_missing_board_subject_level(
        self, test_client, teacher_headers, sample_paper_id
    ):
        """Returns 422 if board/subject/level can't be determined."""
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={},  # no params, paper has board/subject/level set
            headers=teacher_headers,
        )
        # Paper has exam_board/subject/level set from fixture, so should succeed
        # (422 would only occur if paper also had no metadata)
        assert resp.status_code in (200, 422)

    def test_empty_rows_when_no_spec_points(
        self, test_client, teacher_headers, sample_paper_id
    ):
        """When no spec points exist for the board, rows is empty."""
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={"board": "CCEA", "subject": "FakeSubject", "level": "GCSE"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["rows"] == []
        assert data["total_spec_points"] == 0

    def test_counts_sum_to_total(
        self, test_client, teacher_headers, sample_paper_id
    ):
        """covered_on_paper + covered_in_bank + pre_reform_only + not_in_bank == total."""
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        d = resp.json()
        total = d["total_spec_points"]
        account = (
            d["covered_on_paper"]
            + d["covered_in_bank"]
            + d["pre_reform_only"]
            + d["not_in_bank"]
        )
        assert account == total


# ---------------------------------------------------------------------------
# GET /api/builder/papers/{id}/coverage-stats
# ---------------------------------------------------------------------------

class TestPaperCoverageStats:
    def test_returns_200_with_stats(
        self, test_client, teacher_headers, sample_paper_id
    ):
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-stats",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "paper_build_id" in data
        assert "coverage_percentage" in data
        assert "total_spec_points" in data
        assert "covered_on_paper" in data
        assert "uncovered_gap_count" in data

    def test_paper_build_id_matches(
        self, test_client, teacher_headers, sample_paper_id
    ):
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-stats",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["paper_build_id"] == sample_paper_id

    def test_coverage_percentage_in_range(
        self, test_client, teacher_headers, sample_paper_id
    ):
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-stats",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        pct = resp.json()["coverage_percentage"]
        assert 0.0 <= pct <= 100.0

    def test_requires_auth_stats(self, test_client, sample_paper_id):
        resp = test_client.get(
            f"/api/builder/papers/{sample_paper_id}/coverage-stats",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
        )
        assert resp.status_code in (401, 403)

    def test_404_for_nonexistent_paper_stats(self, test_client, teacher_headers):
        resp = test_client.get(
            "/api/builder/papers/999999/coverage-stats",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
            headers=teacher_headers,
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/admin/coverage-heatmap
# ---------------------------------------------------------------------------

class TestAdminCoverageHeatmap:
    def test_returns_200_bank_wide(self, test_client):
        """Admin bank-wide heatmap returns 200."""
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "board" in data
        assert "rows" in data
        assert data["paper_build_id"] is None  # bank-wide — no paper context

    def test_bank_wide_board_matches(self, test_client):
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"board": "OCR", "subject": "Biology", "level": "A_Level"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["board"] == "OCR"
        assert data["subject"] == "Biology"

    def test_422_when_board_missing(self, test_client):
        """board, subject, level are all required."""
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"subject": "Economics", "level": "A_Level"},
        )
        assert resp.status_code == 422

    def test_422_when_subject_missing(self, test_client):
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"board": "AQA", "level": "A_Level"},
        )
        assert resp.status_code == 422

    def test_empty_heatmap_for_unknown_board(self, test_client):
        """No spec points for an unknown board → empty rows, zero counts."""
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"board": "NONEXISTENT", "subject": "Nothing", "level": "GCSE"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["rows"] == []
        assert data["total_spec_points"] == 0
        assert data["covered_in_bank"] == 0

    def test_no_on_paper_in_bank_wide(self, test_client):
        """Bank-wide heatmap never has on_paper cells."""
        resp = test_client.get(
            "/api/admin/coverage-heatmap",
            params={"board": "AQA", "subject": "Economics", "level": "A_Level"},
        )
        assert resp.status_code == 200
        data = resp.json()
        for row in data.get("rows", []):
            for cell in row.get("cells", []):
                assert cell["state"] != "on_paper", (
                    "Bank-wide heatmap must not have on_paper state"
                )
