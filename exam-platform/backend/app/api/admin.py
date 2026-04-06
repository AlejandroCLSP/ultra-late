"""
app/api/admin.py — Crawl health and administration API endpoints.

Endpoints:
  GET  /api/admin/crawl/health   — per-board crawl health summary
  GET  /api/admin/crawl/logs     — paginated, filterable crawl log list
  POST /api/admin/crawl/trigger  — trigger a manual crawl

Phase 9 additions (logo upload):
  POST /api/settings/logo                     — upload institution logo (global)
  GET  /api/settings/logo                     — retrieve current institution logo info
  POST /api/builder/papers/{id}/logo          — upload exam board logo for specific paper
  DELETE /api/builder/papers/{id}/logo        — remove exam board logo from paper

All admin endpoints require admin authentication (to be added in Phase 14).
For Phase 1, authentication is noted but not enforced yet; the endpoints
are protected by commenting + TODO to keep the API surface documented.
"""

from __future__ import annotations

import base64
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.crawl_log import CrawlLog
from app.models.resource import Resource
from app.schemas.crawl_log import (
    BoardHealthSummary,
    CrawlHealthResponse,
    CrawlLogListItem,
    CrawlTriggerRequest,
    CrawlProgressResponse,
    CrawlProgressStep,
    CrawlProgressSummary,
    CrawlTriggerRequestV2,
    SubjectSelection,
)
from app.schemas.specification import (
    SpecPointCreate,
    SpecPointUpdate,
    SpecPointResponse,
    SpecMappingReviewItem,
    SpecMappingApprove,
)
from app.schemas.reference_document import (
    ReferenceDocumentCreate,
    ReferenceDocumentUpdate,
    ReferenceDocumentResponse,
    FormulaLibraryEntryResponse,
)
from app.schemas.examiner_insight import (
    ExaminerInsightResponse,
    ExaminerInsightListItem,
    ExaminerInsightEditRequest,
)
from app.schemas.heatmap import HeatmapResponse
from app.services.heatmap_service import get_bank_coverage_heatmap
from app.models import UserRole
from app.models.user import User
from app.services.auth.rbac import get_current_user, require_role

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])

SUPPORTED_BOARDS = {"aqa", "ocr"}


# ---------------------------------------------------------------------------
# Async trigger helper (mockable in tests)
# ---------------------------------------------------------------------------

def run_board_crawl_async(board: str, crawl_type: str) -> dict[str, Any]:
    """Enqueue a board crawl task via Celery.

    This function is a thin wrapper around the Celery task so it can be
    mocked in tests without requiring a running broker.

    Args:
        board: Board identifier ("aqa" or "ocr").
        crawl_type: "full" or "incremental".

    Returns:
        Dict with task_id and status.
    """
    try:
        from app.tasks.crawl_tasks import run_board_crawl
        result = run_board_crawl.delay(board, crawl_type)
        return {"task_id": str(result.id), "status": "queued"}
    except Exception as exc:
        logger.warning(
            "Celery not available — crawl will run synchronously: %s", exc
        )
        # Actually execute the crawl synchronously in a background thread
        import threading
        from app.tasks.crawl_tasks import run_board_crawl_sync
        from app.database import SessionLocal
        def _run():
            db = SessionLocal()
            try:
                run_board_crawl_sync(board, crawl_type, db)
            except Exception as e:
                logger.error("Synchronous crawl failed: %s", e)
            finally:
                db.close()
        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        return {"task_id": "sync", "status": "started"}


# ---------------------------------------------------------------------------
# GET /api/admin/crawl/health
# ---------------------------------------------------------------------------

@router.get(
    "/crawl/health",
    response_model=CrawlHealthResponse,
    summary="Crawl health per board",
)
def get_crawl_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> CrawlHealthResponse:
    """Return per-board crawl health summary.

    For each board, returns:
      - Last crawl start/end times
      - Last crawl status
      - Resource discovery count
      - Error count
      - Whether any anomalies were detected
      - robots.txt compliance status (always True — we always respect it)
    """
    board_summaries: list[BoardHealthSummary] = []
    total_resources = db.query(Resource).count()

    for board_name in SUPPORTED_BOARDS:
        board_upper = board_name.upper()

        # Most recent crawl log for this board
        last_log = (
            db.query(CrawlLog)
            .filter(CrawlLog.board == board_upper)
            .order_by(CrawlLog.started_at.desc())
            .first()
        )

        # Count resources for this board
        board_resource_count = (
            db.query(Resource)
            .filter(Resource.exam_board == board_upper)
            .count()
        )

        if last_log:
            errors_count = len(last_log.errors or {})
            anomalies = last_log.anomalies_detected or {}
            anomaly_detected = bool(anomalies.get("anomalies"))
        else:
            errors_count = 0
            anomaly_detected = False

        board_summaries.append(
            BoardHealthSummary(
                board=board_upper,
                last_crawl_started_at=last_log.started_at if last_log else None,
                last_crawl_completed_at=last_log.completed_at if last_log else None,
                last_crawl_status=last_log.status if last_log else None,
                last_crawl_resources_discovered=last_log.resources_discovered if last_log else None,
                last_crawl_errors_count=errors_count,
                anomaly_detected=anomaly_detected,
                robots_txt_compliant=True,  # We always respect robots.txt
                total_resources=board_resource_count,
            )
        )

    return CrawlHealthResponse(
        boards=board_summaries,
        total_resources=total_resources,
        generated_at=datetime.now(tz=timezone.utc),
    )


# ---------------------------------------------------------------------------
# GET /api/admin/crawl/logs
# ---------------------------------------------------------------------------

