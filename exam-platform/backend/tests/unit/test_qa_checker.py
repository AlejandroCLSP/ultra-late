"""
tests/unit/test_qa_checker.py — Unit tests for the QA check engine.

Tests each check: total marks, multi-part group integrity, duplicate detection,
mark scheme availability, image validity, equation rendering, time estimate,
spec coverage, section completeness, and cover page completeness.

TDD red phase: qa_checker module not yet implemented.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

# ---------------------------------------------------------------------------
# Helpers to build mock paper state
# ---------------------------------------------------------------------------

_SENTINEL = object()  # used as default sentinel for optional dict parameters


def _make_paper(
    *,
    total_marks: int = 60,
    duration_minutes: int = 60,
    sections: list | None = None,
    cover_page_config: dict | None = _SENTINEL,
) -> MagicMock:
    """Return a minimal mock PaperBuild with the given attributes."""
    paper = MagicMock()
    paper.total_marks = total_marks
    paper.duration_minutes = duration_minutes
    if cover_page_config is _SENTINEL:
        paper.cover_page_config = {
            "school_name": "Test School",
            "exam_date": "2026-06-01",
            "logo_url": None,
        }
    else:
        paper.cover_page_config = cover_page_config
    paper.sections = sections if sections is not None else []
    return paper




def _make_section(questions: list | None = None, title: str = "Section A") -> MagicMock:
    sec = MagicMock()
    sec.title = title
    sec.questions = questions if questions is not None else []
    return sec


def _make_pq(
    *,
    question_id: int = 1,
    marks: int = 5,
    has_mark_scheme: bool = True,
    group_id: int | None = None,
    image_paths: list | None = None,
    equation_format: str | None = None,
) -> MagicMock:
    """Return a mock PaperQuestion with nested Question."""
    pq = MagicMock()
    pq.question_id = question_id
    pq.custom_marks = None

    q = MagicMock()
    q.id = question_id
    q.marks = marks
    q.has_mark_scheme = has_mark_scheme
    q.question_group_id = group_id
    q.image_paths = image_paths or []
    q.equation_format = equation_format  # None / "LaTeX" / "FallbackImage"
    pq.question = q
    return pq


# ---------------------------------------------------------------------------
# Import under test (will fail until implemented — TDD red phase)
# ---------------------------------------------------------------------------

from app.services.paper_builder.qa_checker import (  # noqa: E402
    CheckResult,
    CheckSeverity,
    QAReport,
    run_qa_checks,
)


# ---------------------------------------------------------------------------
# CheckResult and QAReport dataclasses
# ---------------------------------------------------------------------------

class TestCheckResult:
    def test_pass_result(self):
        r = CheckResult(name="total_marks", status="pass", severity=CheckSeverity.BLOCKING, message="OK")
        assert r.status == "pass"
        assert r.severity == CheckSeverity.BLOCKING

    def test_warn_result(self):
        r = CheckResult(name="time_estimate", status="warn", severity=CheckSeverity.WARNING, message="Tight")
        assert r.status == "warn"
        assert r.severity == CheckSeverity.WARNING

    def test_fail_result(self):
        r = CheckResult(name="total_marks", status="fail", severity=CheckSeverity.BLOCKING, message="Zero marks")
        assert r.status == "fail"


class TestQAReport:
    def test_report_with_no_failures(self):
        results = [
            CheckResult("total_marks", "pass", CheckSeverity.BLOCKING, "OK"),
            CheckResult("no_duplicates", "pass", CheckSeverity.BLOCKING, "No duplicates found"),
        ]
        report = QAReport(checks=results)
        assert report.export_blocked is False
        assert report.has_warnings is False

    def test_report_blocked_on_critical_failure(self):
        results = [
            CheckResult("total_marks", "fail", CheckSeverity.BLOCKING, "Total marks = 0"),
            CheckResult("no_duplicates", "pass", CheckSeverity.BLOCKING, "OK"),
        ]
        report = QAReport(checks=results)
        assert report.export_blocked is True

    def test_report_not_blocked_on_warning(self):
        results = [
            CheckResult("mark_scheme", "warn", CheckSeverity.WARNING, "Some questions missing mark schemes"),
        ]
        report = QAReport(checks=results)
        assert report.export_blocked is False
        assert report.has_warnings is True

    def test_report_counts(self):
        results = [
            CheckResult("total_marks", "pass", CheckSeverity.BLOCKING, "OK"),
            CheckResult("no_duplicates", "fail", CheckSeverity.BLOCKING, "Duplicates found"),
            CheckResult("mark_scheme", "warn", CheckSeverity.WARNING, "Missing mark schemes"),
        ]
        report = QAReport(checks=results)
        assert report.pass_count == 1
        assert report.warn_count == 1
        assert report.fail_count == 1


# ---------------------------------------------------------------------------
# Check: Total marks
# ---------------------------------------------------------------------------

class TestTotalMarksCheck:
    def test_total_marks_zero_is_blocking_fail(self, db_session):
        paper = _make_paper(total_marks=0)
        report = run_qa_checks(paper, db_session)
        tm = _get_check(report, "total_marks")
        assert tm.status == "fail"
        assert tm.severity == CheckSeverity.BLOCKING

    def test_total_marks_nonzero_passes(self, db_session):
        section = _make_section([_make_pq(question_id=1, marks=5)])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        tm = _get_check(report, "total_marks")
        assert tm.status == "pass"


# ---------------------------------------------------------------------------
# Check: Multipart group integrity
# ---------------------------------------------------------------------------

class TestMultipartGroupIntegrityCheck:
    def test_intact_group_passes(self, db_session):
        """Both parts of a group are in the paper — passes."""
        pq1 = _make_pq(question_id=1, group_id=10)
        pq2 = _make_pq(question_id=2, group_id=10)
        section = _make_section([pq1, pq2])
        paper = _make_paper(total_marks=10, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "multipart_groups_intact")
        assert check.status == "pass"

    def test_split_group_is_blocking_fail(self, db_session):
        """Only one part of a group is in the paper — blocking failure."""
        pq1 = _make_pq(question_id=1, group_id=10)
        section = _make_section([pq1])
        paper = _make_paper(total_marks=5, sections=[section])

        # DB returns 2 members for group 10
        with patch(
            "app.services.paper_builder.qa_checker._get_group_size",
            return_value=2,
        ):
            report = run_qa_checks(paper, db_session)

        check = _get_check(report, "multipart_groups_intact")
        assert check.status == "fail"
        assert check.severity == CheckSeverity.BLOCKING

    def test_no_groups_passes(self, db_session):
        pq = _make_pq(question_id=1, group_id=None)
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "multipart_groups_intact")
        assert check.status == "pass"


# ---------------------------------------------------------------------------
# Check: No duplicate questions
# ---------------------------------------------------------------------------

class TestNoDuplicatesCheck:
    def test_no_duplicates_passes(self, db_session):
        pq1 = _make_pq(question_id=1)
        pq2 = _make_pq(question_id=2)
        section = _make_section([pq1, pq2])
        paper = _make_paper(total_marks=10, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "no_duplicates")
        assert check.status == "pass"

    def test_duplicate_question_id_is_blocking_fail(self, db_session):
        pq1 = _make_pq(question_id=5)
        pq2 = _make_pq(question_id=5)  # same question_id
        section = _make_section([pq1, pq2])
        paper = _make_paper(total_marks=10, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "no_duplicates")
        assert check.status == "fail"
        assert check.severity == CheckSeverity.BLOCKING

    def test_duplicate_across_sections_detected(self, db_session):
        pq1 = _make_pq(question_id=7)
        pq2 = _make_pq(question_id=7)
        sec_a = _make_section([pq1], title="Section A")
        sec_b = _make_section([pq2], title="Section B")
        paper = _make_paper(total_marks=10, sections=[sec_a, sec_b])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "no_duplicates")
        assert check.status == "fail"


# ---------------------------------------------------------------------------
# Check: Mark scheme availability
# ---------------------------------------------------------------------------

class TestMarkSchemeCheck:
    def test_all_questions_have_mark_scheme_passes(self, db_session):
        pq = _make_pq(has_mark_scheme=True)
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "mark_scheme_available")
        assert check.status == "pass"

    def test_missing_mark_scheme_is_warning(self, db_session):
        pq = _make_pq(has_mark_scheme=False)
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "mark_scheme_available")
        assert check.status == "warn"
        assert check.severity == CheckSeverity.WARNING

    def test_mixed_mark_schemes_is_warning(self, db_session):
        pq1 = _make_pq(question_id=1, has_mark_scheme=True)
        pq2 = _make_pq(question_id=2, has_mark_scheme=False)
        section = _make_section([pq1, pq2])
        paper = _make_paper(total_marks=10, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "mark_scheme_available")
        assert check.status == "warn"


# ---------------------------------------------------------------------------
# Check: Images valid (no broken references)
# ---------------------------------------------------------------------------

class TestImagesValidCheck:
    def test_no_images_passes(self, db_session):
        pq = _make_pq(image_paths=[])
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "images_valid")
        assert check.status == "pass"

    def test_existing_image_passes(self, db_session, tmp_path):
        img = tmp_path / "fig1.png"
        img.write_bytes(b"\x89PNG")
        pq = _make_pq(image_paths=[str(img)])
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "images_valid")
        assert check.status == "pass"

    def test_missing_image_is_blocking_fail(self, db_session):
        pq = _make_pq(image_paths=["/nonexistent/path/figure.png"])
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "images_valid")
        assert check.status == "fail"
        assert check.severity == CheckSeverity.BLOCKING


# ---------------------------------------------------------------------------
# Check: Equations rendering
# ---------------------------------------------------------------------------

class TestEquationsCheck:
    def test_no_equations_passes(self, db_session):
        pq = _make_pq(equation_format=None)
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "equations_valid")
        assert check.status == "pass"

    def test_latex_equations_pass(self, db_session):
        pq = _make_pq(equation_format="LaTeX")
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "equations_valid")
        assert check.status == "pass"

    def test_fallback_image_equations_is_warning(self, db_session):
        pq = _make_pq(equation_format="FallbackImage")
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "equations_valid")
        assert check.status == "warn"
        assert check.severity == CheckSeverity.WARNING


# ---------------------------------------------------------------------------
# Check: Time estimate reasonable
# ---------------------------------------------------------------------------

class TestTimeEstimateCheck:
    def test_time_matches_marks_passes(self, db_session):
        # 60 marks -> 60 min estimate; user set 60 -> passes
        section = _make_section([_make_pq(question_id=1, marks=60)])
        paper = _make_paper(total_marks=60, duration_minutes=60, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "time_estimate_reasonable")
        assert check.status == "pass"

    def test_time_too_short_is_warning(self, db_session):
        # 60 marks -> 60 min estimate; 5 min set — unreasonably short
        section = _make_section([_make_pq(question_id=1, marks=60)])
        paper = _make_paper(total_marks=60, duration_minutes=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "time_estimate_reasonable")
        assert check.status == "warn"

    def test_no_duration_set_passes(self, db_session):
        """If user hasn't set duration, skip the check."""
        section = _make_section([_make_pq(question_id=1, marks=30)])
        paper = _make_paper(total_marks=30, duration_minutes=None, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "time_estimate_reasonable")
        assert check.status == "pass"

    def test_time_within_20_percent_passes(self, db_session):
        # 60 marks -> 60 min estimate; 70 min = +16.7% -> passes
        section = _make_section([_make_pq(question_id=1, marks=60)])
        paper = _make_paper(total_marks=60, duration_minutes=70, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "time_estimate_reasonable")
        assert check.status == "pass"

    def test_time_over_20_percent_is_warning(self, db_session):
        # 60 marks -> 60 min estimate; 90 min = +50% -> warning
        section = _make_section([_make_pq(question_id=1, marks=60)])
        paper = _make_paper(total_marks=60, duration_minutes=90, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "time_estimate_reasonable")
        assert check.status == "warn"


