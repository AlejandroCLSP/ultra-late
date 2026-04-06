"""
services/paper_builder/qa_checker.py — QA check engine for exam papers.

Runs a suite of checks against a PaperBuild before export:

Blocking checks (prevent export on failure):
  - total_marks          : total marks must be > 0
  - multipart_groups_intact : all parts of a multi-part group must be present
  - no_duplicates        : no question_id appears twice in the paper
  - images_valid         : all referenced image files exist on disk

Warning checks (shown but allow export):
  - mark_scheme_available  : all questions should have a mark scheme
  - equations_valid        : no KaTeX fallback images (prefer LaTeX)
  - time_estimate_reasonable : duration_minutes within 20% of marks-based estimate
  - sections_have_questions : no empty sections
  - cover_page_complete    : cover_page_config has required fields

Usage:
    from app.services.paper_builder.qa_checker import run_qa_checks
    report = run_qa_checks(paper, db)
    if report.export_blocked:
        raise ExportBlockedError(report)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sqlalchemy.orm import Session


# ---------------------------------------------------------------------------
# Enums and dataclasses
# ---------------------------------------------------------------------------

class CheckSeverity(str, Enum):
    """A BLOCKING failure prevents export; a WARNING allows it."""
    BLOCKING = "blocking"
    WARNING = "warning"


@dataclass
class CheckResult:
    """Result of a single QA check."""
    name: str
    status: str          # "pass" | "warn" | "fail"
    severity: CheckSeverity
    message: str


@dataclass
class QAReport:
    """Aggregated result of all QA checks for a paper."""
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def export_blocked(self) -> bool:
        """True when at least one BLOCKING check has failed."""
        return any(
            c.status == "fail" and c.severity == CheckSeverity.BLOCKING
            for c in self.checks
        )

    @property
    def has_warnings(self) -> bool:
        return any(c.status == "warn" for c in self.checks)

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.checks if c.status == "pass")

    @property
    def warn_count(self) -> int:
        return sum(1 for c in self.checks if c.status == "warn")

    @property
    def fail_count(self) -> int:
        return sum(1 for c in self.checks if c.status == "fail")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_group_size(group_id: int, db: Session) -> int:
    """Return the total number of questions in a question group.

    Separate function so tests can patch it easily.
    """
    from app.models.question import Question  # avoid circular import

    try:
        count = (
            db.query(Question)
            .filter(Question.question_group_id == group_id)
            .count()
        )
        return int(count)
    except Exception:
        return 0


def _collect_all_paper_questions(paper: Any) -> list[Any]:
    """Flatten all PaperQuestion records from all sections."""
    all_pqs: list[Any] = []
    for section in (paper.sections or []):
        all_pqs.extend(section.questions or [])
    return all_pqs


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_total_marks(paper: Any) -> CheckResult:
    """Blocking: paper must have at least one mark."""
    if paper.total_marks == 0:
        return CheckResult(
            name="total_marks",
            status="fail",
            severity=CheckSeverity.BLOCKING,
            message="Total marks is 0. Add questions with marks before exporting.",
        )
    return CheckResult(
        name="total_marks",
        status="pass",
        severity=CheckSeverity.BLOCKING,
        message=f"Total marks: {paper.total_marks}.",
    )


def _check_multipart_groups_intact(paper: Any, db: Session) -> CheckResult:
    """Blocking: all parts of a multi-part group must be present in the paper."""
    all_pqs = _collect_all_paper_questions(paper)

    # Collect group_ids present in this paper
    group_ids_in_paper: dict[int, int] = {}  # group_id -> count of questions
    for pq in all_pqs:
        gid = pq.question.question_group_id
        if gid is not None:
            group_ids_in_paper[gid] = group_ids_in_paper.get(gid, 0) + 1

    split_groups: list[int] = []
    for gid, count_in_paper in group_ids_in_paper.items():
        total_in_group = _get_group_size(gid, db)
        if total_in_group > 0 and count_in_paper < total_in_group:
            split_groups.append(gid)

    if split_groups:
        return CheckResult(
            name="multipart_groups_intact",
            status="fail",
            severity=CheckSeverity.BLOCKING,
            message=(
                f"Multi-part question group(s) {split_groups} are split: "
                "not all parts are included in this paper."
            ),
        )
    return CheckResult(
        name="multipart_groups_intact",
        status="pass",
        severity=CheckSeverity.BLOCKING,
        message="All multi-part question groups are intact.",
    )


def _check_no_duplicates(paper: Any) -> CheckResult:
    """Blocking: each question_id must appear at most once."""
    all_pqs = _collect_all_paper_questions(paper)
    seen: set[int] = set()
    duplicates: set[int] = set()
    for pq in all_pqs:
        qid = pq.question_id
        if qid in seen:
            duplicates.add(qid)
        seen.add(qid)

    if duplicates:
        return CheckResult(
            name="no_duplicates",
            status="fail",
            severity=CheckSeverity.BLOCKING,
            message=f"Duplicate question IDs detected: {sorted(duplicates)}.",
        )
    return CheckResult(
        name="no_duplicates",
        status="pass",
        severity=CheckSeverity.BLOCKING,
        message="No duplicate questions.",
    )


def _check_images_valid(paper: Any) -> CheckResult:
    """Blocking: all image file paths referenced by questions must exist on disk."""
    all_pqs = _collect_all_paper_questions(paper)
    broken: list[str] = []
    for pq in all_pqs:
        paths = pq.question.image_paths or []
        for path in paths:
            if path and not os.path.exists(path):
                broken.append(path)

    if broken:
        return CheckResult(
            name="images_valid",
            status="fail",
            severity=CheckSeverity.BLOCKING,
            message=f"Broken image references ({len(broken)}): {broken[:3]}{'...' if len(broken) > 3 else ''}.",
        )
    return CheckResult(
        name="images_valid",
        status="pass",
        severity=CheckSeverity.BLOCKING,
        message="All image references are valid.",
    )


def _check_mark_scheme_available(paper: Any) -> CheckResult:
    """Warning: all questions should have a paired mark scheme."""
    all_pqs = _collect_all_paper_questions(paper)
    missing = [pq.question_id for pq in all_pqs if not pq.question.has_mark_scheme]

    if missing:
        return CheckResult(
            name="mark_scheme_available",
            status="warn",
            severity=CheckSeverity.WARNING,
            message=(
                f"{len(missing)} question(s) have no mark scheme: "
                f"{missing[:5]}{'...' if len(missing) > 5 else ''}."
            ),
        )
    return CheckResult(
        name="mark_scheme_available",
        status="pass",
        severity=CheckSeverity.WARNING,
        message="All questions have a mark scheme.",
    )


def _check_equations_valid(paper: Any) -> CheckResult:
    """Warning: equations should render as LaTeX, not fallback images."""
    all_pqs = _collect_all_paper_questions(paper)
    fallback_questions = [
        pq.question_id
        for pq in all_pqs
        if getattr(pq.question, "equation_format", None) == "FallbackImage"
    ]

    if fallback_questions:
        return CheckResult(
            name="equations_valid",
            status="warn",
            severity=CheckSeverity.WARNING,
            message=(
                f"{len(fallback_questions)} question(s) use fallback images for equations "
                "instead of LaTeX rendering."
            ),
        )
    return CheckResult(
        name="equations_valid",
        status="pass",
        severity=CheckSeverity.WARNING,
        message="All equations render as LaTeX.",
    )


def _check_time_estimate_reasonable(paper: Any) -> CheckResult:
    """Warning: duration_minutes should be within 20% of auto-estimate (1 min/mark)."""
    if paper.duration_minutes is None:
        return CheckResult(
            name="time_estimate_reasonable",
            status="pass",
            severity=CheckSeverity.WARNING,
            message="No duration override set; auto-estimate will be used.",
        )

    auto_estimate = paper.total_marks  # 1 minute per mark
    if auto_estimate == 0:
        # Can't check ratio if no marks
        return CheckResult(
            name="time_estimate_reasonable",
            status="pass",
            severity=CheckSeverity.WARNING,
            message="Cannot check time estimate: total marks is 0.",
        )

    deviation = abs(paper.duration_minutes - auto_estimate) / auto_estimate
    if deviation > 0.20:
        return CheckResult(
            name="time_estimate_reasonable",
            status="warn",
            severity=CheckSeverity.WARNING,
            message=(
                f"Duration {paper.duration_minutes} min differs from auto-estimate "
                f"{auto_estimate} min by {deviation * 100:.0f}% (threshold: 20%)."
            ),
        )
    return CheckResult(
        name="time_estimate_reasonable",
        status="pass",
        severity=CheckSeverity.WARNING,
        message=f"Duration {paper.duration_minutes} min is within 20% of auto-estimate {auto_estimate} min.",
    )


def _check_sections_have_questions(paper: Any) -> CheckResult:
    """Warning: every section (and the paper overall) should have at least one question."""
    sections = paper.sections or []
    if not sections:
        return CheckResult(
            name="sections_have_questions",
            status="warn",
            severity=CheckSeverity.WARNING,
            message="Paper has no sections. Add at least one section with questions.",
        )

    empty = [s.title for s in sections if not (s.questions or [])]
    if empty:
        return CheckResult(
            name="sections_have_questions",
            status="warn",
            severity=CheckSeverity.WARNING,
            message=f"Sections with no questions: {empty}.",
        )
    return CheckResult(
        name="sections_have_questions",
        status="pass",
        severity=CheckSeverity.WARNING,
        message="All sections contain at least one question.",
    )


def _check_cover_page_complete(paper: Any) -> CheckResult:
    """Warning: cover_page_config should contain at least basic information."""
    cfg = paper.cover_page_config
    if not cfg:
        return CheckResult(
            name="cover_page_complete",
            status="warn",
            severity=CheckSeverity.WARNING,
            message="No cover page configuration set.",
        )

    # At least one meaningful field should be set
    has_content = any(
        cfg.get(field)
        for field in ("school_name", "exam_date", "title", "logo_url", "subject")
    )
    if not has_content:
        return CheckResult(
            name="cover_page_complete",
            status="warn",
            severity=CheckSeverity.WARNING,
            message="Cover page configuration is empty. Add school name or exam date.",
        )
    return CheckResult(
        name="cover_page_complete",
        status="pass",
        severity=CheckSeverity.WARNING,
        message="Cover page configuration is present.",
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_qa_checks(paper: Any, db: Session) -> QAReport:
    """Run all QA checks against a PaperBuild and return a QAReport.

    Args:
        paper: A PaperBuild ORM instance (or duck-typed equivalent with
               .total_marks, .duration_minutes, .sections, .cover_page_config).
        db:    SQLAlchemy session (used only for group integrity queries).

    Returns:
        QAReport with per-check results and export_blocked flag.
    """
    checks: list[CheckResult] = [
        # Blocking checks first
        _check_total_marks(paper),
        _check_multipart_groups_intact(paper, db),
        _check_no_duplicates(paper),
        _check_images_valid(paper),
        # Warning checks
        _check_mark_scheme_available(paper),
        _check_equations_valid(paper),
        _check_time_estimate_reasonable(paper),
        _check_sections_have_questions(paper),
        _check_cover_page_complete(paper),
    ]
    return QAReport(checks=checks)
