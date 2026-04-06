"""
app/services/heatmap_service.py — Spec coverage heatmap data service.

Provides three public functions:

  get_bank_coverage_heatmap(db, board, subject, level)
      Returns a HeatmapResponse showing the bank-wide coverage of all active
      specification points for the given board/subject/level.

  get_paper_coverage_heatmap(db, paper_build_id, board, subject, level)
      Returns a HeatmapResponse that additionally marks which spec points are
      covered by the questions on a specific paper (ON_PAPER state).

  get_coverage_stats(db, paper_build_id, board, subject, level)
      Returns a lightweight CoverageStats summary — used by the compact heatmap
      panel in the paper builder right panel.

Cell state priority (highest wins):
  1. ON_PAPER     — at least one current-spec (not pre_reform) question on paper
  2. IN_BANK      — at least one current-spec question in bank (not on paper)
  3. PRE_REFORM   — only pre-reform questions available
  4. NOT_IN_BANK  — no questions at all

Rows are grouped by top-level section: for codes like "4.1.1" the top-level
section is "4"; for flat codes like "N1" or "A1" we use the spec point itself
as its own row key.
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.specification import SpecificationPoint
from app.models.question import Question
from app.models.paper_build import PaperBuild
from app.schemas.heatmap import (
    CellState,
    CoverageStats,
    HeatmapCell,
    HeatmapResponse,
    HeatmapRow,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _top_level_code(code: str) -> str:
    """Return the top-level section code from a dot-separated spec code.

    Examples:
      "4.1.1"  -> "4"
      "4.3.2a" -> "4"
      "N1"     -> "N1"   (flat code — already top-level)
      "3"      -> "3"
    """
    return code.split(".")[0]


def _load_active_spec_points(
    db: Session,
    board: str,
    subject: str,
    level: str,
) -> list[SpecificationPoint]:
    """Return all active SpecificationPoints for board/subject/level, ordered by code."""
    return (
        db.query(SpecificationPoint)
        .filter(
            SpecificationPoint.exam_board == board,
            SpecificationPoint.subject == subject,
            SpecificationPoint.qualification_level == level,
            SpecificationPoint.is_active == True,  # noqa: E712
        )
        .order_by(SpecificationPoint.code)
        .all()
    )


def _load_bank_questions(
    db: Session,
    board: str,
    subject: str,
    level: str,
) -> list[Question]:
    """Return all questions for board/subject/level that have spec_point_ids set."""
    return (
        db.query(Question)
        .filter(
            Question.exam_board == board,
            Question.subject == subject,
            Question.qualification_level == level,
            Question.spec_point_ids.isnot(None),
        )
        .all()
    )


def _load_paper(db: Session, paper_build_id: int) -> Optional[PaperBuild]:
    """Return the PaperBuild for the given ID, or None."""
    return db.query(PaperBuild).filter(PaperBuild.id == paper_build_id).first()


def _collect_paper_question_ids(paper: Optional[PaperBuild]) -> set[int]:
    """Return the set of question IDs that appear on the given paper."""
    if paper is None:
        return set()
    ids: set[int] = set()
    for section in paper.sections:
        for pq in section.questions:
            ids.add(pq.question_id)
    return ids


def _build_spec_point_index(
    questions: list[Question],
    paper_question_ids: set[int],
) -> dict[int, dict]:
    """Build a mapping from spec_point_id -> { question_ids, on_paper_ids, has_current }.

    has_current: True if at least one non-pre-reform question covers this spec point.
    """
    index: dict[int, dict] = {}

    for q in questions:
        sp_ids = q.spec_point_ids
        if not sp_ids:
            continue
        is_on_paper = q.id in paper_question_ids
        is_pre_reform = bool(q.is_pre_reform)

        for sp_id in sp_ids:
            if sp_id not in index:
                index[sp_id] = {
                    "question_ids": [],
                    "on_paper_ids": [],
                    "has_current": False,
                }
            entry = index[sp_id]
            entry["question_ids"].append(q.id)
            if not is_pre_reform:
                entry["has_current"] = True
            if is_on_paper:
                entry["on_paper_ids"].append(q.id)

    return index


def _determine_cell_state(
    sp_id: int,
    index: dict[int, dict],
    paper_question_ids: set[int],
) -> CellState:
    """Determine the display state for a single spec point cell."""
    if sp_id not in index:
        return CellState.NOT_IN_BANK

    entry = index[sp_id]

    # ON_PAPER: current-spec question on this paper covers this point
    if entry["on_paper_ids"] and entry["has_current"]:
        return CellState.ON_PAPER

    # IN_BANK: current-spec question in bank (not necessarily on paper)
    if entry["has_current"]:
        return CellState.IN_BANK

    # PRE_REFORM: questions exist but all are pre-reform
    if entry["question_ids"]:
        return CellState.PRE_REFORM

    return CellState.NOT_IN_BANK


def _build_heatmap(
    spec_points: list[SpecificationPoint],
    questions: list[Question],
    paper_question_ids: set[int],
    board: str,
    subject: str,
    level: str,
    paper_build_id: Optional[int],
) -> HeatmapResponse:
    """Core heatmap construction logic shared by both public functions."""
    index = _build_spec_point_index(questions, paper_question_ids)

    # Group spec points by top-level section code
    sections: dict[str, list[SpecificationPoint]] = {}
    for sp in spec_points:
        top = _top_level_code(sp.code)
        sections.setdefault(top, []).append(sp)

    rows: list[HeatmapRow] = []
    total_spec_points = 0
    covered_on_paper = 0
    covered_in_bank = 0
    pre_reform_only = 0
    not_in_bank = 0

    for section_code in sorted(sections.keys(), key=lambda c: (len(c), c)):
        section_sp_list = sections[section_code]

        # Determine section title: use the top-level spec point description if available
        top_level_sp = next(
            (sp for sp in section_sp_list if sp.code == section_code),
            None,
        )
        section_title = top_level_sp.description if top_level_sp else section_code

        cells: list[HeatmapCell] = []
        section_covered = 0

        for sp in section_sp_list:
            state = _determine_cell_state(sp.id, index, paper_question_ids)
            entry = index.get(sp.id, {})
            q_ids = entry.get("question_ids", [])
            on_paper_ids = entry.get("on_paper_ids", [])

            cell = HeatmapCell(
                spec_point_id=sp.id,
                code=sp.code,
                description=sp.description,
                state=state,
                question_count=len(q_ids),
                on_paper_count=len(on_paper_ids),
                question_ids=q_ids,
            )
            cells.append(cell)
            total_spec_points += 1

            if state == CellState.ON_PAPER:
                covered_on_paper += 1
                section_covered += 1
            elif state == CellState.IN_BANK:
                covered_in_bank += 1
                section_covered += 1
            elif state == CellState.PRE_REFORM:
                pre_reform_only += 1
            else:
                not_in_bank += 1

        row = HeatmapRow(
            section_code=section_code,
            section_title=section_title,
            cells=cells,
            covered_count=section_covered,
            total_count=len(cells),
        )
        rows.append(row)

    return HeatmapResponse(
        board=board,
        subject=subject,
        level=level,
        paper_build_id=paper_build_id,
        rows=rows,
        total_spec_points=total_spec_points,
        covered_on_paper=covered_on_paper,
        covered_in_bank=covered_in_bank,
        pre_reform_only=pre_reform_only,
        not_in_bank=not_in_bank,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_bank_coverage_heatmap(
    db: Session,
    board: str,
    subject: str,
    level: str,
) -> HeatmapResponse:
    """Return bank-wide coverage heatmap for the given board/subject/level.

    No paper context: cells are IN_BANK, PRE_REFORM, or NOT_IN_BANK only.
    (ON_PAPER is never set in bank-wide mode.)

    Args:
        db: Database session.
        board: ExamBoard value string, e.g. "AQA".
        subject: Subject name, e.g. "Economics".
        level: QualificationLevel value string, e.g. "A_Level".

    Returns:
        HeatmapResponse with paper_build_id=None.
    """
    spec_points = _load_active_spec_points(db, board, subject, level)
    questions = _load_bank_questions(db, board, subject, level)

    logger.debug(
        "Bank heatmap: board=%s subject=%s level=%s sp_count=%d q_count=%d",
        board, subject, level, len(spec_points), len(questions),
    )

    return _build_heatmap(
        spec_points=spec_points,
        questions=questions,
        paper_question_ids=set(),
        board=board,
        subject=subject,
        level=level,
        paper_build_id=None,
    )


def get_paper_coverage_heatmap(
    db: Session,
    paper_build_id: int,
    board: str,
    subject: str,
    level: str,
) -> HeatmapResponse:
    """Return paper-specific coverage heatmap for the given paper build.

    Cells that are covered by questions on the paper are marked ON_PAPER.
    Cells with questions in the bank (not on paper) are IN_BANK.
    Remaining cells are PRE_REFORM or NOT_IN_BANK.

    Args:
        db: Database session.
        paper_build_id: PaperBuild.id.
        board: ExamBoard value string.
        subject: Subject name.
        level: QualificationLevel value string.

    Returns:
        HeatmapResponse with paper_build_id set.
    """
    spec_points = _load_active_spec_points(db, board, subject, level)
    questions = _load_bank_questions(db, board, subject, level)
    paper = _load_paper(db, paper_build_id)
    paper_question_ids = _collect_paper_question_ids(paper)

    logger.debug(
        "Paper heatmap: paper_id=%d sp_count=%d bank_q=%d paper_q=%d",
        paper_build_id, len(spec_points), len(questions), len(paper_question_ids),
    )

    return _build_heatmap(
        spec_points=spec_points,
        questions=questions,
        paper_question_ids=paper_question_ids,
        board=board,
        subject=subject,
        level=level,
        paper_build_id=paper_build_id,
    )


def get_coverage_stats(
    db: Session,
    paper_build_id: int,
    board: str,
    subject: str,
    level: str,
) -> CoverageStats:
    """Return lightweight coverage statistics for the given paper.

    Cheaper than building a full heatmap — used by the compact panel in the
    paper builder right panel.

    Args:
        db: Database session.
        paper_build_id: PaperBuild.id.
        board: ExamBoard value string.
        subject: Subject name.
        level: QualificationLevel value string.

    Returns:
        CoverageStats with counts and coverage_percentage.
    """
    heatmap = get_paper_coverage_heatmap(
        db=db,
        paper_build_id=paper_build_id,
        board=board,
        subject=subject,
        level=level,
    )

    total = heatmap.total_spec_points
    on_paper = heatmap.covered_on_paper
    percentage = (on_paper / total * 100.0) if total > 0 else 0.0

    return CoverageStats(
        paper_build_id=paper_build_id,
        total_spec_points=total,
        covered_on_paper=on_paper,
        covered_in_bank=heatmap.covered_in_bank,
        not_in_bank=heatmap.not_in_bank,
        coverage_percentage=round(percentage, 2),
        uncovered_gap_count=heatmap.not_in_bank,
    )