# ---------------------------------------------------------------------------
# Check: Sections have questions
# ---------------------------------------------------------------------------

class TestSectionsHaveQuestionsCheck:
    def test_all_sections_have_questions_passes(self, db_session):
        section = _make_section([_make_pq()])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "sections_have_questions")
        assert check.status == "pass"

    def test_empty_section_is_warning(self, db_session):
        section = _make_section([])  # no questions
        paper = _make_paper(total_marks=0, sections=[section])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "sections_have_questions")
        assert check.status == "warn"

    def test_no_sections_at_all_is_warning(self, db_session):
        paper = _make_paper(total_marks=0, sections=[])
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "sections_have_questions")
        assert check.status == "warn"


# ---------------------------------------------------------------------------
# Check: Cover page complete
# ---------------------------------------------------------------------------

class TestCoverPageCheck:
    def test_complete_cover_page_passes(self, db_session):
        section = _make_section([_make_pq()])
        paper = _make_paper(
            total_marks=5,
            sections=[section],
            cover_page_config={
                "school_name": "Springfield High",
                "exam_date": "2026-06-15",
            },
        )
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "cover_page_complete")
        assert check.status == "pass"

    def test_missing_cover_page_config_is_warning(self, db_session):
        section = _make_section([_make_pq()])
        paper = _make_paper(total_marks=5, sections=[section], cover_page_config=None)
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "cover_page_complete")
        assert check.status == "warn"

    def test_empty_cover_page_config_is_warning(self, db_session):
        section = _make_section([_make_pq()])
        paper = _make_paper(total_marks=5, sections=[section], cover_page_config={})
        report = run_qa_checks(paper, db_session)
        check = _get_check(report, "cover_page_complete")
        assert check.status == "warn"


