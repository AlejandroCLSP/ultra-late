"""
app/schemas/student_profile.py — Pydantic schemas for StudentProfile API.

StudentProfileCreate    — request body for POST /api/students
StudentProfileUpdate    — request body for PUT /api/students/{id}
StudentProfileResponse  — response for a student profile

StudentProfile records are owned by teacher/tutor users and used to track
which questions have been used with individual students (Phase 12 usage tracking).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class StudentProfileCreate(BaseModel):
    """Request body for creating a new student profile."""
    student_name: str = Field(..., min_length=1, max_length=200, description="Student display name")


class StudentProfileUpdate(BaseModel):
    """Request body for updating a student profile."""
    student_name: str = Field(..., min_length=1, max_length=200)


# ---------------------------------------------------------------------------
# Response schema
# ---------------------------------------------------------------------------

class StudentProfileResponse(BaseModel):
    """Response schema for a student profile."""
    id: int
    user_id: int
    student_name: str
    created_at: datetime

    model_config = {"from_attributes": True}
