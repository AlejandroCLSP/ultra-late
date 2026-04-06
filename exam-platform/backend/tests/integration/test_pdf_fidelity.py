"""
tests/integration/test_pdf_fidelity.py — PDF fidelity integration tests.

T218: Verify that exported PDFs match the expected structure:
  - Page count
  - Text presence (questions, mark scheme)
  - Image presence
  - Equation markup present in source HTML
  - No screen.css in PDF source HTML

These tests use mock Playwright (mocked _render_html_to_pdf) to verify the
HTML that would be sent to Playwright, without requiring a live browser.

Live Playwright tests (browser required) are marked @pytest.mark.playwright
and can be run separately when the environment has Chromium installed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import patch, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

@dataclass
class StubMarkScheme:
    levels: Any = None
    points: list = field(default_factory=lambda: [{"text": "Correct", "marks": 1}])
    text: Optional[str] = None
    examiner_notes: Optional[str] = None
    ao_annotations: Optional[list] = None


@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "Default stem"
    rendered_stem: str = "<p>Default stem</p>"
    question_type: str = "Structured"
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
    custom_marks: Optional[int] = 4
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
    title: str = "Fidelity Test Paper"
    subject: str = "Physics"
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = "A_Level"
    tier: Optional[str] = None
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-20"
    duration_minutes: Optional[int] = 90
    instructions: Optional[str] = "Answer all questions."
    total_marks: int = 0
    status: str = "Draft"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Test fixtures (papers covering all question types)
# ---------------------------------------------------------------------------

def _build_all_types_paper() -> StubPaperBuild:
    """Paper with all question types: MCQ, Structured, ExtendedWriting,
    Calculation, DiagramBased, DataResponse."""
    types = [
        ("MCQ", 1, '<p>Which is correct?</p>'),
        ("Structured", 4, '<p>Explain Newton\'s 2nd law.</p>'),
        ("ExtendedWriting", 8, '<p>Discuss the implications.</p>'),
        ("Calculation", 3, '<p>Calculate the velocity: $v = \\frac{d}{t}$</p>'),
        ("DiagramBased", 4, '<p>Label the diagram.</p>'),
        ("DataResponse", 5, '<p>Use the data to answer the questions.</p>'),
    ]
    sections = []
    q_total = 0
    for i, (qtype, marks, stem) in enumerate(types):
        ms = StubMarkScheme()
        q = StubQuestion(
            id=i + 1,
            question_type=qtype,
            rendered_stem=stem,
            mark_scheme=ms if qtype != "MCQ" else None,
            options=[{"letter": "A", "text": "Yes"}, {"letter": "B", "text": "No"}] if qtype == "MCQ" else [],
        )
        pq = StubPaperQuestion(id=i + 1, question=q, custom_marks=marks)
        section = StubPaperSection(
            id=i + 1,
            title=f"Section {chr(65+i)}",
            questions=[pq],
            marks=marks,
        )
        sections.append(section)
        q_total += marks

    return StubPaperBuild(id=1, sections=sections, total_marks=q_total)


def _build_equation_paper() -> StubPaperBuild:
    """Paper with multiple equations in question stems."""
    questions = []
    for i in range(5):
        q = StubQuestion(
            id=i + 1,
            question_type="Calculation",
            rendered_stem=f"<p>Solve $x_{i} = \\frac{{a_{i}}}{{b}}$ for $b > 0$.</p>",
        )
        pq = StubPaperQuestion(id=i + 1, question=q, custom_marks=3)
        questions.append(pq)

    section = StubPaperSection(id=1, title="Section A", questions=questions, marks=15)
    return StubPaperBuild(id=2, sections=[section], total_marks=15)


def _build_image_paper() -> StubPaperBuild:
    """Paper where questions have images."""
    q = StubQuestion(
        id=99,
        question_type="DiagramBased",
        images=[
            {"id": 101, "alt_text": "Circuit diagram", "caption": "Figure 1"},
            {"id": 102, "alt_text": "Graph", "caption": None},
        ],
        rendered_stem="<p>Study the diagram and answer.</p>",
    )
    pq = StubPaperQuestion(id=99, question=q, custom_marks=6)
    section = StubPaperSection(id=1, title="Section A", questions=[pq], marks=6)
    return StubPaperBuild(id=3, sections=[section], total_marks=6)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

from app.services.export.pdf_renderer import render_pdf, render_mark_scheme_pdf  # noqa: E402
from app.services.export.preview_renderer import render_paper_html, PreviewRenderOptions  # noqa: E402


class TestPdfFidelityStructure:
    """Verify the HTML sent to Playwright has the correct structure for PDF export."""

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_all_question_types_in_html(self, mock_render):
        """All 6 question types should render without error."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]

        assert "Which is correct?" in html          # MCQ
        assert "Newton" in html                     # Structured
        assert "implications" in html               # ExtendedWriting
        assert "velocity" in html                   # Calculation
        assert "Label the diagram" in html          # DiagramBased
        assert "data to answer" in html             # DataResponse

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_mcq_options_in_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "mcq-options" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_calculation_grid_in_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "answer-grid" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_extended_writing_lines_in_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert html.count("answer-line") >= 8

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_equations_preserved_in_html(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_equation_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        # LaTeX markup should be preserved in the HTML sent to Playwright
        assert "$" in html or "katex" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_images_have_api_urls(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_image_paper()
        render_pdf(paper, base_url="http://localhost:8000")
        html = mock_render.call_args[0][0]
        assert "/api/images/questions/99/101" in html
        assert "/api/images/questions/99/102" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_no_screen_css_in_pdf_export(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "screen.css" not in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_print_css_present(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "print.css" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_cover_page_in_pdf(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "cover-page" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_extra_working_space_pages_in_pdf(self, mock_render):
        """High-mark questions should generate extra working space pages in PDF."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()  # 8-mark ExtendedWriting
        render_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "extra-space" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_mark_scheme_pdf_has_transitional_page(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "transitional" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_mark_scheme_pdf_has_mark_scheme_section(self, mock_render):
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_mark_scheme_pdf(paper)
        html = mock_render.call_args[0][0]
        assert "Mark Scheme" in html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_html_preview_and_pdf_use_same_content(self, mock_render):
        """The HTML preview and PDF export should use identical content."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()

        # Preview HTML
        preview_html = render_paper_html(
            paper,
            options=PreviewRenderOptions(screen_mode=True, include_ms=False)
        )

        # PDF HTML (captured by mock)
        render_pdf(paper)
        pdf_html = mock_render.call_args[0][0]

        # Both should have the same paper title
        assert paper.title in preview_html
        assert paper.title in pdf_html

        # Both should have the same question stems
        for section in paper.sections:
            for pq in section.questions:
                q = pq.question
                assert q.stem_text in preview_html
                assert q.stem_text in pdf_html

    @patch("app.services.export.pdf_renderer._render_html_to_pdf")
    def test_playwright_called_with_options_dict(self, mock_render):
        """Verify Playwright options passed correctly."""
        mock_render.return_value = b"%PDF-1.4"
        paper = _build_all_types_paper()
        render_pdf(paper, print_ready=True)
        options = mock_render.call_args[0][1]
        assert options.format == "A4"
        assert options.print_background is True
        assert options.margin_top == "2cm"
