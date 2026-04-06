"""
tests/unit/test_tiered_export.py — Unit tests for tiered paper splitting service.

Tests:
  - Splits paper into Foundation (Foundation-only + Shared) questions
  - Splits paper into Higher (Higher-only + Shared) questions
  - Independent question numbering per tier
  - Cover page indicates tier label
  - Produces four outputs: Foundation Paper, Foundation MS, Higher Paper, Higher MS
  - Questions assigned "Foundation" appear only in Foundation output
  - Questions assigned "Higher" appear only in Higher output
  - Questions assigned "Shared" appear in both outputs
  - Marks totals are calculated independently per tier
  - Empty tier handled gracefully (tier with no questions)
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch, call
from types import SimpleNamespace


# ---------------------------------------------------------------------------
# Minimal stub helpers
# ---------------------------------------------------------------------------

def _make_question(q_id: int, marks: int = 3, text: str = "") -> SimpleNamespace:
    """Create a minimal Question stub."""
    return SimpleNamespace(
        id=q_id,
        marks=marks,
        question_text=text or f"Question text {q_id}",
        question_type="Structured",
        images=[],
        equations=[],
        sub_questions=[],
    )


def _make_paper_question(
    pq_id: int,
    question: SimpleNamespace,
    tier_assignment: str,
    order_index: int = 0,
    custom_marks: int | None = None,
) -> SimpleNamespace:
    """Create a minimal PaperQuestion stub."""
    return SimpleNamespace(
        id=pq_id,
        question_id=question.id,
        question=question,
        tier_assignment=tier_assignment,
        order_index=order_index,
        custom_marks=custom_marks,
        answer_space_override=None,
    )


def _make_section(
    section_id: int,
    title: str,
    questions: list,
    order_index: int = 0,
) -> SimpleNamespace:
    """Create a minimal PaperSection stub."""
    return SimpleNamespace(
        id=section_id,
        title=title,
        instructions=None,
        question_type_descriptor=None,
        order_index=order_index,
        marks=sum(
            pq.custom_marks if pq.custom_marks is not None else pq.question.marks
            for pq in questions
        ),
        questions=questions,
    )


def _make_paper(
    paper_id: int = 1,
    title: str = "Test Paper",
    tiered_mode: bool = True,
    sections: list | None = None,
    total_marks: int = 0,
) -> SimpleNamespace:
    """Create a minimal PaperBuild stub."""
    sects = sections or []
    return SimpleNamespace(
        id=paper_id,
        title=title,
        subject="Mathematics",
        board_attribution="AQA",
        qualification_level="GCSE",
        tier=None,
        tiered_mode=tiered_mode,
        date="2026-06-01",
        duration_minutes=90,
        instructions="Answer all questions.",
        total_marks=total_marks,
        watermark_text=None,
        cover_page_config=None,
        sections=sects,
        reference_supplement_id=None,
    )


# ---------------------------------------------------------------------------
# Import under test
# ---------------------------------------------------------------------------

from app.services.export.tiered_export import (
    TieredExportResult,
    filter_paper_for_tier,
    generate_tiered_exports,
    compute_tier_marks,
    FOUNDATION_TIER,
    HIGHER_TIER,
    SHARED_TIER,
)


# ---------------------------------------------------------------------------
# Tests: constants
# ---------------------------------------------------------------------------

class TestTierConstants:
    def test_tier_constant_values(self):
        assert FOUNDATION_TIER == "Foundation"
        assert HIGHER_TIER == "Higher"
        assert SHARED_TIER == "Shared"


# ---------------------------------------------------------------------------
# Tests: filter_paper_for_tier
# ---------------------------------------------------------------------------

class TestFilterPaperForTier:
    """Tests for filter_paper_for_tier() which filters a PaperBuild to one tier."""

    def test_foundation_includes_foundation_only_questions(self):
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=5)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Higher", order_index=1)
        section = _make_section(1, "Section A", [pq1, pq2])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        ids = {pq.question_id for pq in all_qs}
        assert 1 in ids
        assert 2 not in ids

    def test_foundation_includes_shared_questions(self):
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=5)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        section = _make_section(1, "Section A", [pq1, pq2])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        ids = {pq.question_id for pq in all_qs}
        assert 1 in ids
        assert 2 in ids

    def test_higher_includes_higher_only_questions(self):
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=5)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Higher", order_index=1)
        section = _make_section(1, "Section A", [pq1, pq2])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, HIGHER_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        ids = {pq.question_id for pq in all_qs}
        assert 2 in ids
        assert 1 not in ids

    def test_higher_includes_shared_questions(self):
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=5)
        pq1 = _make_paper_question(1, q1, "Higher", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        section = _make_section(1, "Section A", [pq1, pq2])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, HIGHER_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        ids = {pq.question_id for pq in all_qs}
        assert 1 in ids
        assert 2 in ids

    def test_foundation_excludes_higher_only_questions(self):
        q1 = _make_question(1, marks=6)
        pq1 = _make_paper_question(1, q1, "Higher", order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        assert len(all_qs) == 0

    def test_higher_excludes_foundation_only_questions(self):
        q1 = _make_question(1, marks=3)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, HIGHER_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        assert len(all_qs) == 0

    def test_filtered_tier_label_set_on_paper(self):
        paper = _make_paper(sections=[])
        foundation_filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        higher_filtered = filter_paper_for_tier(paper, HIGHER_TIER)
        assert foundation_filtered.tier == "Foundation Tier"
        assert higher_filtered.tier == "Higher Tier"

    def test_sections_without_questions_are_excluded(self):
        """Sections that become empty after tier filtering are excluded."""
        q1 = _make_question(1, marks=3)
        pq1 = _make_paper_question(1, q1, "Higher", order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        # Section A had only a Higher question — should be removed
        assert len(filtered.sections) == 0

    def test_empty_tier_assignment_treated_as_shared(self):
        """Questions with None or empty tier_assignment are treated as Shared."""
        q1 = _make_question(1, marks=3)
        pq1 = _make_paper_question(1, q1, None, order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        foundation_filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        higher_filtered = filter_paper_for_tier(paper, HIGHER_TIER)
        all_foundation = [pq for s in foundation_filtered.sections for pq in s.questions]
        all_higher = [pq for s in higher_filtered.sections for pq in s.questions]
        assert len(all_foundation) == 1
        assert len(all_higher) == 1

    def test_question_order_preserved_within_tier(self):
        """Questions retain their relative order_index within their tier."""
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=4)
        q3 = _make_question(3, marks=5)
        pq1 = _make_paper_question(1, q1, "Shared", order_index=0)
        pq2 = _make_paper_question(2, q2, "Higher", order_index=1)
        pq3 = _make_paper_question(3, q3, "Shared", order_index=2)
        section = _make_section(1, "Section A", [pq1, pq2, pq3])
        paper = _make_paper(sections=[section])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        all_qs = [pq for s in filtered.sections for pq in s.questions]
        ids = [pq.question_id for pq in all_qs]
        assert ids == [1, 3]

    def test_independent_question_numbering_per_tier(self):
        """Each tier's questions are renumbered starting at index 0."""
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=4)
        q3 = _make_question(3, marks=5)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        pq3 = _make_paper_question(3, q3, "Higher", order_index=2)
        section = _make_section(1, "Section A", [pq1, pq2, pq3])
        paper = _make_paper(sections=[section])

        foundation = filter_paper_for_tier(paper, FOUNDATION_TIER)
        higher = filter_paper_for_tier(paper, HIGHER_TIER)

        foundation_qs = [pq for s in foundation.sections for pq in s.questions]
        higher_qs = [pq for s in higher.sections for pq in s.questions]

        # Foundation: pq1 (Foundation), pq2 (Shared) — 2 questions, ordered 0,1
        assert len(foundation_qs) == 2
        assert foundation_qs[0].order_index == 0
        assert foundation_qs[1].order_index == 1

        # Higher: pq3 (Higher), pq2 (Shared) — order maintained
        assert len(higher_qs) == 2

    def test_multiple_sections_each_filtered_independently(self):
        q1 = _make_question(1, marks=3)
        q2 = _make_question(2, marks=5)
        q3 = _make_question(3, marks=4)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=0)
        pq3 = _make_paper_question(3, q3, "Higher", order_index=1)
        section_a = _make_section(1, "Section A", [pq1], order_index=0)
        section_b = _make_section(2, "Section B", [pq2, pq3], order_index=1)
        paper = _make_paper(sections=[section_a, section_b])

        filtered = filter_paper_for_tier(paper, FOUNDATION_TIER)
        # Section A: pq1 (Foundation) — included
        # Section B: pq2 (Shared) — included; pq3 (Higher) — excluded
        assert len(filtered.sections) == 2
        section_b_qs = [pq for s in filtered.sections if s.id == 2 for pq in s.questions]
        assert len(section_b_qs) == 1
        assert section_b_qs[0].question_id == 2


