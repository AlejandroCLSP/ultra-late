"""
services/paper_builder/smart_suggest.py — Smart Suggest service.

Analyses the current paper's spec coverage and marks distribution,
then suggests complementary questions to balance the paper.

Algorithm:
  1. Identify spec point IDs already covered by questions on the paper.
  2. Query for questions that cover uncovered spec points (same board/subject/level).
  3. If no spec points are available, fall back to returning questions not yet
     on the paper ordered by marks (prefer medium-weight questions).
  4. Return up to MAX_SUGGESTIONS ranked suggestions with a reason string.

No ML models — purely algorithmic based on spec point coverage gaps.
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.paper_build import PaperBuild, PaperQuestion, PaperSection
from app.models.question import Question
from app.models.specification import SpecificationPoint
from app.schemas.paper_build import SmartSuggestItem, SmartSuggestResponse

logger = logging.getLogger(__name__)

MAX_SUGGESTIONS = 10


def suggest_questions(db: Session, paper_id: int) -> SmartSuggestResponse:
    """Suggest complementary questions for the given paper.

    Returns a SmartSuggestResponse with up to MAX_SUGGESTIONS items.
    """
    # Fetch the paper with its sections and questions
    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        return SmartSuggestResponse(suggestions=[], total_suggestions=0)

    # Collect all question IDs already on the paper
    existing_pqs = db.execute(
        select(PaperQuestion)
        .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
        .where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()
    existing_q_ids: set[int] = {pq.question_id for pq in existing_pqs}

    # Collect spec point IDs covered by existing questions
    covered_spec_ids: set[int] = set()
    paper_board: Optional[str] = paper.board_attribution
    paper_subject: Optional[str] = paper.subject
    paper_level: Optional[str] = paper.qualification_level

    existing_questions = db.execute(
        select(Question).where(Question.id.in_(existing_q_ids))
    ).scalars().all() if existing_q_ids else []

    for q in existing_questions:
        if q.spec_point_ids:
            for sp_id in q.spec_point_ids:
                covered_spec_ids.add(sp_id)
        # Infer paper metadata from first question if not set on paper
        if not paper_board and q.exam_board:
            paper_board = q.exam_board
        if not paper_subject and q.subject:
            paper_subject = q.subject
        if not paper_level and q.qualification_level:
            paper_level = q.qualification_level

    suggestions: list[SmartSuggestItem] = []

    # Strategy 1: suggest questions covering uncovered spec points
    if paper_board or paper_subject:
        suggestions = _suggest_by_spec_coverage(
            db=db,
            paper_board=paper_board,
            paper_subject=paper_subject,
            paper_level=paper_level,
            covered_spec_ids=covered_spec_ids,
            existing_q_ids=existing_q_ids,
        )

    # Strategy 2: fallback — suggest any questions not on the paper
    if len(suggestions) < MAX_SUGGESTIONS:
        fallback = _suggest_by_exclusion(
            db=db,
            existing_q_ids=existing_q_ids,
            paper_board=paper_board,
            paper_subject=paper_subject,
            limit=MAX_SUGGESTIONS - len(suggestions),
        )
        # Avoid duplicating question IDs from strategy 1
        strategy1_ids = {s.question_id for s in suggestions}
        for item in fallback:
            if item.question_id not in strategy1_ids:
                suggestions.append(item)
                if len(suggestions) >= MAX_SUGGESTIONS:
                    break

    return SmartSuggestResponse(
        suggestions=suggestions[:MAX_SUGGESTIONS],
        total_suggestions=len(suggestions),
    )


def _suggest_by_spec_coverage(
    db: Session,
    paper_board: Optional[str],
    paper_subject: Optional[str],
    paper_level: Optional[str],
    covered_spec_ids: set[int],
    existing_q_ids: set[int],
) -> list[SmartSuggestItem]:
    """Suggest questions that cover spec points not yet on the paper."""
    # Find uncovered spec points for the same board/subject/level
    sp_query = select(SpecificationPoint).where(SpecificationPoint.is_active == True)  # noqa: E712
    if paper_board:
        sp_query = sp_query.where(SpecificationPoint.exam_board == paper_board)
    if paper_subject:
        sp_query = sp_query.where(SpecificationPoint.subject == paper_subject)
    if paper_level:
        sp_query = sp_query.where(SpecificationPoint.qualification_level == paper_level)

    all_spec_points = db.execute(sp_query).scalars().all()
    uncovered_sp_ids = {
        sp.id for sp in all_spec_points if sp.id not in covered_spec_ids
    }

    if not uncovered_sp_ids:
        return []

    # Find questions that cover uncovered spec points, not already on the paper
    q_query = (
        select(Question)
        .where(Question.id.notin_(existing_q_ids))
    )
    if paper_board:
        q_query = q_query.where(Question.exam_board == paper_board)
    if paper_subject:
        q_query = q_query.where(Question.subject == paper_subject)

    candidates = db.execute(q_query.limit(MAX_SUGGESTIONS * 3)).scalars().all()

    items: list[SmartSuggestItem] = []
    seen_sp = set()
    sp_code_map = {sp.id: sp.code for sp in all_spec_points}

    for q in candidates:
        if not q.spec_point_ids:
            continue
        matching_uncovered = [
            sp_id for sp_id in q.spec_point_ids if sp_id in uncovered_sp_ids
        ]
        if not matching_uncovered:
            continue

        # Use the first uncovered spec point for the reason message
        first_sp_id = matching_uncovered[0]
        if first_sp_id in seen_sp:
            continue
        seen_sp.add(first_sp_id)

        sp_code = sp_code_map.get(first_sp_id, str(first_sp_id))
        items.append(SmartSuggestItem(
            question_id=q.id,
            reason=f"Covers uncovered spec point {sp_code}",
            spec_point_code=sp_code,
            marks=q.marks,
            question_type=q.question_type,
        ))
        if len(items) >= MAX_SUGGESTIONS:
            break

    return items


def _suggest_by_exclusion(
    db: Session,
    existing_q_ids: set[int],
    paper_board: Optional[str],
    paper_subject: Optional[str],
    limit: int,
) -> list[SmartSuggestItem]:
    """Fallback: suggest any questions not already on the paper."""
    q_query = select(Question)
    if existing_q_ids:
        q_query = q_query.where(Question.id.notin_(existing_q_ids))
    if paper_board:
        q_query = q_query.where(Question.exam_board == paper_board)
    if paper_subject:
        q_query = q_query.where(Question.subject == paper_subject)
    # Prefer medium-weight questions (4-8 marks)
    q_query = q_query.order_by(Question.marks).limit(limit)

    candidates = db.execute(q_query).scalars().all()
    return [
        SmartSuggestItem(
            question_id=q.id,
            reason="Complements your current paper selection",
            marks=q.marks,
            question_type=q.question_type,
        )
        for q in candidates
    ]
