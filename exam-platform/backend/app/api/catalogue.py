"""
app/api/catalogue.py — Catalogue search and resource detail API endpoints.

Endpoints:
  GET /api/catalogue/search     — search and filter resources
  GET /api/catalogue/{id}       — full resource detail with related resources

These endpoints are public (no authentication required) so students can
discover available materials without logging in.

Performance target: <1 second response time (NFR-002).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AvailabilityStatus,
    DocumentType,
    ExamBoard,
    ExtractionStatus,
    QualificationLevel,
    Segment,
    Session as ExamSession,
    Tier,
    UserRole,
)
from app.models.resource import Resource
from app.schemas.resource import ResourceListItem, ResourceResponse, ResourceCopyItem
from app.services.search.catalogue_search import (
    get_resource_with_related,
    search_resources,
)
from app.services.auth.rbac import get_current_user_optional

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/catalogue", tags=["catalogue"])


# ---------------------------------------------------------------------------
# Response schemas (extended for Phase 6)
# ---------------------------------------------------------------------------


class CatalogueSearchResponse(BaseModel):
    """Paginated catalogue search response."""
    results: list[ResourceListItem]
    total: int
    page: int
    page_size: int


class ResourceDetailResponse(ResourceResponse):
    """Full resource detail with related resources and download URL."""
    related_resources: list[ResourceListItem] = []
    download_url: str | None = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# GET /api/catalogue/search
# ---------------------------------------------------------------------------


@router.get(
    "/search",
    response_model=CatalogueSearchResponse,
    summary="Search and filter the resource catalogue",
)
def catalogue_search(
    board: str | None = Query(default=None, description="Exam board (e.g. AQA, OCR)"),
    subject: str | None = Query(default=None, description="Subject (partial match)"),
    qualification_level: str | None = Query(default=None, description="GCSE, A_LEVEL, etc."),
    year: int | None = Query(default=None, description="Publication year"),
    session: str | None = Query(default=None, description="Session (MayJune, January, etc.)"),
    tier: str | None = Query(default=None, description="Foundation or Higher"),
    component: str | None = Query(default=None, description="Paper component"),
    document_type: str | None = Query(default=None, description="PastPaper, MarkScheme, etc."),
    q: str | None = Query(default=None, description="Free-text search across title and metadata"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=50, ge=1, le=200, description="Results per page"),
    include_fixtures: bool = Query(default=False, description="Include fixture/test resources (admin only)"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_optional),
) -> CatalogueSearchResponse:
    """Search and filter the resource catalogue with AND logic across all filters.

    All filter parameters are optional. When multiple are provided, they are
    combined with AND logic. Free-text search (q) searches across title,
    subject, subject_code, and original filename.

    Results are paginated. The ``total`` field always reflects the full
    matching record count, regardless of ``page_size``.

    Performance: <1 second on production dataset (NFR-002).
    """
    # Only allow administrators to include fixtures; silently ignore for others
    effective_include_fixtures = (
        include_fixtures
        and current_user is not None
        and current_user.role == UserRole.ADMINISTRATOR.value
    )

    result = search_resources(
        db,
        board=board,
        subject=subject,
        qualification_level=qualification_level,
        year=year,
        session=session,
        tier=tier,
        component=component,
        document_type=document_type,
        q=q,
        page=page,
        page_size=page_size,
        include_fixtures=effective_include_fixtures,
    )

    items = []
    for r in result.results:
        item = ResourceListItem.model_validate(r)
        # Use duplicate count set by dedup logic (transient attribute)
        dup_count = getattr(r, '_duplicate_count', 1)
        item.duplicate_count = dup_count if dup_count else 1
        items.append(item)

    return CatalogueSearchResponse(
        results=items,
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


# ---------------------------------------------------------------------------
# GET /api/catalogue/{resource_id}
# ---------------------------------------------------------------------------


@router.get(
    "/{resource_id}/copies",
    response_model=list[ResourceCopyItem],
    summary="Get all copies of a deduplicated resource",
)
def resource_copies(
    resource_id: int,
    db: Session = Depends(get_db),
) -> list[ResourceCopyItem]:
    """Return all copies sharing the same composite key as the given resource.

    Copies are resources with the same (title, exam_board, subject, year,
    session, document_type, component) combination, excluding the original.

    Returns empty list if no copies exist.
    Raises 404 if the resource_id does not exist.
    """
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(
            status_code=404,
            detail=f"Resource {resource_id} not found.",
        )

    copies = (
        db.query(Resource)
        .filter(
            Resource.id != resource_id,
            Resource.title == resource.title,
            Resource.exam_board == resource.exam_board,
            Resource.subject == resource.subject,
            Resource.year == resource.year,
            Resource.session == resource.session,
            Resource.document_type == resource.document_type,
            Resource.component == resource.component,
        )
        .all()
    )

    return [ResourceCopyItem.model_validate(c) for c in copies]


@router.get(
    "/{resource_id}",
    response_model=ResourceDetailResponse,
    summary="Get full resource metadata with related resources",
)
def resource_detail(
    resource_id: int,
    db: Session = Depends(get_db),
) -> ResourceDetailResponse:
    """Return full metadata for a single resource, including related resources
    in the same ResourceGroup and a download URL.

    Related resources are the mark scheme, examiner report, and other
    documents bundled with the same paper (identified by shared ResourceGroup).

    Raises:
        404: If no resource with the given ID exists.
    """
    detail = get_resource_with_related(resource_id, db)
    if detail is None:
        raise HTTPException(
            status_code=404,
            detail=f"Resource {resource_id} not found.",
        )

    response = ResourceDetailResponse.model_validate(detail.resource)
    response.related_resources = [
        ResourceListItem.model_validate(r) for r in detail.related_resources
    ]
    response.download_url = detail.download_url
    return response
