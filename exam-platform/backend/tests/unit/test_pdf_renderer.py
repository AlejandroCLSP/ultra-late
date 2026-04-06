"""
tests/unit/test_pdf_renderer.py — Tests for the PDF export engine.

TDD: tests written before the implementation in
     app/services/export/pdf_renderer.py.

Architecture: PDF export uses Playwright headless Chromium to print the
same HTML produced by preview_renderer.py. The HTML IS the source of truth —
PDF output is guaranteed to match the preview.

Note: Tests that require Playwright (live PDF generation) are marked with
@pytest.mark.playwright and may be skipped if Playwright browsers are not
installed. Pure unit tests (HTML generation, option validation) always run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Stub models (same shape as in test_preview_renderer.py)
# ---------------------------------------------------------------------------

@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "What is 2 + 2?"
    rendered_stem: str = "<p>What is 2 + 2?</p>"
    question_type: str = "MCQ"
    options: list = field(default_factory=lambda: [
        {"letter": "A", "text": "3"},
        {"letter": "B", "text": "4"},
        {"letter": "C", "text": "5"},
        {"letter": "D", "text": "6"},
    ])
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
    custom_marks: Optional[int] = 1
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
    marks: int = 1
    questions: list = field(default_factory=list)


@dataclass
class StubPaperBuild:
    id: int = 1
    title: str = "Test Paper"
    subject: str = "Mathematics"
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = "GCSE"
    tier: Optional[str] = None
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-01"
    duration_minutes: Optional[int] = 60
    instructions: Optional[str] = None
    total_marks: int = 1
    status: str = "Draft"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


def _make_simple_paper() -> StubPaperBuild:
    q = StubQuestion()
    pq = StubPaperQuestion(question=q)
    section = StubPaperSection(questions=[pq])
    return StubPaperBuild(sections=[section])


def _make_extended_paper() -> StubPaperBuild:
    """30-question paper for performance testing."""
    questions = []
    for i in range(30):
        q = StubQuestion(id=i + 1, question_type="Structured",
                         rendered_stem=f"<p>Question {i+1} stem text.</p>")
        pq = StubPaperQuestion(id=i + 1, question=q, custom_marks=2)
        questions.append(pq)
    section = StubPaperSection(id=1, title="Section A", questions=questions, marks=60)
    return StubPaperBuild(id=99, sections=[section], total_marks=60)


# ---------------------------------------------------------------------------
# Import service under test
# ---------------------------------------------------------------------------

from app.services.export.pdf_renderer import (  # noqa: E402
    PdfExportOptions,
    render_interleaved_pdf,
    render_mark_scheme_pdf,
    render_pdf,
    render_screen_pdf,
)


# ===========================================================================
# Tests: PdfExportOptions
# ===========================================================================

class TestPdfExportOptions:

    def test_defaults(self):
        opts = PdfExportOptions()
        assert opts.print_ready is True
        assert opts.scale == 2
        assert opts.print_background is True
        assert opts.format == "A4"
        assert opts.margin_top == "2cm"
        assert opts.margin_bottom == "2.5cm"
        assert opts.margin_left == "2cm"
        assert opts.margin_right == "2cm"

    def test_screen_preset(self):
        opts = PdfExportOptions.for_screen()
        assert opts.print_ready is False
        assert opts.scale == 1

    def test_print_preset(self):
        opts = PdfExportOptions.for_print()
        assert opts.print_ready is True
        assert opts.scale == 2


# ===========================================================================
# Tests: render_pdf (mocked Playwright)
# ===========================================================================

class TestRenderPdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 fake-pdf-content"
        paper = _make_simple_paper()
        result = render_pdf(paper)
        assert isinstance(result, bytes)
        assert len(result) > 0

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_calls_render_with_correct_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_pdf(paper)
        mock_render.assert_called_once()
        # First arg should be the HTML string
        html_arg = mock_render.call_args[0][0]
        assert isinstance(html_arg, str)
        assert "<!DOCTYPE html>" in html_arg.lower() or "<!doctype html>" in html_arg.lower()

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_print_ready_uses_scale_2(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_pdf(paper, print_ready=True)
        opts_arg = mock_render.call_args[0][1]
        assert opts_arg.scale == 2

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_html_contains_paper_title(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        paper.title = "Unique Paper Title XYZ"
        render_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "Unique Paper Title XYZ" in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css_in_pdf_html(self, mock_render):
        """PDF export must not include screen.css (print-only mode)."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "screen.css" not in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_watermark_included_when_draft(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        paper.watermark_text = "DRAFT"
        render_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "DRAFT" in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_base_url_passed_through(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_pdf(paper, base_url="http://localhost:8000")
        html_arg = mock_render.call_args[0][0]
        # base_url should be used for static file refs
        assert "localhost:8000" in html_arg


# ===========================================================================
# Tests: render_screen_pdf
# ===========================================================================

class TestRenderScreenPdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 screen"
        paper = _make_simple_paper()
        result = render_screen_pdf(paper)
        assert isinstance(result, bytes)

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_uses_scale_1(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_screen_pdf(paper)
        opts = mock_render.call_args[0][1]
        assert opts.scale == 1

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_not_print_ready(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_screen_pdf(paper)
        opts = mock_render.call_args[0][1]
        assert opts.print_ready is False


# ===========================================================================
# Tests: render_mark_scheme_pdf
# ===========================================================================

class TestRenderMarkSchemePdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 ms"
        paper = _make_simple_paper()
        result = render_mark_scheme_pdf(paper)
        assert isinstance(result, bytes)

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_html_contains_mark_scheme_header(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_mark_scheme_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "Mark Scheme" in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_html_contains_transitional_page(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_mark_scheme_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "transitional" in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_mark_scheme_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "screen.css" not in html_arg


# ===========================================================================
# Tests: render_interleaved_pdf
# ===========================================================================

class TestRenderInterleavedPdf:

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_returns_bytes(self, mock_render):
        mock_render.return_value = b"%PDF-1.4 interleaved"
        paper = _make_simple_paper()
        result = render_interleaved_pdf(paper)
        assert isinstance(result, bytes)

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_html_uses_interleaved_mode(self, mock_render):
        """The HTML passed to Playwright must use the interleaved layout."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_interleaved_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        # No transitional page in interleaved mode
        assert "transitional" not in html_arg

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _make_simple_paper()
        render_interleaved_pdf(paper)
        html_arg = mock_render.call_args[0][0]
        assert "screen.css" not in html_arg
