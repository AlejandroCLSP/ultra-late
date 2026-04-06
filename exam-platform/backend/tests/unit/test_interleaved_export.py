"""
tests/unit/test_interleaved_export.py — Tests for interleaved PDF export.

T207: Tests for render_interleaved_pdf — alternating question/mark scheme pages.

Interleaved layout: each question page is immediately followed by its mark
scheme page (as a full separate page — not simulating double-sided printing).
No transitional page is used in interleaved mode.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import patch

import pytest


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

@dataclass
class StubMarkScheme:
    levels: Any = None
    points: list = field(default_factory=lambda: [{"text": "Correct answer", "marks": 2}])
    text: Optional[str] = None
    examiner_notes: Optional[str] = None
    ao_annotations: Optional[list] = None


@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "Define osmosis."
    rendered_stem: str = "<p>Define osmosis.</p>"
    question_type: str = "Structured"
    options: list = field(default_factory=list)
    images: list = field(default_factory=list)
    table_data: Any = None
    sub_parts: list = field(default_factory=list)
    mark_scheme: Optional[Any] = None
    group_id: Optional[int] = None


@dataclass
class StubPaperQuestion:
    id: int = 1
    question_id: int = 1
    order_index: int = 0
    answer_space_override: Any = None
    tier_assignment: str = "Shared"
    custom_marks: Optional[int] = 2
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
    marks: int = 4
    questions: list = field(default_factory=list)


@dataclass
class StubPaperBuild:
    id: int = 1
    title: str = "Biology Mock Paper"
    subject: str = "Biology"
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = "GCSE"
    tier: Optional[str] = None
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-10"
    duration_minutes: Optional[int] = 60
    instructions: Optional[str] = None
    total_marks: int = 4
    status: str = "Draft"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


def _make_two_question_paper() -> StubPaperBuild:
    ms1 = StubMarkScheme(points=[{"text": "Answer A", "marks": 2}])
    ms2 = StubMarkScheme(points=[{"text": "Answer B", "marks": 2}])
    q1 = StubQuestion(id=1, stem_text="Question 1 stem.", mark_scheme=ms1)
    q2 = StubQuestion(id=2, stem_text="Question 2 stem.", mark_scheme=ms2)
    pq1 = StubPaperQuestion(id=1, question=q1, custom_marks=2)
    pq2 = StubPaperQuestion(id=2, question=q2, custom_marks=2)
    section = StubPaperSection(questions=[pq1, pq2], marks=4)
    return StubPaperBuild(sections=[section])


def _make_paper_no_ms() -> StubPaperBuild:
    """Paper where questions have no mark scheme."""
    q1 = StubQuestion(id=10, mark_scheme=None)
    pq1 = StubPaperQuestion(id=10, question=q1)
    section = StubPaperSection(questions=[pq1])
    return StubPaperBuild(id=10, sections=[section])


from app.services.export.pdf_renderer import render_interleaved_pdf  # noqa: E402


class TestRenderInterleavedPdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 interleaved"
        paper = _make_two_question_paper()
        result = render_interleaved_pdf(paper)
        assert isinstance(result, bytes)
        assert len(result) > 0

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_transitional_page_in_html(self, mock_render):
        """Interleaved mode does not use the transitional page."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "transitional" not in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_question_stems_present(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "Question 1 stem" in html
        assert "Question 2 stem" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_mark_scheme_content_in_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "Answer A" in html
        assert "Answer B" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_appended_mark_scheme_section(self, mock_render):
        """In interleaved mode, no separate mark scheme section at end."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        # mark-scheme-page (separate section at end) should not be present
        assert 'class="mark-scheme-page"' not in html or "mark-scheme-header" not in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "screen.css" not in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_question_without_ms_renders_without_error(self, mock_render):
        """Questions with no mark scheme should not cause a render error."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_paper_no_ms()
        result = render_interleaved_pdf(paper)
        assert isinstance(result, bytes)

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_interleaved_ms_label_present(self, mock_render):
        """Each inline mark scheme page should have an identifying label."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_two_question_paper()
        render_interleaved_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "interleaved-ms-page" in html or "Mark scheme" in html