# ---------------------------------------------------------------------------
# Tests: compute_tier_marks
# ---------------------------------------------------------------------------

class TestComputeTierMarks:
    def test_marks_summed_for_foundation(self):
        q1 = _make_question(1, marks=5)
        q2 = _make_question(2, marks=3)
        q3 = _make_question(3, marks=7)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        pq3 = _make_paper_question(3, q3, "Higher", order_index=2)
        section = _make_section(1, "Section A", [pq1, pq2, pq3])
        paper = _make_paper(sections=[section])

        total = compute_tier_marks(paper, FOUNDATION_TIER)
        assert total == 8  # q1(5) + q2(3)

    def test_marks_summed_for_higher(self):
        q1 = _make_question(1, marks=5)
        q2 = _make_question(2, marks=3)
        q3 = _make_question(3, marks=7)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        pq3 = _make_paper_question(3, q3, "Higher", order_index=2)
        section = _make_section(1, "Section A", [pq1, pq2, pq3])
        paper = _make_paper(sections=[section])

        total = compute_tier_marks(paper, HIGHER_TIER)
        assert total == 10  # q2(3) + q3(7)

    def test_custom_marks_used_when_set(self):
        q1 = _make_question(1, marks=5)
        pq1 = _make_paper_question(1, q1, "Shared", order_index=0, custom_marks=8)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        total = compute_tier_marks(paper, FOUNDATION_TIER)
        assert total == 8  # custom_marks overrides question.marks

    def test_zero_marks_for_empty_tier(self):
        q1 = _make_question(1, marks=5)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        total = compute_tier_marks(paper, HIGHER_TIER)
        assert total == 0


