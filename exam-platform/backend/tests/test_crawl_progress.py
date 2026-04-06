"""
tests/test_crawl_progress.py — Tests for crawl progress endpoint.

Phase 15: Verify GET /api/admin/crawl/{crawl_id}/progress.
"""
import pytest
from fastapi.testclient import TestClient


def test_crawl_progress_returns_404_for_invalid_id(admin_client: "TestClient"):
    """Non-existent crawl_id returns 404."""
    response = admin_client.get("/api/admin/crawl/999999/progress")
    assert response.status_code == 404
