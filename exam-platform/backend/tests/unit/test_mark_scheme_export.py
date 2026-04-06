"""
tests/unit/test_mark_scheme_export.py — Tests for mark scheme PDF export.

T205: Tests for render_mark_scheme_pdf — separate mark scheme PDF generation.

The mark scheme PDF follows the canonical layout:
  1. Cover/header page
  2. Extra working space pages (proportional to mark weight)
  3. Transitional page ("The next page contains the mark scheme")
  4. Mark scheme pages in question order
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

@dataclass
class StubMarkScheme:
    levels: Any = None
    points: list = field(default_factory=list)
    text: Optional[str] = None
    examiner_notes: Optional[str] = None
    ao_annotations: Optional[list] = None


@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "Explain photosynthesis."
    rendered_stem: str = "<p>Explain photosynthesis.</p>"
    question_type: str = "ExtendedWriting"
    options: list = field(default_factory=list)
    images: list = field(default_factory=list)
    table_data: Any = None
    sub_parts: list = field(default_factory=list)
    mark_scheme: Any = None
    group_id: Optional[int] = None


@dataclass
class StubPaperQuestion:
    id: int = 1
    question_id: int = 1
    order_index: int = 0
    answer_space_override: Any = None
    tier_assignment: str = "Shared"
    custom_marks: Optional[int] = 8
    question: StubQuestion = field(default_factory=StubQuestion)

    @property
    def effective_marks(self) -> int:
        return self.custom_marks or 1


@dataclass
class StubPaperSection:
    id: int = 1
    title: str = "Section A"
    instructions: Optional[str] = None
    question_type_descriptor: Optional[str] = None
    order_index: int = 0
    marks: int = 8
    questions: list = field(default_factory=list)


@dataclass
class StubPaperBuild:
    id: int = 1
    title: str = "Biology A-Level Practice Paper"
    subject: str = "Biology"
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = "A_Level"
    tier: Optional[str] = None
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-15"
    duration_minutes: Optional[int] = 120
    instructions: Optional[str] = None
    total_marks: int = 8
    status: str = "Final"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


def _make_paper_with_ms() -> StubPaperBuild:
    ms = StubMarkScheme(
        points=[
            {"text": "Light energy absorbed by chlorophyll", "marks": 2},
            {"text": "CO2 and water converted to glucose and oxygen", "marks": 2},
            {"text": "Takes place in the chloroplast", "marks": 2},
            {"text": "Accept: light-dependent and light-independent reactions", "marks": 2},
        ]
    )
    q = StubQuestion(id=1, mark_scheme=ms)
    pq = StubPaperQuestion(question=q, custom_marks=8)
    section = StubPaperSection(questions=[pq])
    return StubPaperBuild(sections=[section])


def _make_multi_question_paper() -> StubPaperBuild:
    """Paper with MCQ (no extra space), Structured (medium), ExtendedWriting (large)."""
    ms1 = StubMarkScheme(points=[{"text": "B", "marks": 1}])
    ms2 = StubMarkScheme(points=[
        {"text": "Define the term", "marks": 2},
        {"text": "Give an example", "marks": 2},
    ])
    ms3 = StubMarkScheme(levels=[
        {"level": 3, "marks": "7-8", "descriptor": "Detailed explanation"},
        {"level": 2, "marks": "4-6", "descriptor": "Some analysis"},
        {"level": 1, "marks": "1-3", "descriptor": "Limited response"},
    ])

    q1 = StubQuestion(id=1, question_type="MCQ", stem_text="Q1", mark_scheme=ms1)
    q2 = StubQuestion(id=2, question_type="Structured", stem_text="Q2", mark_scheme=ms2)
    q3 = StubQuestion(id=3, question_type="ExtendedWriting", stem_text="Q3", mark_scheme=ms3)

    pq1 = StubPaperQuestion(id=1, question=q1, custom_marks=1)
    pq2 = StubPaperQuestion(id=2, question=q2, custom_marks=4)
    pq3 = StubPaperQuestion(id=3, question=q3, custom_marks=8)

    s1 = StubPaperSection(id=1, title="Section A", questions=[pq1, pq2], marks=5)
    s2 = StubPaperSection(id=2, title="Section B", questions=[pq3], marks=8)
    return StubPaperBuild(id=2, sections=[s1, s2], total_marks=13)


from app.services.export.pdf_renderer import render_mark_scheme_pdf  # noqa: E402


class TestRenderMarkSchemePdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 mark scheme"
        paper = _make_paper_with_ms()
        result = render_mark_scheme_pdf(paper)
        assert isinstance(result, bytes)
        assert len(result) > 0

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_matches_paper_structure(self, mock_render):
        """Mark scheme should reference the same sections as the paper."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_multi_question_paper()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "Section A" in html
        assert "Section B" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_extra_working_space_pages_present(self, mock_render):
        """Extra working space pages must appear for high-mark questions."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_multi_question_paper()  # 8-mark ExtendedWriting in Section B
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "extra-space" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_transitional_page_present(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_paper_with_ms()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "The next page contains the mark scheme" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_mark_scheme_pages_in_question_order(self, mock_render):
        """Mark scheme questions should appear in sequential order."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_multi_question_paper()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        # ms-q1 should appear before ms-q3
        pos1 = html.find("ms-q1")
        pos3 = html.find("ms-q3")
        assert pos1 >= 0
        assert pos3 >= 0
        assert pos1 < pos3

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_level_based_ms_renders_table(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_multi_question_paper()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "mark-scheme-level-table" in html
        assert "Detailed explanation" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_point_based_ms_rendered(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_paper_with_ms()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "chlorophyll" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_teacher_use_only_note(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_paper_with_ms()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "teacher" in html.lower() or "not for distribution" in html.lower()

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css_in_pdf(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_paper_with_ms()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "screen.css" not in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_extra_space_calculated_correctly_for_mcq(self, mock_render):
        """MCQ questions should NOT generate extra working space pages."""
        mock_render.return_value = b"%PDF-1.4"
        ms = StubMarkScheme(points=[{"text": "B", "marks": 1}])
        q = StubQuestion(id=99, question_type="MCQ", stem_text="MCQ", mark_scheme=ms)
        pq = StubPaperQuestion(question=q, custom_marks=1)
        section = StubPaperSection(questions=[pq])
        paper = StubPaperBuild(id=99, sections=[section], total_marks=1)
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        # Extra space pages should NOT appear for MCQ-only papers
        # (they would appear as "extra-space-ms-1" etc.)
        assert "extra-space-ms-1" not in html