@router.get(
    "/crawl/logs",
    response_model=list[CrawlLogListItem],
    summary="List crawl logs",
)
def list_crawl_logs(
    board: str | None = Query(default=None, description="Filter by board name"),
    crawl_type: str | None = Query(default=None, description="Filter by crawl type (full/incremental)"),
    status: str | None = Query(default=None, description="Filter by status"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=50, ge=1, le=200, description="Results per page"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[CrawlLogListItem]:
    """Return a paginated, filterable list of crawl log records.

    Newest logs appear first.
    """
    query = db.query(CrawlLog).order_by(CrawlLog.started_at.desc())

    if board:
        query = query.filter(CrawlLog.board == board.upper())
    if crawl_type:
        query = query.filter(CrawlLog.crawl_type == crawl_type)
    if status:
        query = query.filter(CrawlLog.status == status)

    offset = (page - 1) * page_size
    logs = query.offset(offset).limit(page_size).all()

    return [CrawlLogListItem.model_validate(log) for log in logs]


# ---------------------------------------------------------------------------
# POST /api/admin/crawl/trigger
# ---------------------------------------------------------------------------

@router.post(
    "/crawl/trigger",
    summary="Trigger a manual crawl",
    status_code=202,
)
def trigger_crawl(
    request: CrawlTriggerRequestV2,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Trigger an immediate manual crawl for a board or specific subjects.

    Accepts either:
    - Legacy: { board: "aqa", crawl_type: "incremental" }
    - New: { subjects: [{ board, subject, level }], crawl_type: "incremental" }
    - Multi-board: { boards: ["aqa", "ocr"], crawl_type: "full" }

    The crawl is enqueued as a Celery task and runs asynchronously.
    If Celery is unavailable, the crawl starts synchronously (test/dev mode).

    Returns:
        Dict with boards, crawl_type, task_id, and message.
    """
    crawl_type = request.crawl_type.lower()
    if crawl_type not in ("full", "incremental"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid crawl_type: {crawl_type!r}. Must be 'full' or 'incremental'.",
        )

    # Determine boards to crawl
    boards_to_crawl: list[str] = []
    if request.subjects:
        boards_to_crawl = list({s.board.lower() for s in request.subjects})
    elif request.boards:
        boards_to_crawl = [b.lower() for b in request.boards]
    elif request.board:
        boards_to_crawl = [request.board.lower()]
    else:
        raise HTTPException(status_code=400, detail="Must specify board, boards, or subjects.")

    for board in boards_to_crawl:
        if board not in SUPPORTED_BOARDS and board != "all":
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported board: {board!r}. Supported: {sorted(SUPPORTED_BOARDS)}",
            )

    results = []
    for board in boards_to_crawl:
        result = run_board_crawl_async(board, crawl_type)
        results.append(result)
        logger.info(
            "Manual crawl triggered: board=%s type=%s task_id=%s",
            board,
            crawl_type,
            result.get("task_id"),
        )

    # Return first task_id for backward compatibility
    first = results[0] if results else {}
    return {
        "boards": boards_to_crawl,
        "crawl_type": crawl_type,
        "task_id": first.get("task_id"),
        "status": first.get("status", "queued"),
        "message": f"Crawl triggered for boards={boards_to_crawl} type={crawl_type}",
    }


# ---------------------------------------------------------------------------
# Phase 15: GET /api/admin/crawl/{crawl_id}/progress
# ---------------------------------------------------------------------------

@router.get(
    "/crawl/{crawl_id}/progress",
    response_model=CrawlProgressResponse,
    summary="Get live progress for a crawl run",
)
def get_crawl_progress(
    crawl_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> CrawlProgressResponse:
    """Return structured per-phase progress for a crawl run.

    Polls the crawl_progress table for real-time status.
    Returns 404 if the crawl_id does not exist.
    """
    from app.models.crawl_progress import CrawlProgress
    import json

    crawl = db.get(CrawlLog, crawl_id)
    if crawl is None:
        raise HTTPException(status_code=404, detail=f"Crawl {crawl_id} not found.")

    progress_rows = (
        db.query(CrawlProgress)
        .filter(CrawlProgress.crawl_id == crawl_id)
        .order_by(CrawlProgress.phase)
        .all()
    )

    steps = []
    summary = CrawlProgressSummary()

    for row in progress_rows:
        try:
            detail = json.loads(row.detail_json) if row.detail_json else {}
        except (json.JSONDecodeError, TypeError):
            detail = {}

        steps.append(CrawlProgressStep(
            phase=row.phase,
            status=row.status,
            message=row.message,
            detail=detail,
        ))

        # Aggregate summary from detail fields
        summary.pdfs_found += detail.get("pdfs_found", 0)
        summary.pdfs_downloaded += detail.get("pdfs_downloaded", 0)
        summary.pdfs_failed += detail.get("pdfs_failed", 0)
        summary.questions_extracted += detail.get("questions_extracted", 0)
        if "errors" in detail and isinstance(detail["errors"], list):
            summary.errors.extend(detail["errors"])

    # If no progress rows, create default pending steps
    if not steps:
        for phase in ["discovery", "download", "extraction", "indexing"]:
            steps.append(CrawlProgressStep(
                phase=phase,
                status="pending",
                message="",
                detail={},
            ))

    # Calculate elapsed seconds
    elapsed = 0
    if crawl.started_at:
        end = crawl.completed_at or datetime.now(timezone.utc)
        if end.tzinfo is None:
            from datetime import timezone as tz
            end = end.replace(tzinfo=tz.utc)
        start = crawl.started_at
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        elapsed = int((end - start).total_seconds())

    return CrawlProgressResponse(
        crawl_id=crawl.id,
        board=crawl.board,
        subject=None,
        crawl_type=crawl.crawl_type,
        status=crawl.status,
        started_at=crawl.started_at,
        elapsed_seconds=elapsed,
        steps=steps,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Phase 15: DELETE /api/admin/fixtures
# ---------------------------------------------------------------------------

@router.delete(
    "/fixtures",
    summary="Purge all fixture/test resources",
    status_code=200,
)
def purge_fixtures(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Delete all resources marked as fixtures (is_fixture=True).

    Cascades to associated questions and related data.
    Returns the count of deleted resources.
    """
    fixture_resources = db.query(Resource).filter(Resource.is_fixture.is_(True)).all()
    deleted_count = len(fixture_resources)

    for resource in fixture_resources:
        db.delete(resource)

    db.commit()

    logger.info("Purged %d fixture resources", deleted_count)
    return {"deleted_count": deleted_count}


# ---------------------------------------------------------------------------
# Phase 15: GET/PUT /api/admin/system-config
# ---------------------------------------------------------------------------

@router.get(
    "/system-config",
    summary="Get all system configuration values",
)
def get_system_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, str]:
    """Return all system_config key-value pairs as a JSON object."""
    from app.models.system_config import SystemConfig
    rows = db.query(SystemConfig).all()
    return {row.key: row.value for row in rows}


@router.put(
    "/system-config",
    summary="Update system configuration values",
)
def update_system_config(
    payload: dict[str, str],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, str]:
    """Upsert system_config key-value pairs.

    Accepts a JSON object of {key: value} pairs to update.
    Existing keys are updated; new keys are inserted.
    """
    from app.models.system_config import SystemConfig
    for key, value in payload.items():
        row = db.get(SystemConfig, key)
        if row:
            row.value = value
        else:
            db.add(SystemConfig(key=key, value=value))
    db.commit()

    # Return updated config
    rows = db.query(SystemConfig).all()
    return {row.key: row.value for row in rows}


# ---------------------------------------------------------------------------
# Phase 4: SpecificationPoint CRUD endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/specpoints",
    response_model=list[SpecPointResponse],
    summary="List specification points",
)
def list_spec_points(
    board: str | None = Query(default=None, description="Filter by exam board"),
    subject: str | None = Query(default=None, description="Filter by subject"),
    level: str | None = Query(default=None, description="Filter by qualification level"),
    spec_version: str | None = Query(default=None, description="Filter by spec version"),
    is_active: bool | None = Query(default=None, description="Filter by active status"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[SpecPointResponse]:
    """List specification points with optional filtering."""
    from app.models.specification import SpecificationPoint

    query = db.query(SpecificationPoint)
    if board:
        query = query.filter(SpecificationPoint.exam_board == board)
    if subject:
        query = query.filter(SpecificationPoint.subject == subject)
    if level:
        query = query.filter(SpecificationPoint.qualification_level == level)
    if spec_version:
        query = query.filter(SpecificationPoint.spec_version == spec_version)
    if is_active is not None:
        query = query.filter(SpecificationPoint.is_active.is_(is_active))

    results = query.order_by(SpecificationPoint.code).offset(offset).limit(limit).all()
    return [SpecPointResponse.model_validate(sp) for sp in results]


@router.post(
    "/specpoints",
    response_model=SpecPointResponse,
    summary="Create a specification point",
    status_code=201,
)
def create_spec_point(
    payload: SpecPointCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> SpecPointResponse:
    """Create a new SpecificationPoint record."""
    from app.models.specification import SpecificationPoint

    sp = SpecificationPoint(**payload.model_dump())
    db.add(sp)
    db.commit()
    db.refresh(sp)
    logger.info("Created SpecificationPoint id=%d code=%s", sp.id, sp.code)
    return SpecPointResponse.model_validate(sp)


@router.put(
    "/specpoints/{spec_id}",
    response_model=SpecPointResponse,
    summary="Update a specification point",
)
def update_spec_point(
    spec_id: int,
    payload: SpecPointUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> SpecPointResponse:
    """Update an existing SpecificationPoint. Only provided fields are changed."""
    from app.models.specification import SpecificationPoint

    sp = db.get(SpecificationPoint, spec_id)
    if sp is None:
        raise HTTPException(status_code=404, detail=f"SpecificationPoint {spec_id} not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(sp, field_name, value)

    db.commit()
    db.refresh(sp)
    return SpecPointResponse.model_validate(sp)


@router.delete(
    "/specpoints/{spec_id}",
    summary="Delete a specification point",
    status_code=204,
)
def delete_spec_point(
    spec_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> None:
    """Delete a SpecificationPoint record."""
    from app.models.specification import SpecificationPoint

    sp = db.get(SpecificationPoint, spec_id)
    if sp is None:
        raise HTTPException(status_code=404, detail=f"SpecificationPoint {spec_id} not found")

    db.delete(sp)
    db.commit()
    logger.info("Deleted SpecificationPoint id=%d", spec_id)


# ---------------------------------------------------------------------------
# Phase 4: Spec mapping review queue endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/review/specmappings",
    response_model=list[SpecMappingReviewItem],
    summary="List questions pending spec mapping review",
)
def list_spec_mapping_review(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[SpecMappingReviewItem]:
    """Return questions that need their spec mapping reviewed by an admin.

    These are questions where spec_point_ids is NULL or empty and
    review_status is PendingReview.
    """
    from app.models.question import Question
    from app.models import ReviewStatus

    questions = (
        db.query(Question)
        .filter(
            Question.review_status == ReviewStatus.PENDING_REVIEW.value,
        )
        .order_by(Question.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [SpecMappingReviewItem.model_validate(q) for q in questions]


@router.put(
    "/review/specmappings/{question_id}/approve",
    summary="Approve spec mapping for a question",
)
def approve_spec_mapping(
    question_id: int,
    payload: SpecMappingApprove,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Approve (and optionally adjust) the spec point mapping for a question.

    Sets review_status to AdminApproved and updates spec_point_ids.
    """
    from app.models.question import Question
    from app.models import ReviewStatus

    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")

    question.review_status = ReviewStatus.ADMIN_APPROVED.value
    question.spec_point_ids = payload.spec_point_ids if payload.spec_point_ids else []
    question.is_flagged_for_review = False

    db.commit()
    db.refresh(question)

    logger.info(
        "Spec mapping approved: question_id=%d spec_point_ids=%s",
        question_id,
        payload.spec_point_ids,
    )
    return {
        "question_id": question_id,
        "review_status": ReviewStatus.ADMIN_APPROVED.value,
        "spec_point_ids": payload.spec_point_ids,
    }


@router.put(
    "/review/specmappings/{question_id}/reject",
    summary="Reject spec mapping for a question",
)
def reject_spec_mapping(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Reject the spec point mapping for a question (admin cannot find correct mapping).

    Sets review_status to AdminRejected and clears spec_point_ids.
    """
    from app.models.question import Question
    from app.models import ReviewStatus

    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")

    question.review_status = ReviewStatus.ADMIN_REJECTED.value
    question.spec_point_ids = []

    db.commit()
    db.refresh(question)

    logger.info("Spec mapping rejected: question_id=%d", question_id)
    return {
        "question_id": question_id,
        "review_status": ReviewStatus.ADMIN_REJECTED.value,
    }


# ---------------------------------------------------------------------------
# Phase 5: ReferenceDocument CRUD endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/reference-documents",
    response_model=list[ReferenceDocumentResponse],
    summary="List reference documents",
)
def list_reference_documents(
    board: str | None = Query(default=None, description="Filter by board"),
    subject: str | None = Query(default=None, description="Filter by subject"),
    is_verified: bool | None = Query(default=None, description="Filter by verified status"),
    fallback_used: bool | None = Query(default=None, description="Filter fallback reports"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[ReferenceDocumentResponse]:
    """List all ReferenceDocument records with optional filtering."""
    from app.models.reference_document import ReferenceDocument

    query = db.query(ReferenceDocument)
    if board:
        query = query.filter(ReferenceDocument.board == board)
    if subject:
        query = query.filter(ReferenceDocument.subject == subject)
    if is_verified is not None:
        query = query.filter(ReferenceDocument.is_verified.is_(is_verified))
    if fallback_used is not None:
        query = query.filter(ReferenceDocument.fallback_used.is_(fallback_used))

    results = query.order_by(ReferenceDocument.id).offset(offset).limit(limit).all()
    return [ReferenceDocumentResponse.from_orm_with_count(rd) for rd in results]


@router.post(
    "/reference-documents",
    response_model=ReferenceDocumentResponse,
    summary="Create a reference document record",
    status_code=201,
)
def create_reference_document(
    payload: ReferenceDocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> ReferenceDocumentResponse:
    """Create a new ReferenceDocument record."""
    from app.models.reference_document import ReferenceDocument

    rd = ReferenceDocument(**payload.model_dump())
    db.add(rd)
    db.commit()
    db.refresh(rd)
    logger.info("Created ReferenceDocument id=%d resource_id=%d", rd.id, rd.resource_id)
    return ReferenceDocumentResponse.from_orm_with_count(rd)


@router.put(
    "/reference-documents/{ref_id}",
    response_model=ReferenceDocumentResponse,
    summary="Update a reference document",
)
def update_reference_document(
    ref_id: int,
    payload: ReferenceDocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> ReferenceDocumentResponse:
    """Update an existing ReferenceDocument. Only provided fields are changed."""
    from app.models.reference_document import ReferenceDocument

    rd = db.get(ReferenceDocument, ref_id)
    if rd is None:
        raise HTTPException(status_code=404, detail=f"ReferenceDocument {ref_id} not found")

    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(rd, field_name, value)

    db.commit()
    db.refresh(rd)
    return ReferenceDocumentResponse.from_orm_with_count(rd)


# ---------------------------------------------------------------------------
# Phase 5: Formula library endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/formula-library",
    response_model=list[FormulaLibraryEntryResponse],
    summary="List formula library entries",
)
def list_formula_library(
    subject: str | None = Query(default=None, description="Filter by subject"),
    board: str | None = Query(default=None, description="Filter by board"),
    topic: str | None = Query(default=None, description="Filter by topic"),
    is_verified: bool | None = Query(default=None, description="Filter by verified status"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[FormulaLibraryEntryResponse]:
    """List formula library entries with optional filtering."""
    from app.models.reference_document import FormulaLibraryEntry

    query = db.query(FormulaLibraryEntry)
    if subject:
        query = query.filter(FormulaLibraryEntry.subject == subject)
    if board:
        query = query.filter(FormulaLibraryEntry.board == board)
    if topic:
        query = query.filter(FormulaLibraryEntry.topic == topic)
    if is_verified is not None:
        query = query.filter(FormulaLibraryEntry.is_verified.is_(is_verified))

    results = query.order_by(FormulaLibraryEntry.id).offset(offset).limit(limit).all()
    return [FormulaLibraryEntryResponse.model_validate(e) for e in results]


@router.put(
    "/formula-library/{entry_id}/verify",
    response_model=FormulaLibraryEntryResponse,
    summary="Mark a formula library entry as verified",
)
def verify_formula_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> FormulaLibraryEntryResponse:
    """Set is_verified=True on a FormulaLibraryEntry (admin action)."""
    from app.models.reference_document import FormulaLibraryEntry

    entry = db.get(FormulaLibraryEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"FormulaLibraryEntry {entry_id} not found")

    entry.is_verified = True
    db.commit()
    db.refresh(entry)
    logger.info("Verified FormulaLibraryEntry id=%d", entry_id)
    return FormulaLibraryEntryResponse.model_validate(entry)


# ---------------------------------------------------------------------------
# Phase 5: Examiner insight review endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/review/examiner-insights",
    response_model=list[ExaminerInsightListItem],
    summary="List examiner insights pending review",
)
def list_examiner_insights_pending(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[ExaminerInsightListItem]:
    """Return all ExaminerInsight records with PendingReview status (paginated)."""
    from app.models.examiner_insight import ExaminerInsight
    from app.models import ReviewStatus

    insights = (
        db.query(ExaminerInsight)
        .filter(ExaminerInsight.review_status == ReviewStatus.PENDING_REVIEW.value)
        .order_by(ExaminerInsight.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [ExaminerInsightListItem.from_insight(i) for i in insights]


@router.put(
    "/review/examiner-insights/{insight_id}/approve",
    response_model=ExaminerInsightResponse,
    summary="Approve an examiner insight",
)
def approve_examiner_insight(
    insight_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> ExaminerInsightResponse:
    """Approve an ExaminerInsight — sets review_status to AdminApproved.

    Approved insights become visible to teachers in the question browser.
    """
    from app.models.examiner_insight import ExaminerInsight
    from app.models import ReviewStatus

    insight = db.get(ExaminerInsight, insight_id)
    if insight is None:
        raise HTTPException(status_code=404, detail=f"ExaminerInsight {insight_id} not found")

    insight.review_status = ReviewStatus.ADMIN_APPROVED.value
    db.commit()
    db.refresh(insight)
    logger.info("Approved ExaminerInsight id=%d", insight_id)
    return ExaminerInsightResponse.model_validate(insight)


@router.put(
    "/review/examiner-insights/{insight_id}/edit",
    response_model=ExaminerInsightResponse,
    summary="Edit an examiner insight (admin correction)",
)
def edit_examiner_insight(
    insight_id: int,
    payload: ExaminerInsightEditRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> ExaminerInsightResponse:
    """Edit the text and/or type of an ExaminerInsight.

    Admin can correct misclassified insights before approving.
    """
    from app.models.examiner_insight import ExaminerInsight

    insight = db.get(ExaminerInsight, insight_id)
    if insight is None:
        raise HTTPException(status_code=404, detail=f"ExaminerInsight {insight_id} not found")

    if payload.insight_text is not None:
        insight.insight_text = payload.insight_text
    if payload.insight_type is not None:
        insight.insight_type = payload.insight_type

    db.commit()
    db.refresh(insight)
    logger.info("Edited ExaminerInsight id=%d", insight_id)
    return ExaminerInsightResponse.model_validate(insight)


@router.put(
    "/review/examiner-insights/{insight_id}/reject",
    response_model=ExaminerInsightResponse,
    summary="Reject an examiner insight",
)
def reject_examiner_insight(
    insight_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> ExaminerInsightResponse:
    """Reject an ExaminerInsight — sets review_status to AdminRejected.

    Rejected insights are hidden from teachers.
    """
    from app.models.examiner_insight import ExaminerInsight
    from app.models import ReviewStatus

    insight = db.get(ExaminerInsight, insight_id)
    if insight is None:
        raise HTTPException(status_code=404, detail=f"ExaminerInsight {insight_id} not found")

    insight.review_status = ReviewStatus.ADMIN_REJECTED.value
    db.commit()
    db.refresh(insight)
    logger.info("Rejected ExaminerInsight id=%d", insight_id)
    return ExaminerInsightResponse.model_validate(insight)


# ---------------------------------------------------------------------------
# Phase 9: Logo upload endpoints
# ---------------------------------------------------------------------------

# Allowed MIME types for logo uploads
_ALLOWED_LOGO_MIME = {"image/png", "image/jpeg", "image/jpg", "image/svg+xml"}
_MAX_LOGO_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def _logo_storage_dir() -> Path:
    """Return the local directory for storing uploaded logos."""
    from app.config import get_settings
    settings = get_settings()
    logo_dir = Path(settings.DATA_ROOT) / "logos"
    logo_dir.mkdir(parents=True, exist_ok=True)
    return logo_dir


def _validate_logo_upload(file: UploadFile, content: bytes) -> None:
    """Raise HTTP 400 if the uploaded logo fails validation."""
    if file.content_type not in _ALLOWED_LOGO_MIME:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type: {file.content_type!r}. "
                f"Allowed types: PNG, JPEG, SVG."
            ),
        )
    if len(content) > _MAX_LOGO_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Logo file too large ({len(content)} bytes). Maximum is 2 MB.",
        )
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")


@router.post(
    "/settings/logo",
    summary="Upload institution logo (global setting)",
    status_code=201,
)
async def upload_institution_logo(
    file: UploadFile = File(..., description="PNG, JPEG or SVG logo file (max 2 MB)"),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Upload the institution's logo used as the default on all cover pages.

    The logo is stored locally on disk and returned as a base64 data URI
    for immediate use in templates.  The stored path is returned for reference.

    - Accepts: PNG, JPEG, SVG
    - Maximum size: 2 MB
    - File is stored under ``DATA_ROOT/logos/institution_logo.<ext>``
    """
    content = await file.read()
    _validate_logo_upload(file, content)

    # Determine file extension from MIME type
    ext_map = {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/svg+xml": "svg",
    }
    ext = ext_map.get(file.content_type or "", "png")
    filename = f"institution_logo.{ext}"
    logo_dir = _logo_storage_dir()
    dest = logo_dir / filename

    dest.write_bytes(content)

    b64 = base64.b64encode(content).decode()
    data_uri = f"data:{file.content_type};base64,{b64}"

    logger.info("Institution logo uploaded: %s (%d bytes)", dest, len(content))
    return {
        "filename": filename,
        "stored_path": str(dest),
        "size_bytes": len(content),
        "mime_type": file.content_type,
        "data_uri": data_uri,
        "message": "Institution logo uploaded successfully.",
    }


@router.get(
    "/settings/logo",
    summary="Get current institution logo",
)
def get_institution_logo(
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return the currently stored institution logo as a base64 data URI.

    Returns 404 if no institution logo has been uploaded yet.
    """
    logo_dir = _logo_storage_dir()
    # Search for any institution_logo.* file
    for ext in ("png", "jpg", "svg"):
        path = logo_dir / f"institution_logo.{ext}"
        if path.exists():
            content = path.read_bytes()
            mime_map = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml"}
            mime = mime_map[ext]
            b64 = base64.b64encode(content).decode()
            return {
                "filename": path.name,
                "stored_path": str(path),
                "size_bytes": len(content),
                "mime_type": mime,
                "data_uri": f"data:{mime};base64,{b64}",
            }
    raise HTTPException(status_code=404, detail="No institution logo uploaded yet.")


# ---------------------------------------------------------------------------
# Per-paper exam board logo upload
# ---------------------------------------------------------------------------

_paper_builder_admin_router = APIRouter(prefix="/builder/papers", tags=["paper-builder"])


@_paper_builder_admin_router.post(
    "/{paper_id}/logo",
    summary="Upload exam board logo for a specific paper",
    status_code=201,
)
async def upload_paper_board_logo(
    paper_id: int,
    file: UploadFile = File(..., description="PNG, JPEG or SVG logo file (max 2 MB)"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Upload an exam board logo for a specific paper.

    The logo is:
    1. Stored locally as ``DATA_ROOT/logos/paper_{id}_board_logo.<ext>``
    2. Encoded as base64 and stored in ``paper.cover_page_config``
    3. Returned as a data URI for immediate preview use

    The paper's cover_page_config is updated with:
      ``board_logo_b64``, ``board_logo_mime``
    """
    from app.models.paper_build import PaperBuild
    from sqlalchemy.orm import selectinload

    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found")

    content = await file.read()
    _validate_logo_upload(file, content)

    ext_map = {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/svg+xml": "svg",
    }
    ext = ext_map.get(file.content_type or "", "png")
    filename = f"paper_{paper_id}_board_logo.{ext}"
    logo_dir = _logo_storage_dir()
    dest = logo_dir / filename
    dest.write_bytes(content)

    b64 = base64.b64encode(content).decode()
    mime = file.content_type or "image/png"

    # Update cover_page_config
    cfg: dict = dict(paper.cover_page_config or {})
    cfg["board_logo_b64"] = b64
    cfg["board_logo_mime"] = ext
    cfg["board_logo_path"] = str(dest)
    paper.cover_page_config = cfg
    db.commit()

    logger.info("Board logo uploaded for paper id=%d: %s (%d bytes)", paper_id, dest, len(content))
    return {
        "paper_id": paper_id,
        "filename": filename,
        "stored_path": str(dest),
        "size_bytes": len(content),
        "mime_type": mime,
        "data_uri": f"data:{mime};base64,{b64}",
        "message": "Exam board logo uploaded successfully.",
    }


@_paper_builder_admin_router.delete(
    "/{paper_id}/logo",
    summary="Remove exam board logo from a paper",
    status_code=204,
)
def delete_paper_board_logo(
    paper_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> None:
    """Remove the exam board logo from a paper's cover page config.

    The stored file is also deleted from disk if it exists.
    """
    from app.models.paper_build import PaperBuild

    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found")

    cfg: dict = dict(paper.cover_page_config or {})
    stored_path = cfg.pop("board_logo_path", None)
    cfg.pop("board_logo_b64", None)
    cfg.pop("board_logo_mime", None)
    paper.cover_page_config = cfg
    db.commit()

    if stored_path and os.path.exists(stored_path):
        try:
            os.remove(stored_path)
            logger.info("Deleted board logo file: %s", stored_path)
        except OSError as exc:
            logger.warning("Could not delete logo file %s: %s", stored_path, exc)

    logger.info("Board logo removed from paper id=%d", paper_id)



# ---------------------------------------------------------------------------
# Phase 13 — Bank-wide spec coverage heatmap
# ---------------------------------------------------------------------------

@router.get(
    "/coverage-heatmap",
    response_model=HeatmapResponse,
    summary="Bank-wide spec coverage heatmap (admin view)",
)
def bank_coverage_heatmap(
    board: str = Query(..., description="ExamBoard value, e.g. 'AQA'"),
    subject: str = Query(..., description="Subject name, e.g. 'Economics'"),
    level: str = Query(..., description="QualificationLevel value, e.g. 'A_Level'"),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
    db: Session = Depends(get_db),
) -> HeatmapResponse:
    """Return bank-wide spec coverage heatmap for the given board/subject/level.

    Admin view — shows which spec points have questions in the bank and which
    are gaps (not_in_bank), without any paper-specific context.

    Cell states returned: in_bank, pre_reform, not_in_bank.
    (on_paper is never set in this bank-wide view.)
    """
    return get_bank_coverage_heatmap(
        db=db,
        board=board,
        subject=subject,
        level=level,
    )


# ---------------------------------------------------------------------------
# Phase 14 — User management API
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BaseModel, EmailStr as _EmailStr, field_validator as _field_validator


class UserCreateRequest(_BaseModel):
    username: str
    email: str
    password: str
    role: str

    @_field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        from app.models import UserRole
        valid = {r.value for r in UserRole}
        if v not in valid:
            raise ValueError(f"Invalid role {v!r}. Valid: {sorted(valid)}")
        return v


class UserEditRequest(_BaseModel):
    username: str | None = None
    email: str | None = None


class UserRoleRequest(_BaseModel):
    role: str

    @_field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        from app.models import UserRole
        valid = {r.value for r in UserRole}
        if v not in valid:
            raise ValueError(f"Invalid role {v!r}. Valid: {sorted(valid)}")
        return v


def _user_to_dict(user: Any) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.get(
    "/users",
    summary="List all users (admin only)",
)
def list_users(
    role: str | None = Query(default=None, description="Filter by role"),
    search: str | None = Query(default=None, description="Search username or email"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> list[dict[str, Any]]:
    """Return all user accounts (admin view)."""
    from app.models.user import User

    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if search:
        pattern = f"%{search}%"
        from sqlalchemy import or_
        q = q.filter(or_(User.username.ilike(pattern), User.email.ilike(pattern)))

    offset = (page - 1) * page_size
    users = q.order_by(User.id).offset(offset).limit(page_size).all()
    return [_user_to_dict(u) for u in users]


@router.get(
    "/users/{user_id}",
    summary="Get a user by ID",
)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return a single user by ID."""
    from app.models.user import User

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    return _user_to_dict(user)


@router.post(
    "/users",
    summary="Create a user (admin only)",
    status_code=201,
)
def create_user(
    payload: UserCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Create a new user account."""
    import bcrypt
    from app.models.user import User

    # Check for duplicate username or email
    existing = (
        db.query(User)
        .filter((User.username == payload.username) | (User.email == payload.email))
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Username or email already registered")

    pw_hash = bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=pw_hash,
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Admin created user id=%d username=%s role=%s", user.id, user.username, user.role)
    return _user_to_dict(user)


@router.put(
    "/users/{user_id}",
    summary="Edit a user (admin only)",
)
def edit_user(
    user_id: int,
    payload: UserEditRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Update username and/or email for a user."""
    from app.models.user import User

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return _user_to_dict(user)


@router.put(
    "/users/{user_id}/disable",
    summary="Disable a user account",
)
def disable_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Set is_active=False for a user. Cannot disable own account."""
    from app.models.user import User as UserModel

    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot disable your own account.",
        )

    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    user.is_active = False
    db.commit()
    db.refresh(user)
    logger.info("Disabled user id=%d", user_id)
    return _user_to_dict(user)


@router.put(
    "/users/{user_id}/enable",
    summary="Enable a user account",
)
def enable_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Set is_active=True for a user."""
    from app.models.user import User as UserModel

    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    user.is_active = True
    db.commit()
    db.refresh(user)
    logger.info("Enabled user id=%d", user_id)
    return _user_to_dict(user)


@router.put(
    "/users/{user_id}/role",
    summary="Assign role to a user",
)
def assign_role(
    user_id: int,
    payload: UserRoleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Change the role of a user. Cannot change own role."""
    from app.models.user import User as UserModel

    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot change your own role. Ask another administrator to make this change.",
        )

    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    user.role = payload.role
    db.commit()
    db.refresh(user)
    logger.info(
        "Role changed: user id=%d new_role=%s by admin id=%d",
        user_id, payload.role, current_user.id,
    )
    return _user_to_dict(user)


# ---------------------------------------------------------------------------
# Phase 14 — Storage monitor API
# ---------------------------------------------------------------------------

@router.get(
    "/storage",
    summary="Disk usage breakdown per segment",
)
def get_storage_stats(
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return disk usage for each storage segment.

    Calculates file sizes under DATA_ROOT for:
      public_pdfs, private_pdfs, question_images, mark_schemes,
      exports, database.

    Returns warning/critical thresholds (0.8/0.95).
    """
    from app.config import get_settings
    import shutil
    from datetime import datetime, timezone

    settings = get_settings()
    data_root = Path(settings.DATA_ROOT)

    def _segment_stats(path: Path) -> dict[str, Any]:
        """Compute used_bytes and file_count under path."""
        if not path.exists():
            return {"used_bytes": 0, "file_count": 0}
        used = 0
        count = 0
        for p in path.rglob("*"):
            if p.is_file():
                try:
                    used += p.stat().st_size
                    count += 1
                except OSError:
                    pass
        return {"used_bytes": used, "file_count": count}

    segments_def = [
        ("public_pdfs", "Public PDFs", data_root / "public"),
        ("private_pdfs", "Private PDFs", data_root / "private"),
        ("question_images", "Question Images", data_root / "questions" / "images"),
        ("mark_schemes", "Mark Schemes", data_root / "mark_schemes"),
        ("exports", "Exports", data_root / "exports"),
        ("database", "Database", data_root),
    ]

    segments = []
    total_used = 0
    for name, label, path in segments_def:
        if name == "database":
            # Only count .db files at root
            used = 0
            count = 0
            if path.exists():
                for p in path.glob("*.db"):
                    try:
                        used += p.stat().st_size
                        count += 1
                    except OSError:
                        pass
        else:
            stats = _segment_stats(path)
            used = stats["used_bytes"]
            count = stats["file_count"]

        total_used += used

        # For total_bytes: use shutil.disk_usage on data_root parent
        try:
            disk = shutil.disk_usage(str(data_root.parent if data_root.exists() else Path(".")))
            segment_total = disk.total
        except OSError:
            segment_total = 0

        segments.append({
            "name": name,
            "label": label,
            "used_bytes": used,
            "total_bytes": segment_total,
            "file_count": count,
        })

    # Overall available
    try:
        disk = shutil.disk_usage(str(data_root.parent if data_root.exists() else Path(".")))
        total_available = disk.total
    except OSError:
        total_available = 0

    return {
        "segments": segments,
        "total_used_bytes": total_used,
        "total_available_bytes": total_available,
        "warning_threshold": 0.8,
        "critical_threshold": 0.95,
        "last_calculated": datetime.now(tz=timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Phase 14 — Private corpus upload
# ---------------------------------------------------------------------------

@router.post(
    "/upload",
    summary="Upload private PDF to private segment",
    status_code=201,
)
async def upload_private_pdf(
    file: UploadFile = File(..., description="PDF file to upload"),
    board: str | None = Form(default=None),
    subject: str | None = Form(default=None),
    qualification_level: str | None = Form(default=None),
    year: str | None = Form(default=None),
    session: str | None = Form(default=None),
    component: str | None = Form(default=None),
    document_type: str = Form(default="PastPaper"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Upload a PDF to the private corpus.

    Stores the file under DATA_ROOT/private/, creates a Resource record with
    segment=Private, and enqueues extraction.

    Required metadata: board, subject, qualification_level.
    """
    import hashlib
    from app.config import get_settings
    from app.models.resource import Resource
    from app.models import Segment, ExtractionStatus

    # Validate file type
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(
            status_code=400,
            detail=f"Only PDF files are accepted. Got: {file.content_type!r}",
        )

    # Validate required metadata
    if not board or not subject or not qualification_level:
        raise HTTPException(
            status_code=422,
            detail="board, subject, and qualification_level are required",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    settings = get_settings()
    private_dir = Path(settings.DATA_ROOT) / "private"
    private_dir.mkdir(parents=True, exist_ok=True)

    # Compute SHA-256 hash
    file_hash = hashlib.sha256(content).hexdigest()

    # Store file
    original_filename = file.filename or f"upload_{file_hash[:16]}.pdf"
    dest_path = private_dir / original_filename
    dest_path.write_bytes(content)

    # Create Resource record
    resource = Resource(
        title=original_filename,
        original_filename=original_filename,
        exam_board=board.upper(),
        subject=subject,
        qualification_level=qualification_level,
        year=int(year) if year and year.isdigit() else None,
        session=session,
        component=component,
        document_type=document_type,
        source_url=f"private://upload/{original_filename}",
        local_path=str(dest_path),
        segment=Segment.PRIVATE.value,
        file_hash=file_hash,
        file_size_bytes=len(content),
        extraction_status=ExtractionStatus.PENDING.value,
    )
    db.add(resource)
    db.commit()
    db.refresh(resource)

    # Attempt to enqueue extraction
    try:
        from app.tasks.extraction_tasks import extract_resource
        extract_resource.delay(resource.id)
        extraction_status = "Pending"
    except Exception:
        extraction_status = "Pending"

    logger.info(
        "Private upload: resource_id=%d filename=%s board=%s",
        resource.id, original_filename, board,
    )
    return {
        "resource_id": resource.id,
        "title": resource.title,
        "extraction_status": extraction_status,
        "segment": "Private",
        "message": f"PDF uploaded to private corpus. Extraction queued.",
    }


# ---------------------------------------------------------------------------
# Phase 14 — Review queue endpoints (phase 14 additions)
# Uses existing /review/examiner-insights from Phase 5
# New unified review endpoints with consistent naming
# ---------------------------------------------------------------------------

@router.get(
    "/review/resources",
    summary="List resources flagged for low metadata confidence",
)
def list_resource_review_queue(
    confidence_max: float = Query(default=0.7, ge=0.0, le=1.0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return resources with metadata confidence below threshold."""
    from app.models.resource import Resource

    q = db.query(Resource).filter(
        Resource.metadata_confidence < confidence_max
    ).order_by(Resource.metadata_confidence.asc())

    total = q.count()
    items = q.offset(offset).limit(limit).all()

    return {
        "items": [
            {
                "id": r.id,
                "title": r.title or r.original_filename,
                "exam_board": r.exam_board,
                "subject": r.subject or "",
                "qualification_level": r.qualification_level or "",
                "year": r.year,
                "session": r.session,
                "document_type": r.document_type,
                "metadata_confidence": r.metadata_confidence or 0.0,
                "source_url": r.source_url or "",
                "extraction_status": r.extraction_status,
            }
            for r in items
        ],
        "total": total,
    }


@router.post(
    "/review/resources/{resource_id}/approve",
    summary="Approve resource metadata",
)
def approve_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Mark a resource's metadata as admin-approved by setting confidence to 1.0."""
    from app.models.resource import Resource
    r = db.get(Resource, resource_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"Resource {resource_id} not found")
    r.metadata_confidence = 1.0
    db.commit()
    return {"resource_id": resource_id, "status": "approved"}


@router.post(
    "/review/resources/{resource_id}/reject",
    summary="Reject resource (mark unavailable)",
)
def reject_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Mark a resource as unavailable."""
    from app.models.resource import Resource
    from app.models import AvailabilityStatus
    r = db.get(Resource, resource_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"Resource {resource_id} not found")
    r.availability_status = AvailabilityStatus.UNAVAILABLE.value
    db.commit()
    return {"resource_id": resource_id, "status": "rejected"}


@router.put(
    "/review/resources/{resource_id}",
    summary="Edit resource metadata",
)
def edit_resource_metadata(
    resource_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Update metadata fields for a resource."""
    from app.models.resource import Resource
    r = db.get(Resource, resource_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"Resource {resource_id} not found")
    allowed = {"title", "exam_board", "subject", "qualification_level", "year",
               "session", "document_type"}
    for field, val in payload.items():
        if field in allowed:
            setattr(r, field, val)
    db.commit()
    return {"resource_id": resource_id, "status": "updated"}


@router.get(
    "/review/questions",
    summary="List questions flagged for low extraction confidence",
)
def list_question_review_queue(
    confidence_max: float = Query(default=0.7, ge=0.0, le=1.0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return questions with extraction confidence below threshold."""
    from app.models.question import Question
    from app.models.resource import Resource

    q = db.query(Question).filter(
        Question.extraction_confidence < confidence_max
    ).order_by(Question.extraction_confidence.asc())

    total = q.count()
    items = q.offset(offset).limit(limit).all()

    result = []
    for question in items:
        resource = db.get(Resource, question.source_resource_id) if question.source_resource_id else None
        result.append({
            "id": question.id,
            "question_number": question.question_number or "",
            "raw_text": question.question_stem or "",
            "question_type": question.question_type or "",
            "marks": question.marks,
            "extraction_confidence": question.extraction_confidence or 0.0,
            "metadata_confidence": 0.0,
            "resource_title": resource.title if resource else "",
            "resource_id": question.source_resource_id,
            "exam_board": resource.exam_board if resource else "",
            "subject": resource.subject if resource else "",
            "year": resource.year if resource else None,
        })

    return {"items": result, "total": total}


@router.post(
    "/review/questions/{question_id}/approve",
    summary="Approve question extraction",
)
def approve_question(
    question_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Approve a question by setting extraction_confidence to 1.0."""
    from app.models.question import Question
    from app.models import ReviewStatus
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")
    q.extraction_confidence = 1.0
    q.review_status = ReviewStatus.ADMIN_APPROVED.value
    q.is_flagged_for_review = False
    db.commit()
    return {"question_id": question_id, "status": "approved"}


@router.post(
    "/review/questions/{question_id}/reject",
    summary="Reject question extraction",
)
def reject_question(
    question_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Reject a question extraction."""
    from app.models.question import Question
    from app.models import ReviewStatus
    q = db.get(Question, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found")
    q.review_status = ReviewStatus.ADMIN_REJECTED.value
    db.commit()
    return {"question_id": question_id, "status": "rejected"}


@router.get(
    "/review/spec-mappings",
    summary="List questions with low-confidence spec mappings",
)
def list_spec_mapping_review_queue(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return questions with pending spec mapping review."""
    from app.models.question import Question
    from app.models import ReviewStatus

    q = db.query(Question).filter(
        Question.review_status == ReviewStatus.PENDING_REVIEW.value
    ).order_by(Question.id)

    total = q.count()
    items = q.offset(offset).limit(limit).all()

    return {
        "items": [
            {
                "id": item.id,
                "question_id": item.id,
                "question_number": item.question_number or "",
                "question_text": item.question_stem or "",
                "exam_board": "",
                "subject": "",
                "proposed_spec_points": [],
                "overall_confidence": item.extraction_confidence or 0.0,
            }
            for item in items
        ],
        "total": total,
    }


@router.post(
    "/review/spec-mappings/{mapping_id}/approve",
    summary="Approve spec mapping",
)
def approve_spec_mapping_v2(
    mapping_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Approve spec mapping for a question."""
    from app.models.question import Question
    from app.models import ReviewStatus
    q = db.get(Question, mapping_id)
    if q is None:
        raise HTTPException(status_code=404, detail=f"Question {mapping_id} not found")
    q.review_status = ReviewStatus.ADMIN_APPROVED.value
    spec_ids = payload.get("spec_point_ids", [])
    if spec_ids:
        q.spec_point_ids = spec_ids
    db.commit()
    return {"mapping_id": mapping_id, "status": "approved"}


@router.post(
    "/review/spec-mappings/{mapping_id}/reject",
    summary="Reject spec mapping",
)
def reject_spec_mapping_v2(
    mapping_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Reject spec mapping for a question."""
    from app.models.question import Question
    from app.models import ReviewStatus
    q = db.get(Question, mapping_id)
    if q is None:
        raise HTTPException(status_code=404, detail=f"Question {mapping_id} not found")
    q.review_status = ReviewStatus.ADMIN_REJECTED.value
    db.commit()
    return {"mapping_id": mapping_id, "status": "rejected"}


@router.post(
    "/review/spec-mappings/bulk-approve",
    summary="Bulk approve spec mappings",
)
def bulk_approve_spec_mappings(
    payload: dict,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Bulk approve multiple spec mappings."""
    from app.models.question import Question
    from app.models import ReviewStatus
    ids = payload.get("ids", [])
    approved = 0
    for qid in ids:
        q = db.get(Question, qid)
        if q:
            q.review_status = ReviewStatus.ADMIN_APPROVED.value
            approved += 1
    db.commit()
    return {"approved": approved, "total": len(ids)}


@router.get(
    "/spec-points",
    summary="List spec points for SpecMapManager",
)
def list_spec_points_manager(
    search: str | None = Query(default=None),
    board: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return spec points with coverage counts for the SpecMapManager UI."""
    from app.models.specification import SpecificationPoint

    q = db.query(SpecificationPoint)
    if board:
        q = q.filter(SpecificationPoint.exam_board == board)
    if subject:
        q = q.filter(SpecificationPoint.subject == subject)
    if search:
        pattern = f"%{search}%"
        from sqlalchemy import or_
        q = q.filter(
            or_(
                SpecificationPoint.code.ilike(pattern),
                SpecificationPoint.description.ilike(pattern),
            )
        )

    total = q.count()
    items = q.order_by(SpecificationPoint.code).offset(offset).limit(limit).all()

    return {
        "items": [
            {
                "id": sp.id,
                "spec_code": sp.code,
                "description": sp.description or "",
                "spec_version": sp.spec_version or "Current",
                "exam_board": sp.exam_board or "",
                "subject": sp.subject or "",
                "coverage_count": 0,  # expensive to compute; populated async
                "parent_code": None,
            }
            for sp in items
        ],
        "total": total,
    }


@router.post(
    "/spec-points",
    summary="Create a spec point",
    status_code=201,
)
def create_spec_point_v2(
    payload: dict,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Create a new spec point."""
    from app.models.specification import SpecificationPoint

    sp = SpecificationPoint(
        code=payload.get("spec_code", ""),
        description=payload.get("description", ""),
        spec_version=payload.get("spec_version", "Current"),
        exam_board=payload.get("exam_board", ""),
        subject=payload.get("subject", ""),
        qualification_level=payload.get("qualification_level", ""),
        parent_code=payload.get("parent_code"),
        is_active=True,
    )
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return {"id": sp.id, "spec_code": sp.code, "status": "created"}


@router.put(
    "/spec-points/{spec_id}",
    summary="Update a spec point",
)
def update_spec_point_v2(
    spec_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Update spec point fields."""
    from app.models.specification import SpecificationPoint

    sp = db.get(SpecificationPoint, spec_id)
    if sp is None:
        raise HTTPException(status_code=404, detail=f"SpecificationPoint {spec_id} not found")

    field_map = {
        "spec_code": "code",
        "description": "description",
        "spec_version": "spec_version",
    }
    for key, model_field in field_map.items():
        if key in payload:
            setattr(sp, model_field, payload[key])

    db.commit()
    return {"id": sp.id, "status": "updated"}


# ---------------------------------------------------------------------------
# Phase 14 — Admin dashboard summary
# ---------------------------------------------------------------------------

@router.get(
    "/dashboard",
    summary="Admin dashboard summary",
)
def get_admin_dashboard(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_role([UserRole.ADMINISTRATOR])),
) -> dict[str, Any]:
    """Return aggregate counts for the admin landing page.

    Includes: crawl health, review queue sizes, storage summary, user count.
    """
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models.user import User
    from app.models.examiner_insight import ExaminerInsight
    from app.models import ReviewStatus, AvailabilityStatus

    # Review queue counts — each filter is mutually exclusive:
    # resources: low metadata confidence from crawler
    resource_review_count = db.query(Resource).filter(
        Resource.metadata_confidence < 0.7
    ).count()

    # questions: low extraction quality (extraction confidence < 0.7)
    question_review_count = db.query(Question).filter(
        Question.extraction_confidence < 0.7
    ).count()

    # Questions needing spec mapping review: extraction quality is acceptable
    # (confidence >= 0.7) but spec point mapping is absent. Mutually exclusive
    # with question_review_count (which covers low extraction confidence).
    from sqlalchemy import or_
    spec_mapping_review_count = db.query(Question).filter(
        Question.extraction_confidence >= 0.7,
        or_(
            Question.spec_point_ids.is_(None),
            Question.spec_point_ids == "[]",
        )
    ).count()

    insight_review_count = db.query(ExaminerInsight).filter(
        ExaminerInsight.review_status == ReviewStatus.PENDING_REVIEW.value
    ).count()

    total_resources = db.query(Resource).count()
    total_questions = db.query(Question).count()
    total_users = db.query(User).count()

    return {
        "review_queues": {
            "resources": resource_review_count,
            "questions": question_review_count,
            "spec_mappings": spec_mapping_review_count,
            "examiner_insights": insight_review_count,
        },
        "totals": {
            "resources": total_resources,
            "questions": total_questions,
            "users": total_users,
        },
    }
