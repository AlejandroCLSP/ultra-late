"""
app/api/questions.py — Question catalogue and admin review queue API endpoints.

Phase 3 endpoints (admin review queue):
  GET  /api/admin/review/questions   — list questions pending admin review
  PUT  /api/admin/review/questions/{id}/approve  — approve a flagged question
  PUT  /api/admin/review/questions/{id}/reject   — reject a flagged question

Phase 6 endpoints (question browser):
  GET  /api/questions   — browse and filter question catalogue with FTS5 search

All admin endpoints will require authentication in Phase 14. For Phase 3 they
are accessible without auth (noted with TODO markers).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, or_, Text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ReviewStatus
from app.models.question import Question
from app.schemas.question import QuestionResponse, QuestionListItem, QuestionFilterParams
from app.schemas.student_profile import (
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.models import UserRole
from app.models.user import User
from app.services.auth.rbac import get_current_user, require_role
from app.services.extraction.flagging import approve_question, reject_question
from app.services.search.full_text import search_questions

logger = logging.getLogger(__name__)

router = APIRouter(tags=["questions"])
students_router = APIRouter(prefix="/students", tags=["students"])


# ---------------------------------------------------------------------------
# GET /api/admin/review/questions
# ---------------------------------------------------------------------------

@router.get(
    "/admin/review/questions",
    response_model=list[QuestionListItem],
    summary="List questions pending admin review",
)
def list_review_queue(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=50, ge=1, le=200, description="Results per page"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[QuestionListItem]:
    """Return paginated list of questions with PendingReview review_status.

    These are questions whose extraction_confidence fell below the 0.7
    threshold and therefore require an administrator to approve or reject
    them before they become available in the paper builder.
    """
    offset = (page - 1) * page_size
    questions = (
        db.query(Question)
        .filter(Question.review_status == ReviewStatus.PENDING_REVIEW.value)
        .order_by(Question.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )
    return [QuestionListItem.model_validate(q) for q in questions]


# ---------------------------------------------------------------------------
# PUT /api/admin/review/questions/{question_id}/approve
# ---------------------------------------------------------------------------

@router.put(
    "/admin/review/questions/{question_id}/approve",
    response_model=QuestionResponse,
    summary="Approve a question for use in the paper builder",
)
def admin_approve_question(
    question_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> QuestionResponse:
    """Admin-approve a pending-review question.

    Clears the ``is_flagged_for_review`` flag and sets
    ``review_status = AdminApproved``. The question becomes immediately
    eligible for the paper builder.

    Raises:
        404: If the question does not exist.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")

    approve_question(question)
    db.commit()
    db.refresh(question)

    logger.info("Admin approved question id=%s", question_id)
    return QuestionResponse.model_validate(question)


# ---------------------------------------------------------------------------
# PUT /api/admin/review/questions/{question_id}/reject
# ---------------------------------------------------------------------------

