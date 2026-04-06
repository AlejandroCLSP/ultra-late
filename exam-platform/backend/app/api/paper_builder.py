"""
app/api/paper_builder.py — Paper Builder API endpoints.

Phase 7 endpoints:
  POST   /api/builder/papers                               — create paper build
  GET    /api/builder/papers                               — list user's papers
  GET    /api/builder/papers/{id}                          — get paper with sections
  PUT    /api/builder/papers/{id}                          — update paper metadata
  DELETE /api/builder/papers/{id}                          — delete paper
  POST   /api/builder/papers/{id}/sections                 — add section
  PUT    /api/builder/papers/{id}/sections/{sid}           — update section
  DELETE /api/builder/papers/{id}/sections/{sid}           — delete section
  POST   /api/builder/papers/{id}/sections/{sid}/questions — add question
  DELETE /api/builder/papers/{id}/sections/{sid}/questions/{qid} — remove question
  PUT    /api/builder/papers/{id}/sections/{sid}/questions/reorder — reorder questions
  PUT    /api/builder/papers/{id}/sections/reorder         — reorder sections
  GET    /api/builder/papers/{id}/suggest                  — smart suggest
  POST   /api/builder/papers/{id}/check-duplicate          — duplicate check

Phase 9 additions:
  PUT    /api/builder/papers/{id}/status                   — Draft/Final/Archived status + watermark

Phase 10 additions:
  GET    /api/builder/papers/{id}/qa-report                — run QA checks, return report
  GET    /api/builder/papers/{id}/versions                 — list version history
  GET    /api/builder/papers/{id}/versions/{vid}           — get version detail
  POST   /api/builder/papers/{id}/versions                 — explicit save with label
  POST   /api/builder/papers/{id}/versions/{vid}/restore   — restore a version
  GET    /api/builder/papers/{id}/versions/{va}/diff/{vb}  — diff two versions
  POST   /api/builder/papers/{id}/batch-variants           — generate N randomised variants
  POST   /api/builder/batch-generate                       — generate N distinct papers
  GET    /api/builder/batch/{task_id}/status               — poll batch task status

Role enforcement: Teacher+ required for all endpoints.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import UserRole
from app.models.user import User
# Ensure all models are imported before SQLAlchemy resolves forward references
import app.models.examiner_insight  # noqa: F401
import app.models.question_group  # noqa: F401
from app.schemas.paper_build import (
    BatchDifferentRequest,
    BatchStatusResponse,
    BatchVariantRequest,
    DuplicateWarning,
    PaperBuildCreate,
    PaperBuildList,
    PaperBuildResponse,
    PaperBuildUpdate,
    PaperQuestionAdd,
    PaperQuestionResponse,
    PaperSectionCreate,
    PaperSectionResponse,
    PaperSectionUpdate,
    PaperVersionListItem,
    PaperVersionResponse,
    PaperVersionSave,
    QACheckResultResponse,
    QAReportResponse,
    ReorderRequest,
    SmartSuggestResponse,
    VersionDiffResponse,
)
from app.schemas.heatmap import CoverageStats, HeatmapResponse
from app.services.auth.rbac import require_role
from app.services.heatmap_service import (
    get_coverage_stats,
    get_paper_coverage_heatmap,
)
from app.services.paper_builder import builder_service
from app.services.paper_builder.batch_generator import (
    generate_different_papers,
    generate_variants,
    get_batch_task_status,
)
from app.services.paper_builder.duplicate_detector import check_duplicate
from app.services.paper_builder.qa_checker import run_qa_checks
from app.services.paper_builder.smart_suggest import suggest_questions
from app.services.paper_builder.version_service import (
    create_version,
    diff_versions,
    get_version,
    list_versions,
    restore_version,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/builder", tags=["paper-builder"])

# Shorthand: Teacher and above can access all builder routes
_BUILDER_ROLES = [
    UserRole.TEACHER,
    UserRole.ELEVATED_TEACHER,
    UserRole.ADMINISTRATOR,
]


# ---------------------------------------------------------------------------
# Paper CRUD
# ---------------------------------------------------------------------------

@router.post(
    "/papers",
    response_model=PaperBuildResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new paper build",
)
def create_paper(
    payload: PaperBuildCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperBuildResponse:
    """Create a new PaperBuild owned by the authenticated teacher."""
    paper = builder_service.create_paper(
        db=db,
        created_by=current_user.id,
        **payload.model_dump(exclude_none=True),
    )
    return _paper_to_response(paper)


@router.get(
    "/papers",
    response_model=list[PaperBuildList],
    summary="List the current user's paper builds",
)
def list_papers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> list[PaperBuildList]:
    """Return all papers owned by the authenticated user."""
    papers = builder_service.list_user_papers(db, current_user.id)
    return [PaperBuildList.model_validate(p) for p in papers]


@router.get(
    "/papers/{paper_id}",
    response_model=PaperBuildResponse,
    summary="Get paper detail with sections and questions",
)
def get_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperBuildResponse:
    """Return full paper detail including all sections and questions."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found.",
        )
    _assert_owner_or_admin(paper, current_user)
    return _paper_to_response(paper)


