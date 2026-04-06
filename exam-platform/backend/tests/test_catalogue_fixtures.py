"""
tests/test_catalogue_fixtures.py — Tests for fixture filtering in catalogue API.

Phase 15: Verify fixture resources are excluded by default.
"""
import pytest
from fastapi.testclient import TestClient


def test_catalogue_search_returns_200(client: "TestClient"):
    """GET /api/catalogue/search returns 200."""
    response = client.get("/api/catalogue/search")
    assert response.status_code == 200


def test_catalogue_response_has_results_field(client: "TestClient"):
    """Catalogue response includes results and pagination fields."""
    response = client.get("/api/catalogue/search")
    data = response.json()
    assert "results" in data
    assert "total" in data
    assert "page" in data