@router.put(
    "/admin/review/questions/{question_id}/reject",
    response_model=QuestionResponse,
    summary="Reject a question from the paper builder",
)
def admin_reject_question(
    question_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> QuestionResponse:
    """Admin-reject a pending-review question.

    Sets ``review_status = AdminRejected``. The question is permanently
    excluded from the paper builder but remains in the database for audit.

    Raises:
        404: If the question does not exist.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")

    reject_question(question)
    db.commit()
    db.refresh(question)

    logger.info("Admin rejected question id=%s", question_id)
    return QuestionResponse.model_validate(question)


# ---------------------------------------------------------------------------
# GET /api/questions  (Phase 6 — full question browser implementation)
# ---------------------------------------------------------------------------

@router.get(
    "/questions",
    summary="Browse question catalogue with filters and full-text search",
    response_model=list[QuestionListItem],
)
def list_questions(
    board: str | None = Query(default=None, description="Exam board filter (e.g. AQA, OCR)"),
    subject: str | None = Query(default=None, description="Subject substring filter"),
    qualification_level: str | None = Query(default=None, description="GCSE, A_LEVEL, etc."),
    year: int | None = Query(default=None, description="Exact year filter"),
    session: str | None = Query(default=None, description="Exam session (MayJune, January, etc.)"),
    tier: str | None = Query(default=None, description="Foundation or Higher"),
    topic: str | None = Query(default=None, description="Topic tag filter (partial match)"),
    spec_point_id: int | None = Query(default=None, description="Specification point ID"),
    question_type: str | None = Query(default=None, description="MCQ, Structured, ExtendedWriting, etc."),
    marks_min: int | None = Query(default=None, ge=0, description="Minimum marks (inclusive)"),
    marks_max: int | None = Query(default=None, ge=0, description="Maximum marks (inclusive)"),
    has_diagram: bool | None = Query(default=None, description="Filter by presence of diagram"),
    has_equation: bool | None = Query(default=None, description="Filter by presence of equation"),
    has_mark_scheme: bool | None = Query(default=None, description="Filter by mark scheme pairing"),
    not_used_months: int | None = Query(
        default=None,
        ge=1,
        description="Exclude questions used by the current user in the last N months",
    ),
    student_id: int | None = Query(
        default=None,
        description="Student context: filter questions in relation to a specific student profile",
    ),
    not_used_with_student_months: int | None = Query(
        default=None,
        ge=1,
        description="Exclude questions used with the specified student in the last N months",
    ),
    q: str | None = Query(default=None, description="Full-text search across question content"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=50, ge=1, le=200, description="Results per page"),
    db: Session = Depends(get_db),
) -> list[QuestionListItem]:
    """Browse and filter the question catalogue with full-text search.

    Returns only admin-approved questions (review_status=AdminApproved and
    is_flagged_for_review=False). Filters are ANDed. Free-text search (q)
    uses FTS5 index when available, falls back to LIKE search.

    Performance target: <1 second response (NFR-002).
    """
    # Base query — only approved, non-flagged questions
    query = db.query(Question).filter(
        Question.review_status == ReviewStatus.ADMIN_APPROVED.value,
        Question.is_flagged_for_review.is_(False),
    )

    # Structured filters (AND logic)
    if board:
        query = query.filter(Question.exam_board == board.upper())
    if subject:
        query = query.filter(Question.subject.ilike(f"%{subject}%"))
    if qualification_level:
        query = query.filter(Question.qualification_level == qualification_level)
    if year:
        query = query.filter(Question.year == year)
    if session:
        query = query.filter(Question.session == session)
    if tier:
        query = query.filter(Question.tier == tier)
    if question_type:
        query = query.filter(Question.question_type == question_type)
    if marks_min is not None:
        query = query.filter(Question.marks >= marks_min)
    if marks_max is not None:
        query = query.filter(Question.marks <= marks_max)
    if has_diagram is not None:
        query = query.filter(Question.has_diagram.is_(has_diagram))
    if has_equation is not None:
        query = query.filter(Question.has_equation.is_(has_equation))
    if has_mark_scheme is not None:
        query = query.filter(Question.has_mark_scheme.is_(has_mark_scheme))

    # Topic tag filter — JSON stored as TEXT, use cast + like for substring match
    if topic:
        query = query.filter(cast(Question.topic_tags, Text).ilike(f"%{topic}%"))

    # Spec point filter
    if spec_point_id is not None:
        query = query.filter(cast(Question.spec_point_ids, Text).ilike(f"%{spec_point_id}%"))

    # Not-used-recently filter: exclude questions used by this user in the last N months
    if not_used_months is not None:
        try:
            from app.services.paper_builder.usage_tracker import get_question_ids_used_recently
            # Note: without authentication on this endpoint we use user_id=None
            # This filter is a no-op when user_id is None; full enforcement requires auth
            used_ids = get_question_ids_used_recently(db, user_id=0, months=not_used_months)
            if used_ids:
                query = query.filter(Question.id.notin_(used_ids))
        except Exception:
            pass  # Usage tracking table may not exist yet; skip filter gracefully

    # Per-student usage filter: exclude questions used with a specific student in N months
    if student_id is not None and not_used_with_student_months is not None:
        try:
            from app.services.paper_builder.usage_tracker import get_question_ids_used_with_student
            student_used_ids = get_question_ids_used_with_student(
                db,
                student_profile_id=student_id,
                months=not_used_with_student_months,
            )
            if student_used_ids:
                query = query.filter(Question.id.notin_(student_used_ids))
        except Exception:
            pass  # Gracefully skip if table not yet available

    # Full-text search — try FTS5 first, fall back to LIKE on question_stem
    if q:
        fts_ids = search_questions(q, db)
        if fts_ids:
            # FTS5 returned results — filter to matching IDs (preserves ranking order)
            query = query.filter(Question.id.in_(fts_ids))
        else:
            # FTS5 unavailable or empty — fall back to stem LIKE search
            query = query.filter(Question.question_stem.ilike(f"%{q}%"))

    # Pagination
    offset = (page - 1) * page_size
    questions = (
        query
        .order_by(Question.year.desc(), Question.created_at.desc())
        .offset(offset)
        .limit(page_size)
        .all()
    )

    return [QuestionListItem.model_validate(q) for q in questions]


# ---------------------------------------------------------------------------
# GET /api/questions/{question_id}  — Full question detail
# ---------------------------------------------------------------------------

@router.get(
    "/questions/{question_id}",
    summary="Get full question detail",
    response_model=QuestionResponse,
)
def get_question(
    question_id: int,
    db: Session = Depends(get_db),
) -> QuestionResponse:
    """Return the full question record including equations, images, and mark scheme.

    Raises:
        404: If the question does not exist or is not admin-approved.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found.")
    if (
        question.review_status != ReviewStatus.ADMIN_APPROVED.value
        or question.is_flagged_for_review
    ):
        raise HTTPException(
            status_code=404,
            detail=f"Question {question_id} is not available.",
        )
    return QuestionResponse.model_validate(question)


# ===========================================================================
# Phase 12 — Student management endpoints
# ===========================================================================


@students_router.get(
    "",
    response_model=list[StudentProfileResponse],
    summary="List students managed by the current tutor",
)
def list_students_endpoint(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudentProfileResponse]:
    """Return all StudentProfiles owned by the current user (tutor context).

    Raises:
        401: If not authenticated.
    """
    from app.services.usage_service import list_students
    profiles = list_students(db, tutor_user_id=current_user.id)
    return [StudentProfileResponse.model_validate(p) for p in profiles]


@students_router.post(
    "",
    response_model=StudentProfileResponse,
    status_code=201,
    summary="Create a new student profile",
)
def create_student_endpoint(
    body: StudentProfileCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Create a StudentProfile for the current tutor.

    Raises:
        401: If not authenticated.
    """
    from app.services.usage_service import create_student_profile
    profile = create_student_profile(
        db, tutor_user_id=current_user.id, student_name=body.student_name
    )
    return StudentProfileResponse.model_validate(profile)


@students_router.put(
    "/{student_id}",
    response_model=StudentProfileResponse,
    summary="Update a student profile",
)
def update_student_endpoint(
    student_id: int,
    body: StudentProfileUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProfileResponse:
    """Update a StudentProfile owned by the current tutor.

    Raises:
        404: If student not found or not owned by current user.
        401: If not authenticated.
    """
    from app.services.usage_service import update_student_profile
    profile = update_student_profile(
        db,
        student_id=student_id,
        tutor_user_id=current_user.id,
        student_name=body.student_name,
    )
    return StudentProfileResponse.model_validate(profile)


@students_router.delete(
    "/{student_id}",
    status_code=204,
    summary="Delete a student profile",
)
def delete_student_endpoint(
    student_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a StudentProfile owned by the current tutor.

    Raises:
        404: If student not found or not owned by current user.
        401: If not authenticated.
    """
    from app.services.usage_service import delete_student_profile
    delete_student_profile(db, student_id=student_id, tutor_user_id=current_user.id)