# ---------------------------------------------------------------------------
# Tests: TieredExportResult dataclass
# ---------------------------------------------------------------------------

class TestTieredExportResult:
    def test_result_has_expected_keys(self):
        result = TieredExportResult(
            foundation_paper_pdf=b"PDF1",
            foundation_ms_pdf=b"PDF2",
            higher_paper_pdf=b"PDF3",
            higher_ms_pdf=b"PDF4",
            foundation_marks=40,
            higher_marks=50,
        )
        assert result.foundation_paper_pdf == b"PDF1"
        assert result.foundation_ms_pdf == b"PDF2"
        assert result.higher_paper_pdf == b"PDF3"
        assert result.higher_ms_pdf == b"PDF4"
        assert result.foundation_marks == 40
        assert result.higher_marks == 50

    def test_result_as_dict(self):
        result = TieredExportResult(
            foundation_paper_pdf=b"A",
            foundation_ms_pdf=b"B",
            higher_paper_pdf=b"C",
            higher_ms_pdf=b"D",
            foundation_marks=30,
            higher_marks=45,
        )
        d = result.as_dict()
        assert set(d.keys()) == {
            "foundation_paper_pdf",
            "foundation_ms_pdf",
            "higher_paper_pdf",
            "higher_ms_pdf",
            "foundation_marks",
            "higher_marks",
        }


# ---------------------------------------------------------------------------
# Tests: generate_tiered_exports (integration-level unit test with mocks)
# ---------------------------------------------------------------------------

class TestGenerateTieredExports:
    """Tests for generate_tiered_exports() — mocks out PDF rendering."""

    def test_returns_tiered_export_result(self):
        q1 = _make_question(1, marks=5)
        q2 = _make_question(2, marks=4)
        q3 = _make_question(3, marks=6)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Shared", order_index=1)
        pq3 = _make_paper_question(3, q3, "Higher", order_index=2)
        section = _make_section(1, "Section A", [pq1, pq2, pq3])
        paper = _make_paper(sections=[section])

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"PDF") as mock_pdf,
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"MS") as mock_ms,
        ):
            result = generate_tiered_exports(paper)

        assert isinstance(result, TieredExportResult)
        assert result.foundation_paper_pdf == b"PDF"
        assert result.foundation_ms_pdf == b"MS"
        assert result.higher_paper_pdf == b"PDF"
        assert result.higher_ms_pdf == b"MS"

    def test_four_render_calls_made(self):
        q1 = _make_question(1, marks=5)
        pq1 = _make_paper_question(1, q1, "Shared", order_index=0)
        section = _make_section(1, "Section A", [pq1])
        paper = _make_paper(sections=[section])

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"PDF") as mock_pdf,
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"MS") as mock_ms,
        ):
            generate_tiered_exports(paper)

        assert mock_pdf.call_count == 2   # Foundation paper + Higher paper
        assert mock_ms.call_count == 2    # Foundation MS + Higher MS

    def test_foundation_marks_computed_correctly(self):
        q1 = _make_question(1, marks=5)
        q2 = _make_question(2, marks=3)
        pq1 = _make_paper_question(1, q1, "Foundation", order_index=0)
        pq2 = _make_paper_question(2, q2, "Higher", order_index=1)
        section = _make_section(1, "Section A", [pq1, pq2])
        paper = _make_paper(sections=[section])

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"PDF"),
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"MS"),
        ):
            result = generate_tiered_exports(paper)

        assert result.foundation_marks == 5
        assert result.higher_marks == 3

    def test_non_tiered_paper_raises_error(self):
        paper = _make_paper(tiered_mode=False, sections=[])
        with pytest.raises(ValueError, match="tiered_mode"):
            generate_tiered_exports(paper)