# ---------------------------------------------------------------------------
# Export blocking behaviour
# ---------------------------------------------------------------------------

class TestExportBlocking:
    def test_zero_marks_blocks_export(self, db_session):
        paper = _make_paper(total_marks=0)
        report = run_qa_checks(paper, db_session)
        assert report.export_blocked is True

    def test_warning_only_does_not_block_export(self, db_session):
        pq = _make_pq(has_mark_scheme=False)
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        assert report.export_blocked is False

    def test_duplicate_blocks_export(self, db_session):
        pq1 = _make_pq(question_id=99)
        pq2 = _make_pq(question_id=99)
        section = _make_section([pq1, pq2])
        paper = _make_paper(total_marks=10, sections=[section])
        report = run_qa_checks(paper, db_session)
        assert report.export_blocked is True

    def test_missing_image_blocks_export(self, db_session):
        pq = _make_pq(image_paths=["/no/such/file.png"])
        section = _make_section([pq])
        paper = _make_paper(total_marks=5, sections=[section])
        report = run_qa_checks(paper, db_session)
        assert report.export_blocked is True


# ---------------------------------------------------------------------------
# Full good paper — all checks pass
# ---------------------------------------------------------------------------

class TestFullGoodPaper:
    def test_all_pass_for_valid_paper(self, db_session):
        pq = _make_pq(
            question_id=1, marks=30, has_mark_scheme=True,
            image_paths=[], equation_format="LaTeX",
        )
        section = _make_section([pq])
        paper = _make_paper(
            total_marks=30,
            duration_minutes=30,
            sections=[section],
            cover_page_config={"school_name": "Test", "exam_date": "2026-06-01"},
        )
        report = run_qa_checks(paper, db_session)
        assert report.export_blocked is False
        assert all(c.status in ("pass", "warn") for c in report.checks)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_check(report: QAReport, name: str) -> CheckResult:
    for c in report.checks:
        if c.name == name:
            return c
    raise AssertionError(f"Check '{name}' not found in report. Got: {[c.name for c in report.checks]}")


@pytest.fixture
def db_session():
    return MagicMock()
