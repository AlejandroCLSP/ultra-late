"""
tests/test_fixture_purge.py — Tests for fixture purge endpoint.

Phase 15: Verify DELETE /api/admin/fixtures.
"""
import pytest
from fastapi.testclient import TestClient


def test_fixture_purge_requires_admin_role(client: "TestClient"):
    """Unauthenticated DELETE /api/admin/fixtures returns 401."""
    response = client.delete("/api/admin/fixtures")
    assert response.status_code == 401
