"""
tests/test_system_config.py — Tests for system config endpoints.

Phase 15: Verify GET/PUT /api/admin/system-config.
"""
import pytest
from fastapi.testclient import TestClient


def test_system_config_requires_admin_role(client: "TestClient"):
    """Unauthenticated GET /api/admin/system-config returns 401."""
    response = client.get("/api/admin/system-config")
    assert response.status_code == 401
