"""
tests/test_system_status.py — Tests for GET /api/system/status endpoint.

Phase 15: Verify system status endpoint returns correct data.
"""
import pytest
from fastapi.testclient import TestClient


def test_system_status_endpoint_exists(client: "TestClient"):
    """GET /api/system/status returns 200."""
    response = client.get("/api/system/status")
    assert response.status_code == 200


def test_system_status_first_run_empty_db(client: "TestClient"):
    """Empty DB returns is_first_run=True, has_admin_user=False."""
    response = client.get("/api/system/status")
    data = response.json()
    assert data["is_first_run"] is True
    assert data["has_admin_user"] is False
    assert data["total_users"] == 0


def test_system_status_schema_fields(client: "TestClient"):
    """Response includes all required schema fields."""
    response = client.get("/api/system/status")
    data = response.json()
    required_fields = [
        "is_first_run",
        "has_admin_user",
        "has_real_resources",
        "total_users",
        "total_resources",
        "fixture_resource_count",
        "real_resource_count",
        "total_questions",
        "reviewed_question_count",
        "paper_count",
        "distinct_subjects",
    ]
    for field in required_fields:
        assert field in data, f"Missing field: {field}"
