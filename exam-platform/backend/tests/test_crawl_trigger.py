"""
tests/test_crawl_trigger.py — Tests for extended crawl trigger endpoint.

Phase 15: Verify POST /api/admin/crawl/trigger with subject-level selection.
"""
import pytest
from fastapi.testclient import TestClient


def test_crawl_trigger_validates_crawl_type(admin_client: "TestClient"):
    """Invalid crawl_type returns 400."""
    response = admin_client.post("/api/admin/crawl/trigger", json={
        "board": "aqa",
        "crawl_type": "invalid_type",
    })
    assert response.status_code == 400


def test_crawl_trigger_rejects_unsupported_board(admin_client: "TestClient"):
    """Unknown board returns 400."""
    response = admin_client.post("/api/admin/crawl/trigger", json={
        "board": "unknown_board",
        "crawl_type": "incremental",
    })
    assert response.status_code == 400
