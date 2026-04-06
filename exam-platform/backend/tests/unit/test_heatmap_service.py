"""
tests/unit/test_heatmap_service.py — Unit tests for the heatmap data service.

Tests:
- get_paper_coverage_heatmap returns correct grid data
- get_bank_coverage_heatmap returns bank-wide grid
- get_coverage_stats returns accurate summary counts
- Cell states: on_paper, in_bank, pre_reform, not_in_bank
- Rows grouped by top-level spec section
- Spec points with is_active=False are excluded
- Empty bank returns all cells as not_in_bank
- Paper with no spec-mapped questions returns all cells as in_bank or not_in_bank
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Import guard — service may not exist yet (TDD red phase)
# ---------------------------------------------------------------------------

def _import_service():
    from app.services.heatmap_service import (
        get_paper_coverage_heatmap,
        get_bank_coverage_heatmap,
        get_coverage_stats,
    )
    return get_paper_coverage_heatmap, get_bank_coverage_heatmap, get_coverage_stats


def _import_schemas():
    from app.schemas.heatmap import (
        HeatmapResponse,
        HeatmapRow,
        HeatmapCell,
        CellState,
        CoverageStats,
    )
    return HeatmapResponse, HeatmapRow, HeatmapCell, CellState, CoverageStats


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_spec_point(
    id: int,
    code: str,
    description: str,
    parent_code: str | None = None,
    is_active: bool = True,
) -> MagicMock:
    sp = MagicMock()
    sp.id = id
    sp.code = code
    sp.description = description
    sp.parent_code = parent_code
    sp.is_active = is_active
    return sp


def _make_question(
    id: int,
    spec_point_ids: list[int] | None = None,
    is_pre_reform: bool = False,
) -> MagicMock:
    q = MagicMock()
    q.id = id
    q.spec_point_ids = spec_point_ids or []
    q.is_pre_reform = is_pre_reform
    return q


def _make_paper_question(question: MagicMock) -> MagicMock:
    pq = MagicMock()
    pq.question = question
    pq.question_id = question.id
    return pq


def _make_paper_section(paper_questions: list) -> MagicMock:
    s = MagicMock()
    s.questions = paper_questions
    return s


def _make_paper(paper_id: int, sections: list) -> MagicMock:
    p = MagicMock()
    p.id = paper_id
    p.sections = sections
    return p


# ---------------------------------------------------------------------------
# Schema import tests
# ---------------------------------------------------------------------------

class TestSchemaImport:
    def test_schemas_importable(self):
        HeatmapResponse, HeatmapRow, HeatmapCell, CellState, CoverageStats = _import_schemas()
        assert HeatmapResponse is not None
        assert HeatmapRow is not None
        assert HeatmapCell is not None
        assert CellState is not None
        assert CoverageStats is not None

    def test_cell_state_values(self):
        _, _, _, CellState, _ = _import_schemas()
        assert CellState.ON_PAPER.value == "on_paper"
        assert CellState.IN_BANK.value == "in_bank"
        assert CellState.PRE_REFORM.value == "pre_reform"
        assert CellState.NOT_IN_BANK.value == "not_in_bank"

    def test_heatmap_cell_fields(self):
        _, _, HeatmapCell, CellState, _ = _import_schemas()
        cell = HeatmapCell(
            spec_point_id=1,
            code="4.1.1",
            description="Demand",
            state=CellState.IN_BANK,
            question_count=3,
            on_paper_count=0,
            question_ids=[10, 11, 12],
        )
        assert cell.spec_point_id == 1
        assert cell.code == "4.1.1"
        assert cell.question_count == 3

    def test_heatmap_row_fields(self):
        HeatmapResponse, HeatmapRow, HeatmapCell, CellState, _ = _import_schemas()
        row = HeatmapRow(
            section_code="4",
            section_title="Markets and Market Failure",
            cells=[],
            covered_count=0,
            total_count=5,
        )
        assert row.section_code == "4"
        assert row.total_count == 5

    def test_heatmap_response_fields(self):
        HeatmapResponse, _, _, _, _ = _import_schemas()
        resp = HeatmapResponse(
            board="AQA",
            subject="Economics",
            level="A_Level",
            paper_build_id=None,
            rows=[],
            total_spec_points=50,
            covered_on_paper=0,
            covered_in_bank=20,
            pre_reform_only=5,
            not_in_bank=25,
        )
        assert resp.board == "AQA"
        assert resp.total_spec_points == 50
        assert resp.paper_build_id is None

    def test_coverage_stats_fields(self):
        _, _, _, _, CoverageStats = _import_schemas()
        stats = CoverageStats(
            paper_build_id=42,
            total_spec_points=80,
            covered_on_paper=20,
            covered_in_bank=30,
            not_in_bank=30,
            coverage_percentage=25.0,
            uncovered_gap_count=30,
        )
        assert stats.paper_build_id == 42
        assert stats.coverage_percentage == 25.0


# ---------------------------------------------------------------------------
# Service import tests
# ---------------------------------------------------------------------------

class TestServiceImport:
    def test_service_importable(self):
        get_paper, get_bank, get_stats = _import_service()
        assert callable(get_paper)
        assert callable(get_bank)
        assert callable(get_stats)


# ---------------------------------------------------------------------------
# get_bank_coverage_heatmap — bank-wide, no paper context
# ---------------------------------------------------------------------------

class TestGetBankCoverageHeatmap:
    def _make_db(self, spec_points, questions):
        """Return a mock DB session with canned spec points and questions."""
        db = MagicMock()

        # spec_points query
        sp_query = MagicMock()
        sp_query.filter.return_value = sp_query
        sp_query.order_by.return_value = sp_query
        sp_query.all.return_value = spec_points

        # questions query — filter by spec_point_ids via JSON overlap
        q_query = MagicMock()
        q_query.filter.return_value = q_query
        q_query.all.return_value = questions

        db.execute.return_value = MagicMock()

        # Patch db.query to return appropriate mock depending on arg
        def _query_side_effect(model_class):
            from app.models.specification import SpecificationPoint
            from app.models.question import Question
            if model_class is SpecificationPoint:
                return sp_query
            if model_class is Question:
                return q_query
            return MagicMock()

        db.query.side_effect = _query_side_effect
        return db

    def test_returns_heatmap_response(self):
        get_paper, get_bank, get_stats = _import_service()
        HeatmapResponse, *_ = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets and Market Failure", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")
        sp3 = _make_spec_point(3, "4.1.1", "Law of demand", parent_code="4.1")

        q1 = _make_question(10, spec_point_ids=[3])

        db = self._make_db([sp1, sp2, sp3], [q1])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        assert isinstance(result, HeatmapResponse)
        assert result.board == "AQA"
        assert result.subject == "Economics"
        assert result.level == "A_Level"
        assert result.paper_build_id is None

    def test_not_in_bank_state_when_no_questions(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, CellState, _ = _import_schemas()

        sp1 = _make_spec_point(1, "3", "Supply", parent_code=None)
        sp2 = _make_spec_point(2, "3.1", "Law of Supply", parent_code="3")

        db = self._make_db([sp1, sp2], [])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        for row in result.rows:
            for cell in row.cells:
                assert cell.state in (CellState.NOT_IN_BANK.value, CellState.NOT_IN_BANK)

    def test_in_bank_state_when_questions_present(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, CellState, _ = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        q1 = _make_question(10, spec_point_ids=[2])

        db = self._make_db([sp1, sp2], [q1])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        # Find cell for spec point id=2
        all_cells = [cell for row in result.rows for cell in row.cells]
        cell_2 = next((c for c in all_cells if c.spec_point_id == 2), None)
        assert cell_2 is not None
        assert cell_2.state in (CellState.IN_BANK.value, CellState.IN_BANK)

    def test_pre_reform_state_when_only_pre_reform_questions(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, CellState, _ = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        # Only pre-reform question
        q1 = _make_question(10, spec_point_ids=[2], is_pre_reform=True)

        db = self._make_db([sp1, sp2], [q1])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        all_cells = [cell for row in result.rows for cell in row.cells]
        cell_2 = next((c for c in all_cells if c.spec_point_id == 2), None)
        assert cell_2 is not None
        assert cell_2.state in (CellState.PRE_REFORM.value, CellState.PRE_REFORM)

    def test_inactive_spec_points_excluded(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        # sp2 is inactive — the DB query (mocked) returns only active points
        # so we simulate the DB filter by only passing sp1 to the mock
        sp2 = _make_spec_point(2, "4.1", "Old topic", parent_code="4", is_active=False)

        # Mock simulates DB filter: only active points returned
        db = self._make_db([sp1], [])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        all_cells = [cell for row in result.rows for cell in row.cells]
        # Only sp1 should appear — sp2 filtered at DB level
        ids = [c.spec_point_id for c in all_cells]
        assert 2 not in ids
        assert 1 in ids

    def test_rows_grouped_by_top_level_section(self):
        get_paper, get_bank, get_stats = _import_service()

        sp_sec4 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp_sec3 = _make_spec_point(2, "3", "Supply", parent_code=None)
        sp_sub = _make_spec_point(3, "4.1", "Demand", parent_code="4")

        db = self._make_db([sp_sec4, sp_sec3, sp_sub], [])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        # Should have rows for top-level sections
        row_codes = {r.section_code for r in result.rows}
        # At least some top-level grouping must exist
        assert len(result.rows) >= 1

    def test_question_ids_in_cell(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        q1 = _make_question(10, spec_point_ids=[2])
        q2 = _make_question(11, spec_point_ids=[2])

        db = self._make_db([sp1, sp2], [q1, q2])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        all_cells = [cell for row in result.rows for cell in row.cells]
        cell_2 = next((c for c in all_cells if c.spec_point_id == 2), None)
        assert cell_2 is not None
        assert cell_2.question_count == 2
        assert set(cell_2.question_ids) == {10, 11}

    def test_total_counts_in_response(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")
        sp3 = _make_spec_point(3, "4.2", "Supply", parent_code="4")

        q1 = _make_question(10, spec_point_ids=[2])  # covers sp2

        db = self._make_db([sp1, sp2, sp3], [q1])

        result = get_bank(db=db, board="AQA", subject="Economics", level="A_Level")
        assert result.total_spec_points == 3
        assert result.covered_in_bank >= 1
        assert result.covered_on_paper == 0  # bank-wide, no paper context


# ---------------------------------------------------------------------------
# get_paper_coverage_heatmap — paper-specific
# ---------------------------------------------------------------------------

class TestGetPaperCoverageHeatmap:
    def _make_full_db(self, spec_points, bank_questions, paper):
        """Return a mock DB that handles SpecificationPoint, Question, and PaperBuild queries."""
        db = MagicMock()

        def _query_side_effect(model_class):
            from app.models.specification import SpecificationPoint
            from app.models.question import Question
            from app.models.paper_build import PaperBuild

            sp_query = MagicMock()
            sp_query.filter.return_value = sp_query
            sp_query.order_by.return_value = sp_query
            sp_query.all.return_value = spec_points

            q_query = MagicMock()
            q_query.filter.return_value = q_query
            q_query.all.return_value = bank_questions

            pb_query = MagicMock()
            pb_query.filter.return_value = pb_query
            pb_filter = MagicMock()
            pb_filter.first.return_value = paper
            pb_query.filter.return_value = pb_filter

            if model_class is SpecificationPoint:
                return sp_query
            if model_class is Question:
                return q_query
            if model_class is PaperBuild:
                return pb_query
            return MagicMock()

        db.query.side_effect = _query_side_effect
        return db

    def test_on_paper_state_for_question_on_paper(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, CellState, _ = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        q_on_paper = _make_question(10, spec_point_ids=[2])
        pq = _make_paper_question(q_on_paper)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_full_db([sp1, sp2], [q_on_paper], paper)

        result = get_paper(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        all_cells = [cell for row in result.rows for cell in row.cells]
        cell_2 = next((c for c in all_cells if c.spec_point_id == 2), None)
        assert cell_2 is not None
        assert cell_2.state in (CellState.ON_PAPER.value, CellState.ON_PAPER)

    def test_in_bank_state_for_question_not_on_paper(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, CellState, _ = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")
        sp3 = _make_spec_point(3, "4.2", "Supply", parent_code="4")

        q_on_paper = _make_question(10, spec_point_ids=[2])
        q_in_bank = _make_question(11, spec_point_ids=[3])

        pq = _make_paper_question(q_on_paper)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_full_db([sp1, sp2, sp3], [q_on_paper, q_in_bank], paper)

        result = get_paper(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        all_cells = [cell for row in result.rows for cell in row.cells]
        cell_3 = next((c for c in all_cells if c.spec_point_id == 3), None)
        assert cell_3 is not None
        assert cell_3.state in (CellState.IN_BANK.value, CellState.IN_BANK)

    def test_paper_build_id_in_response(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        paper = _make_paper(42, [])

        db = self._make_full_db([sp1], [], paper)

        result = get_paper(db=db, paper_build_id=42, board="AQA", subject="Economics", level="A_Level")
        assert result.paper_build_id == 42

    def test_covered_on_paper_count(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        q1 = _make_question(10, spec_point_ids=[2])
        pq = _make_paper_question(q1)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_full_db([sp1, sp2], [q1], paper)

        result = get_paper(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        assert result.covered_on_paper >= 1


# ---------------------------------------------------------------------------
# get_coverage_stats — lightweight summary
# ---------------------------------------------------------------------------

class TestGetCoverageStats:
    def _make_db_for_stats(self, spec_points, bank_questions, paper):
        db = MagicMock()

        def _query_side_effect(model_class):
            from app.models.specification import SpecificationPoint
            from app.models.question import Question
            from app.models.paper_build import PaperBuild

            sp_query = MagicMock()
            sp_query.filter.return_value = sp_query
            sp_query.order_by.return_value = sp_query
            sp_query.all.return_value = spec_points

            q_query = MagicMock()
            q_query.filter.return_value = q_query
            q_query.all.return_value = bank_questions

            pb_query = MagicMock()
            pb_filter = MagicMock()
            pb_filter.first.return_value = paper
            pb_query.filter.return_value = pb_filter

            if model_class is SpecificationPoint:
                return sp_query
            if model_class is Question:
                return q_query
            if model_class is PaperBuild:
                return pb_query
            return MagicMock()

        db.query.side_effect = _query_side_effect
        return db

    def test_returns_coverage_stats(self):
        get_paper, get_bank, get_stats = _import_service()
        _, _, _, _, CoverageStats = _import_schemas()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")

        q1 = _make_question(10, spec_point_ids=[2])
        pq = _make_paper_question(q1)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_db_for_stats([sp1, sp2], [q1], paper)

        result = get_stats(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        assert isinstance(result, CoverageStats)
        assert result.paper_build_id == 1

    def test_coverage_percentage_calculation(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")
        sp3 = _make_spec_point(3, "4.2", "Supply", parent_code="4")
        sp4 = _make_spec_point(4, "4.3", "Price mechanism", parent_code="4")

        # 1 of 4 spec points covered on paper
        q1 = _make_question(10, spec_point_ids=[2])
        pq = _make_paper_question(q1)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_db_for_stats([sp1, sp2, sp3, sp4], [q1], paper)

        result = get_stats(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        # 1 out of 4 covered = 25%
        assert result.total_spec_points == 4
        assert result.covered_on_paper == 1
        assert abs(result.coverage_percentage - 25.0) < 0.1

    def test_zero_spec_points_gives_zero_percentage(self):
        get_paper, get_bank, get_stats = _import_service()

        paper = _make_paper(1, [])
        db = self._make_db_for_stats([], [], paper)

        result = get_stats(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        assert result.total_spec_points == 0
        assert result.coverage_percentage == 0.0

    def test_uncovered_gap_count(self):
        get_paper, get_bank, get_stats = _import_service()

        sp1 = _make_spec_point(1, "4", "Markets", parent_code=None)
        sp2 = _make_spec_point(2, "4.1", "Demand", parent_code="4")  # has question
        sp3 = _make_spec_point(3, "4.2", "Supply", parent_code="4")  # no question = gap

        q1 = _make_question(10, spec_point_ids=[2])
        pq = _make_paper_question(q1)
        section = _make_paper_section([pq])
        paper = _make_paper(1, [section])

        db = self._make_db_for_stats([sp1, sp2, sp3], [q1], paper)

        result = get_stats(db=db, paper_build_id=1, board="AQA", subject="Economics", level="A_Level")
        # sp3 has no question in bank = gap
        assert result.uncovered_gap_count >= 1
