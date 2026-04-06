"""
app/api/system.py — System status endpoint.

Endpoints:
  GET /api/system/status — public endpoint returning platform status for first-run detection
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.crawl_log import CrawlLog, CRAWL_STATUS_RUNNING
from app.models.question import Question
from app.models.resource import Resource
from app.models.user import User
from app.models import UserRole
from app.schemas.system import ActiveCrawlInfo, SystemStatusResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/system", tags=["system"])


@router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="Get platform system status (public)",
)
def get_system_status(db: Session = Depends(get_db)) -> SystemStatusResponse:
    """Return system status used for first-run detection and onboarding progress.

    This endpoint is public (no authentication required) so the frontend can
    determine whether to show the setup wizard before any user is logged in.
    """
    # User counts
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    admin_count = db.scalar(
        select(func.count()).select_from(User).where(User.role == UserRole.ADMINISTRATOR.value)
    ) or 0
    has_admin_user = admin_count > 0

    # Resource counts
    total_resources = db.scalar(select(func.count()).select_from(Resource)) or 0
    fixture_resource_count = db.scalar(
        select(func.count()).select_from(Resource).where(Resource.is_fixture.is_(True))
    ) or 0
    real_resource_count = total_resources - fixture_resource_count
    has_real_resources = real_resource_count > 0

    # Question counts
    total_questions = db.scalar(select(func.count()).select_from(Question)) or 0

    # Reviewed questions — check review_status column
    reviewed_question_count = 0
    try:
        reviewed_question_count = db.scalar(
            select(func.count()).select_from(Question).where(
                Question.review_status.in_(["AdminApproved", "AdminRejected"])
            )
        ) or 0
    except Exception:
        pass

    # Paper count — try paper_builds table
    paper_count = 0
    try:
        from app.models.paper_build import PaperBuild
        paper_count = db.scalar(select(func.count()).select_from(PaperBuild)) or 0
    except Exception:
        pass

    # Distinct subjects from real resources
    distinct_subjects = db.scalar(
        select(func.count(distinct(Resource.subject)))
        .select_from(Resource)
        .where(Resource.is_fixture.is_(False))
        .where(Resource.subject.isnot(None))
    ) or 0

    # Active crawl
    active_crawl = None
    running = db.execute(
        select(CrawlLog.id, CrawlLog.board, CrawlLog.status)
        .where(CrawlLog.status == CRAWL_STATUS_RUNNING)
        .limit(1)
    ).first()
    if running:
        active_crawl = ActiveCrawlInfo(
            crawl_id=running[0],
            board=running[1],
            status=running[2],
        )

    return SystemStatusResponse(
        is_first_run=not has_admin_user,
        has_admin_user=has_admin_user,
        has_real_resources=has_real_resources,
        total_users=total_users,
        total_resources=total_resources,
        fixture_resource_count=fixture_resource_count,
        real_resource_count=real_resource_count,
        total_questions=total_questions,
        reviewed_question_count=reviewed_question_count,
        paper_count=paper_count,
        distinct_subjects=distinct_subjects,
        active_crawl=active_crawl,
    )
