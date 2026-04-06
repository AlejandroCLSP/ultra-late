"""
tests/test_auth_auto_admin.py — Tests for auto-admin first-user promotion.

Phase 15: Verify the first registered user gets Administrator role automatically.
"""
import pytest
from fastapi.testclient import TestClient


def test_first_user_registration_works(client: "TestClient"):
    """First user can register successfully."""
    response = client.post("/api/auth/register", json={
        "username": "firstuser",
        "email": "first@example.com",
        "password": "password123",
        "role": "Student",
    })
    assert response.status_code == 201


def test_first_user_gets_administrator_role(client: "TestClient"):
    """First registered user gets Administrator role even if Student was requested."""
    response = client.post("/api/auth/register", json={
        "username": "adminuser",
        "email": "admin@example.com",
        "password": "password123",
        "role": "Student",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "Administrator"
    assert data.get("was_auto_promoted") is True
