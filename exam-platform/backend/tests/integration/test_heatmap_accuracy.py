"""
tests/integration/test_heatmap_accuracy.py — Integration tests for heatmap data accuracy.

Verifies that:
  - A paper with known spec coverage produces correct cell states
  - Bank-wide heatmap returns accurate coverage counts
  - Coverage stats match the full heatmap
  - Coverage report HTML is generated correctly
  - Pre-reform detection works correctly
  - Gaps (not_in_bank) are correctly identified
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.database import Base


# ---------------------------------------------------------------------------
# Module-scoped fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    application = create_app()
    return TestClient(application)


@pytest.fixture(scope="module")
def db_session(test_client):
    from app.database import engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def app_db(db_session):
    """Alias for db_session for clarity."""
    return db_session


# ---------------------------------------------------------------------------
# Seed known data: spec points + questions + paper
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def seeded_data(app_db):
    """
    Seed a known set of spec points and questions so we can assert exact cell states.

    Spec points (board=AQA, subject=AccuracyTest, level=A_Level):
      SP1: code="1"       (top-level section, no questions)
      SP2: code="1.1"     parent="1"  — has current-spec question (in bank)
      SP3: code="1.2"     parent="1"  — has ONLY pre-reform question (pre_reform)
      SP4: code="1.3"     parent="1"  — no questions (not_in_bank)
      SP5: code="2"       (top-level section, no questions)
      SP6: code="2.1"     parent="2"  — has current-spec question (in bank)

    Questions:
      Q1: spec_point_ids=[2] (covers SP2), is_pre_reform=False
      Q2: spec_point_ids=[3] (covers SP3), is_pre_reform=True
      Q3: spec_point_ids=[6] (covers SP6), is_pre_reform=False

    Paper (paper_build_id will be set):
      Contains Q1 (so SP2 -> on_paper when paper-specific mode)
      Q3 is in bank but NOT on paper (SP6 -> in_bank in paper-specific mode)
    """
    from app.models.specification import SpecificationPoint
    from app.models.question import Question
    from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion
    from app.models.resource import Resource, ResourceGroup
    from app.models import SpecVersion

    BOARD = "AQA"
    SUBJECT = "AccuracyTest"
    LEVEL = "A_Level"

    # Clean up any leftover data from previous runs
    app_db.query(PaperQuestion).delete(synchronize_session=False)
    app_db.query(Question).filter(Question.subject == SUBJECT).delete(synchronize_session=False)
    app_db.query(SpecificationPoint).filter(
        SpecificationPoint.subject == SUBJECT
    ).delete(synchronize_session=False)
    app_db.query(PaperBuild).filter(PaperBuild.subject == SUBJECT).delete(synchronize_session=False)
    app_db.commit()

    # Create a resource group and resource (required FK for Question)
    rg = ResourceGroup(board=BOARD, subject=SUBJECT, year=2024, component="Paper 1")
    app_db.add(rg)
    app_db.flush()

    resource = Resource(
        title="AccuracyTest Resource",
        source_url="https://example.com/accuracytest.pdf",
        original_filename="accuracytest.pdf",
        exam_board=BOARD,
        subject=SUBJECT,
        # Resource uses the enum value "A_LEVEL" (catalogue API validates against enum)
        # Heatmap entities use "A_Level" (heatmap queries use literal string matching)
        qualification_level="A_LEVEL",
        year=2024,
        document_type="PastPaper",
        availability_status="Available",
        segment="Public",
        extraction_status="Completed",
        resource_group_id=rg.id,
    )
    app_db.add(resource)
    app_db.flush()
    resource_id = resource.id

    # Create spec points
    def _sp(code, description, parent_code=None):
        sp = SpecificationPoint(
            exam_board=BOARD,
            subject=SUBJECT,
            qualification_level=LEVEL,
            code=code,
            description=description,
            parent_code=parent_code,
            spec_version=SpecVersion.CURRENT.value,
            is_active=True,
        )
        app_db.add(sp)
        return sp

    sp1 = _sp("1", "Section 1")
    sp2 = _sp("1.1", "Topic 1.1", parent_code="1")
    sp3 = _sp("1.2", "Topic 1.2 (old)", parent_code="1")
    sp4 = _sp("1.3", "Topic 1.3 (no questions)", parent_code="1")
    sp5 = _sp("2", "Section 2")
    sp6 = _sp("2.1", "Topic 2.1", parent_code="2")
    app_db.commit()
    for obj in [sp1, sp2, sp3, sp4, sp5, sp6]:
        app_db.refresh(obj)

    # Create questions (source_resource_id is required)
    q1 = Question(
        source_resource_id=resource_id,
        exam_board=BOARD, subject=SUBJECT, qualification_level=LEVEL,
        spec_point_ids=[sp2.id], is_pre_reform=False,
        question_stem="Q1 — covers 1.1 (current)",
    )
    q2 = Question(
        source_resource_id=resource_id,
        exam_board=BOARD, subject=SUBJECT, qualification_level=LEVEL,
        spec_point_ids=[sp3.id], is_pre_reform=True,
        question_stem="Q2 — covers 1.2 (pre-reform)",
    )
    q3 = Question(
        source_resource_id=resource_id,
        exam_board=BOARD, subject=SUBJECT, qualification_level=LEVEL,
        spec_point_ids=[sp6.id], is_pre_reform=False,
        question_stem="Q3 — covers 2.1 (current, not on paper)",
    )
    app_db.add_all([q1, q2, q3])
    app_db.commit()
    for obj in [q1, q2, q3]:
        app_db.refresh(obj)

    # Create paper with Q1 on it
    paper = PaperBuild(
        title="Accuracy Test Paper",
        subject=SUBJECT,
        board_attribution=BOARD,
        qualification_level=LEVEL,
    )
    app_db.add(paper)
    app_db.commit()
    app_db.refresh(paper)

    section = PaperSection(
        paper_build_id=paper.id,
        title="Section A",
        order_index=0,
    )
    app_db.add(section)
    app_db.commit()
    app_db.refresh(section)

    pq1 = PaperQuestion(
        paper_section_id=section.id,
        question_id=q1.id,
        order_index=0,
    )
    app_db.add(pq1)
    app_db.commit()

    return {
        "board": BOARD,
        "subject": SUBJECT,
        "level": LEVEL,
        "paper_id": paper.id,
        "sp_ids": {
            "sp1": sp1.id, "sp2": sp2.id, "sp3": sp3.id,
            "sp4": sp4.id, "sp5": sp5.id, "sp6": sp6.id,
        },
        "q_ids": {"q1": q1.id, "q2": q2.id, "q3": q3.id},
    }


# ---------------------------------------------------------------------------
# Test: bank-wide heatmap accuracy
# ---------------------------------------------------------------------------

class TestBankHeatmapAccuracy:
    def test_bank_heatmap_returns_all_spec_points(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert result.total_spec_points == 6

    def test_bank_heatmap_in_bank_count(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # SP2 and SP6 are in bank (current-spec questions)
        assert result.covered_in_bank == 2

    def test_bank_heatmap_pre_reform_count(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # SP3 has only a pre-reform question
        assert result.pre_reform_only == 1

    def test_bank_heatmap_not_in_bank_count(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # SP1 (section header), SP4, SP5 (section header) have no questions = 3 gaps
        assert result.not_in_bank == 3

    def test_bank_heatmap_covered_on_paper_is_zero(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # Bank-wide — no paper context
        assert result.covered_on_paper == 0

    def test_bank_heatmap_cell_states_correct(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        from app.schemas.heatmap import CellState

        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]

        # SP2 (1.1) — has current question -> IN_BANK
        assert all_cells[sp_ids["sp2"]].state == CellState.IN_BANK

        # SP3 (1.2) — only pre-reform question -> PRE_REFORM
        assert all_cells[sp_ids["sp3"]].state == CellState.PRE_REFORM

        # SP4 (1.3) — no questions -> NOT_IN_BANK
        assert all_cells[sp_ids["sp4"]].state == CellState.NOT_IN_BANK

        # SP6 (2.1) — has current question -> IN_BANK
        assert all_cells[sp_ids["sp6"]].state == CellState.IN_BANK

    def test_bank_heatmap_question_ids_in_cells(self, app_db, seeded_data):
        from app.services.heatmap_service import get_bank_coverage_heatmap
        result = get_bank_coverage_heatmap(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]
        q_ids = seeded_data["q_ids"]

        cell_sp2 = all_cells[sp_ids["sp2"]]
        assert q_ids["q1"] in cell_sp2.question_ids
        assert cell_sp2.question_count == 1


# ---------------------------------------------------------------------------
# Test: paper-specific heatmap accuracy
# ---------------------------------------------------------------------------

class TestPaperHeatmapAccuracy:
    def test_paper_heatmap_on_paper_state(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap
        from app.schemas.heatmap import CellState

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]

        # Q1 covers SP2 and is on paper -> ON_PAPER
        assert all_cells[sp_ids["sp2"]].state == CellState.ON_PAPER

    def test_paper_heatmap_in_bank_state_for_q_not_on_paper(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap
        from app.schemas.heatmap import CellState

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]

        # Q3 covers SP6 but is NOT on paper -> IN_BANK
        assert all_cells[sp_ids["sp6"]].state == CellState.IN_BANK

    def test_paper_heatmap_pre_reform_unchanged(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap
        from app.schemas.heatmap import CellState

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]

        # SP3 only has pre-reform question -> PRE_REFORM (even with paper context)
        assert all_cells[sp_ids["sp3"]].state == CellState.PRE_REFORM

    def test_paper_heatmap_not_in_bank_unchanged(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap
        from app.schemas.heatmap import CellState

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        all_cells = {cell.spec_point_id: cell for row in result.rows for cell in row.cells}
        sp_ids = seeded_data["sp_ids"]

        # SP4 has no questions -> NOT_IN_BANK
        assert all_cells[sp_ids["sp4"]].state == CellState.NOT_IN_BANK

    def test_paper_heatmap_covered_on_paper_count(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )

        # Only Q1 (covers SP2) is on paper -> covered_on_paper = 1
        assert result.covered_on_paper == 1

    def test_paper_heatmap_paper_build_id_set(self, app_db, seeded_data):
        from app.services.heatmap_service import get_paper_coverage_heatmap

        result = get_paper_coverage_heatmap(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert result.paper_build_id == seeded_data["paper_id"]


# ---------------------------------------------------------------------------
# Test: coverage stats accuracy
# ---------------------------------------------------------------------------

class TestCoverageStatsAccuracy:
    def test_stats_total_matches_heatmap(self, app_db, seeded_data):
        from app.services.heatmap_service import get_coverage_stats

        stats = get_coverage_stats(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert stats.total_spec_points == 6

    def test_stats_covered_on_paper(self, app_db, seeded_data):
        from app.services.heatmap_service import get_coverage_stats

        stats = get_coverage_stats(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert stats.covered_on_paper == 1

    def test_stats_percentage_correct(self, app_db, seeded_data):
        from app.services.heatmap_service import get_coverage_stats

        stats = get_coverage_stats(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # 1 out of 6 = 16.67%
        assert abs(stats.coverage_percentage - 16.67) < 0.1

    def test_stats_gap_count(self, app_db, seeded_data):
        from app.services.heatmap_service import get_coverage_stats

        stats = get_coverage_stats(
            db=app_db,
            paper_build_id=seeded_data["paper_id"],
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        # SP1, SP4, SP5 have no questions = 3 gaps
        assert stats.uncovered_gap_count == 3


# ---------------------------------------------------------------------------
# Test: coverage report HTML generation
# ---------------------------------------------------------------------------

class TestCoverageReportExport:
    def test_report_generates_html(self, app_db, seeded_data):
        from app.services.export.coverage_report import export_coverage_report

        html = export_coverage_report(
            paper_build_id=seeded_data["paper_id"],
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
            paper_title="Test Paper",
        )
        assert isinstance(html, str)
        assert len(html) > 100

    def test_report_contains_subject_board(self, app_db, seeded_data):
        from app.services.export.coverage_report import export_coverage_report

        html = export_coverage_report(
            paper_build_id=seeded_data["paper_id"],
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert seeded_data["board"] in html
        assert seeded_data["subject"] in html

    def test_report_contains_spec_codes(self, app_db, seeded_data):
        from app.services.export.coverage_report import export_coverage_report

        html = export_coverage_report(
            paper_build_id=seeded_data["paper_id"],
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert "1.1" in html
        assert "1.2" in html

    def test_report_is_valid_html(self, app_db, seeded_data):
        from app.services.export.coverage_report import export_coverage_report

        html_str = export_coverage_report(
            paper_build_id=seeded_data["paper_id"],
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert "<!DOCTYPE html>" in html_str
        assert "<html" in html_str
        assert "</html>" in html_str

    def test_bank_report_has_no_paper_id(self, app_db, seeded_data):
        from app.services.export.coverage_report import export_bank_coverage_report

        html_str = export_bank_coverage_report(
            db=app_db,
            board=seeded_data["board"],
            subject=seeded_data["subject"],
            level=seeded_data["level"],
        )
        assert isinstance(html_str, str)
        # Bank-wide report should not reference a specific paper ID
        assert "Paper #" not in html_str
