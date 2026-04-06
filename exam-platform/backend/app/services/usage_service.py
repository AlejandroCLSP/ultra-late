"""
app/services/usage_service.py — Per-student usage tracking service.

Provides:
  - StudentProfile CRUD for teacher/tutor accounts
  - record_usage_for_student — records usage with student context
  - get_question_ids_used_with_student — returns IDs recently used with a student

Complements usage_tracker.py which handles the general (non-student) case.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import StudentProfile
from app.services.paper_builder.usage_tracker import (
    QuestionUsageRecord,
    get_question_ids_used_with_student,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# StudentProfile CRUD
# ---------------------------------------------------------------------------

def create_student_profile(
    db: Session,
    tutor_user_id: int,
    student_name: str,
) -> StudentProfile:
    """Create a student profile record for the given tutor.

    Args:
        db: Database session.
        tutor_user_id: User ID of the teacher who owns this profile.
        student_name: Display name of the student.

    Returns:
        Persisted StudentProfile ORM object.
    """
    profile = StudentProfile(
        user_id=tutor_user_id,
        student_name=student_name,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    logger.info(
        "Created StudentProfile id=%s name=%r tutor=%s",
        profile.id, student_name, tutor_user_id,
    )
    return profile


def list_students(db: Session, tutor_user_id: int) -> list[StudentProfile]:
    """Return all StudentProfiles managed by the given tutor.

    Args:
        db: Database session.
        tutor_user_id: Requesting tutor's user ID.

    Returns:
        List of StudentProfile ORM objects ordered by student_name.
    """
    return (
        db.query(StudentProfile)
        .filter(StudentProfile.user_id == tutor_user_id)
        .order_by(StudentProfile.student_name)
        .all()
    )


def get_student_profile(
    db: Session,
    student_id: int,
    tutor_user_id: int,
) -> StudentProfile:
    """Fetch a StudentProfile by ID, verifying ownership.

    Args:
        db: Database session.
        student_id: Primary key of the StudentProfile.
        tutor_user_id: Requesting tutor's user ID (must be owner).

    Returns:
        StudentProfile ORM object.

    Raises:
        HTTPException 404: If not found or wrong owner.
    """
    profile = db.get(StudentProfile, student_id)
    if profile is None or profile.user_id != tutor_user_id:
        raise HTTPException(
            status_code=404,
            detail=f"Student {student_id} not found.",
        )
    return profile


def update_student_profile(
    db: Session,
    student_id: int,
    tutor_user_id: int,
    student_name: str,
) -> StudentProfile:
    """Update the name of a student profile (owner only).

    Args:
        db: Database session.
        student_id: Primary key of the StudentProfile.
        tutor_user_id: Requesting tutor's user ID (must be owner).
        student_name: New display name.

    Returns:
        Updated StudentProfile ORM object.

    Raises:
        HTTPException 404: If not found or wrong owner.
    """
    profile = get_student_profile(db, student_id, tutor_user_id)
    profile.student_name = student_name
    db.commit()
    db.refresh(profile)
    logger.info("Updated StudentProfile id=%s name=%r", student_id, student_name)
    return profile


def delete_student_profile(
    db: Session,
    student_id: int,
    tutor_user_id: int,
) -> None:
    """Delete a student profile (owner only).

    Args:
        db: Database session.
        student_id: Primary key of the StudentProfile.
        tutor_user_id: Requesting tutor's user ID (must be owner).

    Raises:
        HTTPException 404: If not found or wrong owner.
    """
    profile = get_student_profile(db, student_id, tutor_user_id)
    db.delete(profile)
    db.commit()
    logger.info("Deleted StudentProfile id=%s tutor=%s", student_id, tutor_user_id)


# ---------------------------------------------------------------------------
# Per-student usage recording
# ---------------------------------------------------------------------------

def record_usage_for_student(
    db: Session,
    paper_id: int,
    user_id: int,
    student_profile_id: int,
) -> list[QuestionUsageRecord]:
    """Record usage of all questions in a paper with a student context.

    Delegates to record_usage with student_profile_id set so that the
    per-student filter can later exclude these questions.

    Args:
        db: Database session.
        paper_id: PaperBuild ID.
        user_id: Teacher user ID.
        student_profile_id: StudentProfile ID to associate with these records.

    Returns:
        List of created QuestionUsageRecord objects.
    """
    from app.services.paper_builder.usage_tracker import record_usage
    return record_usage(
        db=db,
        paper_id=paper_id,
        user_id=user_id,
        student_profile_id=student_profile_id,
    )


# Re-export for convenience
__all__ = [
    "create_student_profile",
    "list_students",
    "get_student_profile",
    "update_student_profile",
    "delete_student_profile",
    "record_usage_for_student",
    "get_question_ids_used_with_student",
]
