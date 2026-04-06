"""
tests/test_auth_setup.py — Tests for POST /api/auth/setup endpoint.

Phase 15: Verify the first-run admin setup endpoint.
"""
import pytest
from fastapi.testclient import TestClient


def test_setup_endpoint_exists(client: "TestClient"):
    """POST /api/auth/setup returns 201 or 409 (not 404)."""
    response = client.post("/api/auth/setup", json={
        "username": "admin",
        "email": "admin@example.com",
        "password": "password123",
    })
    assert response.status_code in (201, 409)


def test_setup_creates_admin_when_no_admin_exists(client: "TestClient"):
    """POST /api/auth/setup returns 201 and Administrator role on empty DB."""
    response = client.post("/api/auth/setup", json={
        "username": "admin",
        "email": "admin@example.com",
        "password": "password123",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "Administrator"


def test_setup_validates_short_username(client: "TestClient"):
    """Short username returns 422."""
    response = client.post("/api/auth/setup", json={
        "username": "ab",
        "email": "admin@example.com",
        "password": "password123",
    })
    assert response.status_code == 422


def test_setup_validates_bad_email(client: "TestClient"):
    """Invalid email returns 422."""
    response = client.post("/api/auth/setup", json={
        "username": "admin",
        "email": "not-an-email",
        "password": "password123",
    })
    assert response.status_code == 422


def test_setup_validates_short_password(client: "TestClient"):
    """Short password returns 422."""
    response = client.post("/api/auth/setup", json={
        "username": "admin",
        "email": "admin@example.com",
        "password": "short",
    })
    assert response.status_code == 422
