"""
app/services/search/catalogue_search.py — Catalogue resource search service.

Provides:
  search_resources(filters, db) — filter and paginate Resource records
  get_resource_with_related(resource_id, db) — full resource + related resources

Filtering logic:
  - All filters are ANDed together.
  - Free-text query (q) searches case-insensitively in title, subject, subject_code.
  - Results are ordered by year DESC, then title ASC.
  - Response time target: <1 second on datasets up to 100k resources (NFR-002).

Phase 6 does not require authentication for catalogue search (public endpoint).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.resource import Resource, ResourceGroup


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class CatalogueSearchResult:
    """Paginated catalogue search result."""
    results: list[Resource]
    total: int
    page: int
    page_size: int


@dataclass
class ResourceDetailResult:
    """Full resource with related resources in the same ResourceGroup."""
    resource: Resource
    related_resources: list[Resource]
    download_url: str


# ---------------------------------------------------------------------------
# search_resources
# ---------------------------------------------------------------------------


def search_resources(
    db: Session,
    *,
    board: Optional[str] = None,
    subject: Optional[str] = None,
    qualification_level: Optional[str] = None,
    year: Optional[int] = None,
    session: Optional[str] = None,
    tier: Optional[str] = None,
    component: Optional[str] = None,
    document_type: Optional[str] = None,
    q: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
    include_fixtures: bool = False,
) -> CatalogueSearchResult:
    """Filter and paginate Resource records.

    Args:
        db: Active SQLAlchemy session.
        board: ExamBoard string value filter.
        subject: Case-insensitive substring match on subject field.
        qualification_level: QualificationLevel string value filter.
        year: Exact year match.
        session: ExamSession string value filter.
        tier: Tier string value filter.
        component: Exact component match.
        document_type: DocumentType string value filter.
        q: Free-text search across title, subject, subject_code fields.
        page: 1-based page number.
        page_size: Number of results per page.
        include_fixtures: If True, include fixture resources (admin only).

    Returns:
        CatalogueSearchResult with results, total count, page, page_size.
    """
    query = db.query(Resource)

    # Exclude fixture resources by default
    if not include_fixtures:
        query = query.filter(Resource.is_fixture.is_(False))

    # Structured filters (AND logic)
    if board:
        query = query.filter(Resource.exam_board == board.upper())
    if subject:
        query = query.filter(Resource.subject.ilike(f"%{subject}%"))
    if qualification_level:
        query = query.filter(Resource.qualification_level == qualification_level)
    if year is not None:
        query = query.filter(Resource.year == year)
    if session:
        query = query.filter(Resource.session == session)
    if tier:
        query = query.filter(Resource.tier == tier)
    if component:
        query = query.filter(Resource.component.ilike(f"%{component}%"))
    if document_type:
        query = query.filter(Resource.document_type == document_type)

    # Free-text search across multiple fields
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                Resource.title.ilike(pattern),
                Resource.subject.ilike(pattern),
                Resource.subject_code.ilike(pattern),
                Resource.original_filename.ilike(pattern),
            )
        )

    # Total count before pagination (based on distinct titles for dedup)
    total = query.count()

    # Pagination — for deduplication, get representative rows
    # by selecting MIN(id) per composite key group
    offset = (page - 1) * page_size

    # Deduplication: get one resource per (title, exam_board, subject, year,
    # session, document_type, component) combination. Use a subquery to find
    # the minimum id per group, then join back to get full Resource objects.
    try:
        dedup_subq = (
            query
            .with_entities(
                func.min(Resource.id).label("min_id"),
                func.count(Resource.id).label("dup_count"),
            )
            .group_by(
                Resource.title,
                Resource.exam_board,
                Resource.subject,
                Resource.year,
                Resource.session,
                Resource.document_type,
                Resource.component,
            )
            .order_by(Resource.year.desc(), Resource.title.asc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        result_objs = []
        for row in dedup_subq:
            resource = db.get(Resource, row.min_id)
            if resource:
                # Attach the duplicate count as a transient attribute
                resource._duplicate_count = row.dup_count  # type: ignore[attr-defined]
                result_objs.append(resource)

        # Recompute total based on distinct groups
        total_distinct = (
            query
            .with_entities(func.count().label("cnt"))
            .group_by(
                Resource.title,
                Resource.exam_board,
                Resource.subject,
                Resource.year,
                Resource.session,
                Resource.document_type,
                Resource.component,
            )
            .count()
        )

        return CatalogueSearchResult(
            results=result_objs,
            total=total_distinct,
            page=page,
            page_size=page_size,
        )
    except Exception:
        # Fallback: return non-deduplicated results
        results = (
            query
            .order_by(Resource.year.desc(), Resource.title.asc())
            .offset(offset)
            .limit(page_size)
            .all()
        )
        return CatalogueSearchResult(
            results=results,
            total=total,
            page=page,
            page_size=page_size,
        )


# ---------------------------------------------------------------------------
# get_resource_with_related
# ---------------------------------------------------------------------------


def get_resource_with_related(
    resource_id: int,
    db: Session,
) -> Optional[ResourceDetailResult]:
    """Fetch a Resource by ID with its related resources and download URL.

    Related resources are all other Resources in the same ResourceGroup
    (e.g., mark scheme and examiner report paired with a question paper).

    Args:
        resource_id: Primary key of the Resource.
        db: Active SQLAlchemy session.

    Returns:
        ResourceDetailResult or None if not found.
    """
    resource = db.get(Resource, resource_id)
    if resource is None:
        return None

    # Find related resources in the same resource group
    related: list[Resource] = []
    if resource.resource_group_id is not None:
        related = (
            db.query(Resource)
            .filter(
                Resource.resource_group_id == resource.resource_group_id,
                Resource.id != resource_id,
            )
            .all()
        )

    # Build download URL — served by /api/downloads/resource/{id} (T141)
    download_url = f"/api/downloads/resource/{resource_id}"

    return ResourceDetailResult(
        resource=resource,
        related_resources=related,
        download_url=download_url,
    )