@router.put(
    "/papers/{paper_id}",
    response_model=PaperBuildResponse,
    summary="Update paper metadata",
)
def update_paper(
    paper_id: int,
    payload: PaperBuildUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperBuildResponse:
    """Update the title, subject, duration, and other metadata fields."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    updated = builder_service.update_paper_metadata(
        db, paper_id, **payload.model_dump(exclude_none=True)
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} could not be updated.")
    return _paper_to_response(updated)


@router.delete(
    "/papers/{paper_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a paper build",
)
def delete_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> None:
    """Delete a PaperBuild and all its sections and questions."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    builder_service.delete_paper(db, paper_id)


# ---------------------------------------------------------------------------
# Section CRUD
# ---------------------------------------------------------------------------

@router.post(
    "/papers/{paper_id}/sections",
    response_model=PaperSectionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a section to a paper",
)
def add_section(
    paper_id: int,
    payload: PaperSectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperSectionResponse:
    """Add a new PaperSection to the paper."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    section = builder_service.add_section(
        db=db,
        paper_id=paper_id,
        title=payload.title,
        instructions=payload.instructions,
        question_type_descriptor=payload.question_type_descriptor,
        order_index=payload.order_index,
    )
    return PaperSectionResponse.model_validate(section)


@router.put(
    "/papers/{paper_id}/sections/reorder",
    response_model=dict,
    summary="Reorder sections",
)
def reorder_sections(
    paper_id: int,
    payload: ReorderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> dict:
    """Reorder sections by providing their IDs in the desired new order."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    builder_service.reorder_sections(db, paper_id, payload.ordered_ids)
    return {"status": "ok"}


@router.put(
    "/papers/{paper_id}/sections/{section_id}",
    response_model=PaperSectionResponse,
    summary="Update a section",
)
def update_section(
    paper_id: int,
    section_id: int,
    payload: PaperSectionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperSectionResponse:
    """Update a PaperSection's title, instructions, or type descriptor."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    section = builder_service.update_section(
        db, paper_id, section_id, **payload.model_dump(exclude_none=True)
    )
    if section is None:
        raise HTTPException(
            status_code=404,
            detail=f"Section {section_id} not found in paper {paper_id}.",
        )
    return PaperSectionResponse.model_validate(section)


@router.delete(
    "/papers/{paper_id}/sections/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a section",
)
def delete_section(
    paper_id: int,
    section_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> None:
    """Remove a section and all its questions from the paper."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    deleted = builder_service.remove_section(db, paper_id, section_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Section {section_id} not found in paper {paper_id}.",
        )


# ---------------------------------------------------------------------------
# Question Placement
# ---------------------------------------------------------------------------

@router.post(
    "/papers/{paper_id}/sections/{section_id}/questions",
    response_model=PaperQuestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a question to a section",
)
def add_question(
    paper_id: int,
    section_id: int,
    payload: PaperQuestionAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperQuestionResponse:
    """Add a question to a section. Multi-part group siblings are added automatically."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    try:
        created = builder_service.add_question(
            db=db,
            paper_id=paper_id,
            section_id=section_id,
            question_id=payload.question_id,
            order_index=payload.order_index,
            answer_space_override=payload.answer_space_override,
            tier_assignment=payload.tier_assignment,
            custom_marks=payload.custom_marks,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    # Return the first created PaperQuestion (the one explicitly requested)
    return PaperQuestionResponse.model_validate(created[0])


@router.put(
    "/papers/{paper_id}/sections/{section_id}/questions/reorder",
    response_model=dict,
    summary="Reorder questions within a section",
)
def reorder_questions(
    paper_id: int,
    section_id: int,
    payload: ReorderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> dict:
    """Reorder questions within a section by providing PaperQuestion IDs in new order."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    builder_service.reorder_questions(db, section_id, payload.ordered_ids)
    return {"status": "ok"}


@router.delete(
    "/papers/{paper_id}/sections/{section_id}/questions/{paper_question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a question from a section",
)
def remove_question(
    paper_id: int,
    section_id: int,
    paper_question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> None:
    """Remove a PaperQuestion. Multi-part siblings are also removed."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    deleted = builder_service.remove_question(
        db, paper_id, section_id, paper_question_id
    )
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"PaperQuestion {paper_question_id} not found.",
        )


# ---------------------------------------------------------------------------
# Tier assignment endpoint (Phase 11 — T276)
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BaseModelTier  # noqa: E402

class _TierAssignmentRequest(_BaseModelTier):
    tier_assignment: str


@router.patch(
    "/papers/{paper_id}/questions/{paper_question_id}/tier",
    summary="Set tier assignment for a question in tiered paper mode",
)
def set_tier_assignment(
    paper_id: int,
    paper_question_id: int,
    body: _TierAssignmentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> dict:
    """Set the tier_assignment field on a PaperQuestion.

    Valid values: "Foundation", "Higher", "Shared"
    Only valid when the paper has tiered_mode=True.
    """
    from sqlalchemy import select
    from app.models.paper_build import PaperBuild, PaperQuestion

    valid_tiers = {"Foundation", "Higher", "Shared"}
    if body.tier_assignment not in valid_tiers:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid tier_assignment {body.tier_assignment!r}. Valid: {sorted(valid_tiers)}",
        )

    # Load paper (authorisation check)
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    if not getattr(paper, "tiered_mode", False):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot set tier_assignment on a paper that is not in tiered mode.",
        )

    # Find the PaperQuestion across all sections
    pq_stmt = select(PaperQuestion).where(PaperQuestion.id == paper_question_id)
    pq = db.scalar(pq_stmt)
    if pq is None:
        raise HTTPException(status_code=404, detail=f"PaperQuestion {paper_question_id} not found.")

    pq.tier_assignment = body.tier_assignment
    db.commit()
    db.refresh(pq)

    return {"paper_question_id": paper_question_id, "tier_assignment": pq.tier_assignment}


# ---------------------------------------------------------------------------
# Smart Suggest endpoint (T190)
# ---------------------------------------------------------------------------

@router.get(
    "/papers/{paper_id}/suggest",
    response_model=SmartSuggestResponse,
    summary="Smart suggest: get complementary question suggestions",
)
def smart_suggest(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> SmartSuggestResponse:
    """Return suggested questions that complement the current paper's coverage."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    return suggest_questions(db, paper_id)


# ---------------------------------------------------------------------------
# Duplicate Check endpoint (T191)
# ---------------------------------------------------------------------------

from pydantic import BaseModel as _BaseModel


class DuplicateCheckRequest(_BaseModel):
    question_id: int


@router.post(
    "/papers/{paper_id}/check-duplicate",
    response_model=DuplicateWarning,
    summary="Check if a question is a near-duplicate of ones already on the paper",
)
def check_duplicate_endpoint(
    paper_id: int,
    payload: DuplicateCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> DuplicateWarning:
    """Return a DuplicateWarning if the question is a near-duplicate."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)
    return check_duplicate(db, paper_id, payload.question_id)


# ---------------------------------------------------------------------------
# Phase 9: Draft / Final status management endpoint (T234)
# ---------------------------------------------------------------------------

class StatusUpdateRequest(_BaseModel):
    """Request body for paper status update."""
    status: str
    watermark_override: str | None = None


@router.put(
    "/papers/{paper_id}/status",
    response_model=PaperBuildResponse,
    summary="Update the lifecycle status of a paper (Draft / Final / Archived)",
)
def update_paper_status_endpoint(
    paper_id: int,
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperBuildResponse:
    """Update the lifecycle status of a paper.

    Status transitions:
    - Draft  → auto-applies DRAFT watermark (unless watermark_override supplied)
    - Final  → auto-removes DRAFT watermark
    - Archived → no watermark change

    A version snapshot is automatically saved on every status transition.

    ``watermark_override``:
      - Omit / null: apply automatic watermark rules (default)
      - Empty string "": explicitly clear the watermark
      - Any text: set as the watermark text verbatim
    """
    allowed = {"Draft", "Final", "Archived"}
    if payload.status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status {payload.status!r}. Must be one of: {sorted(allowed)}",
        )

    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    updated = builder_service.update_paper_status(
        db,
        paper_id,
        new_status=payload.status,
        watermark_override=payload.watermark_override,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")

    return _paper_to_response(updated)


# ---------------------------------------------------------------------------
# Phase 10: QA Report endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/papers/{paper_id}/qa-report",
    response_model=QAReportResponse,
    summary="Run QA checks on a paper and return the report",
)
def get_qa_report(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> QAReportResponse:
    """Run all QA checks against a paper and return the report.

    Blocking failures prevent export. Warnings allow export with confirmation.
    """
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    report = run_qa_checks(paper, db)
    return QAReportResponse(
        paper_id=paper_id,
        export_blocked=report.export_blocked,
        has_warnings=report.has_warnings,
        pass_count=report.pass_count,
        warn_count=report.warn_count,
        fail_count=report.fail_count,
        checks=[
            QACheckResultResponse(
                name=c.name,
                status=c.status,
                severity=c.severity.value,
                message=c.message,
            )
            for c in report.checks
        ],
    )


# ---------------------------------------------------------------------------
# Phase 10: Version history endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/papers/{paper_id}/versions",
    response_model=list[PaperVersionListItem],
    summary="List all versions of a paper (reverse chronological)",
)
def list_paper_versions(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> list[PaperVersionListItem]:
    """Return all saved versions for a paper, newest first."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    versions = list_versions(db, paper_id)
    return [PaperVersionListItem.model_validate(v) for v in versions]


@router.get(
    "/papers/{paper_id}/versions/{version_id}",
    response_model=PaperVersionResponse,
    summary="Get a specific version (including full snapshot)",
)
def get_paper_version(
    paper_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperVersionResponse:
    """Return a specific version snapshot."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    version = get_version(db, version_id)
    if version is None or version.paper_build_id != paper_id:
        raise HTTPException(status_code=404, detail=f"Version {version_id} not found.")
    return PaperVersionResponse.model_validate(version)


@router.post(
    "/papers/{paper_id}/versions",
    response_model=PaperVersionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Explicitly save a named version",
)
def save_paper_version(
    paper_id: int,
    payload: PaperVersionSave,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperVersionResponse:
    """Create a named version snapshot of the current paper state."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    version = create_version(
        db,
        paper_build_id=paper_id,
        label=payload.label,
        trigger="manual",
        created_by=current_user.id,
    )
    return PaperVersionResponse.model_validate(version)


@router.post(
    "/papers/{paper_id}/versions/{version_id}/restore",
    response_model=PaperVersionResponse,
    summary="Restore a paper to a previous version",
)
def restore_paper_version(
    paper_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> PaperVersionResponse:
    """Restore the paper to a previous version.

    Before restoring, a snapshot of the current state is automatically saved
    so the user can undo the restore if needed.
    """
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    version = get_version(db, version_id)
    if version is None or version.paper_build_id != paper_id:
        raise HTTPException(status_code=404, detail=f"Version {version_id} not found.")

    restored = restore_version(db, paper_build_id=paper_id, version_id=version_id)
    if restored is None:
        raise HTTPException(status_code=404, detail="Restore failed.")
    return PaperVersionResponse.model_validate(restored)


@router.get(
    "/papers/{paper_id}/versions/{version_id_a}/diff/{version_id_b}",
    response_model=VersionDiffResponse,
    summary="Show diff between two versions",
)
def diff_paper_versions(
    paper_id: int,
    version_id_a: int,
    version_id_b: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> VersionDiffResponse:
    """Return the difference between two version snapshots."""
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    result = diff_versions(db, version_id_a, version_id_b)
    if result is None:
        raise HTTPException(status_code=404, detail="One or both versions not found.")
    return result


# ---------------------------------------------------------------------------
# Phase 10: Batch generation endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/papers/{paper_id}/batch-variants",
    response_model=BatchStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate N randomised variants of a paper (Mode A)",
)
def create_batch_variants(
    paper_id: int,
    payload: BatchVariantRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> BatchStatusResponse:
    """Start async generation of N randomised-order variants of the paper.

    Returns a task_id for polling via GET /api/builder/batch/{task_id}/status.
    """
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")
    _assert_owner_or_admin(paper, current_user)

    task_id = generate_variants(
        db=db,
        paper_build_id=paper_id,
        num_variants=payload.num_variants,
        randomise_scope=payload.randomise_scope,
        seed=payload.seed,
        created_by=current_user.id,
    )
    return BatchStatusResponse(
        task_id=task_id,
        status="pending",
        progress=0,
        papers_generated=0,
        total_requested=payload.num_variants,
        paper_ids=[],
    )


@router.post(
    "/batch-generate",
    response_model=BatchStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Generate N distinct papers from filter criteria (Mode B)",
)
def create_batch_different(
    payload: BatchDifferentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> BatchStatusResponse:
    """Start async generation of N distinct papers from the question bank.

    Each paper draws from the question pool without repeats across papers.
    """
    task_id = generate_different_papers(
        db=db,
        num_papers=payload.num_papers,
        marks_per_paper=payload.marks_per_paper,
        board=payload.board,
        subject=payload.subject,
        topic=payload.topic,
        qualification_level=payload.qualification_level,
        created_by=current_user.id,
    )
    return BatchStatusResponse(
        task_id=task_id,
        status="pending",
        progress=0,
        papers_generated=0,
        total_requested=payload.num_papers,
        paper_ids=[],
    )


@router.get(
    "/batch/{task_id}/status",
    response_model=BatchStatusResponse,
    summary="Poll the status of a batch generation task",
)
def batch_task_status(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> BatchStatusResponse:
    """Return current status of a batch generation task."""
    result = get_batch_task_status(task_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Batch task {task_id!r} not found.")
    return result


# ---------------------------------------------------------------------------
# Phase 13 — Spec Coverage Heatmap endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/papers/{paper_id}/coverage-heatmap",
    response_model=HeatmapResponse,
    summary="Paper-specific spec coverage heatmap",
)
def paper_coverage_heatmap(
    paper_id: int,
    board: str = "",
    subject: str = "",
    level: str = "",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> HeatmapResponse:
    """Return a spec coverage heatmap for the given paper.

    Cells are coloured by coverage state:
      - on_paper    : covered by a question on this paper
      - in_bank     : in the question bank but not on this paper
      - pre_reform  : only pre-reform questions available
      - not_in_bank : no questions at all (gap)

    If board/subject/level are not provided, they are inferred from the paper.
    """
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")

    _assert_owner_or_admin(paper, current_user)

    # Infer board/subject/level from paper if not explicitly supplied
    effective_board = board or (paper.board_attribution or "")
    effective_subject = subject or (paper.subject or "")
    effective_level = level or (paper.qualification_level or "")

    if not effective_board or not effective_subject or not effective_level:
        raise HTTPException(
            status_code=422,
            detail=(
                "board, subject, and level are required either as query params "
                "or must be set on the paper."
            ),
        )

    return get_paper_coverage_heatmap(
        db=db,
        paper_build_id=paper_id,
        board=effective_board,
        subject=effective_subject,
        level=effective_level,
    )


@router.get(
    "/papers/{paper_id}/coverage-stats",
    response_model=CoverageStats,
    summary="Lightweight spec coverage statistics for a paper",
)
def paper_coverage_stats(
    paper_id: int,
    board: str = "",
    subject: str = "",
    level: str = "",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(_BUILDER_ROLES)),
) -> CoverageStats:
    """Return lightweight coverage statistics for the compact heatmap panel.

    Returns covered count, uncovered count, and coverage percentage.
    Faster than the full heatmap — intended for live updates in the builder.
    """
    paper = builder_service.get_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail=f"Paper {paper_id} not found.")

    _assert_owner_or_admin(paper, current_user)

    effective_board = board or (paper.board_attribution or "")
    effective_subject = subject or (paper.subject or "")
    effective_level = level or (paper.qualification_level or "")

    if not effective_board or not effective_subject or not effective_level:
        raise HTTPException(
            status_code=422,
            detail=(
                "board, subject, and level are required either as query params "
                "or must be set on the paper."
            ),
        )

    return get_coverage_stats(
        db=db,
        paper_build_id=paper_id,
        board=effective_board,
        subject=effective_subject,
        level=effective_level,
    )


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _paper_to_response(paper) -> PaperBuildResponse:
    """Convert a PaperBuild ORM object to a PaperBuildResponse schema."""
    return PaperBuildResponse.model_validate(paper)


def _assert_owner_or_admin(paper, current_user: User) -> None:
    """Raise 403 if the user does not own the paper and is not an admin."""
    from app.services.auth.rbac import _user_satisfies_role
    if _user_satisfies_role(current_user.role, {UserRole.ADMINISTRATOR.value}):
        return
    if paper.created_by is not None and paper.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this paper.",
        )
