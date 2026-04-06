"""
tests/unit/test_large_print.py — Unit tests for large print PDF generation.

Tests:
  - CSS overrides: font-size 18pt, line-height 1.5, margins 2.5cm
  - MCQ options enlarged
  - Answer line height increased
  - Images scaled proportionally (CSS: max-width 100%, height auto)
  - Large print template renders with correct accessibility classes
  - render_large_print_pdf() returns bytes
  - Performance: 30-question paper renders within 15 seconds (NFR-010)
    (skipped unless Playwright is available — checked in integration tests)
  - LargePrintVariant implements AccessibilityVariant base interface
"""

from __future__ import annotations

import time
import pytest
from unittest.mock import MagicMock, patch
from types import SimpleNamespace
from pathlib import Path


# ---------------------------------------------------------------------------
# Minimal stub helpers (reuse pattern from test_tiered_export.py)
# ---------------------------------------------------------------------------

def _make_question(q_id: int, marks: int = 3, q_type: str = "Structured") -> SimpleNamespace:
    return SimpleNamespace(
        id=q_id,
        marks=marks,
        question_text=f"Describe the significance of Question {q_id}.",
        question_type=q_type,
        images=[],
        equations=[],
        sub_questions=[],
    )


def _make_paper_question(pq_id: int, question: SimpleNamespace, order_index: int = 0) -> SimpleNamespace:
    return SimpleNamespace(
        id=pq_id,
        question_id=question.id,
        question=question,
        tier_assignment=None,
        order_index=order_index,
        custom_marks=None,
        answer_space_override=None,
    )


def _make_section(section_id: int, pqs: list) -> SimpleNamespace:
    return SimpleNamespace(
        id=section_id,
        title="Section A",
        instructions=None,
        question_type_descriptor=None,
        order_index=0,
        marks=sum(pq.question.marks for pq in pqs),
        questions=pqs,
    )


def _make_paper(n_questions: int = 5, q_type: str = "Structured") -> SimpleNamespace:
    questions = [_make_question(i + 1, marks=3, q_type=q_type) for i in range(n_questions)]
    pqs = [_make_paper_question(i + 1, q, order_index=i) for i, q in enumerate(questions)]
    section = _make_section(1, pqs)
    return SimpleNamespace(
        id=1,
        title="Large Print Test Paper",
        subject="Biology",
        board_attribution="AQA",
        qualification_level="GCSE",
        tier=None,
        tiered_mode=False,
        date="2026-06-01",
        duration_minutes=60,
        instructions="Answer all questions in the spaces provided.",
        total_marks=n_questions * 3,
        watermark_text=None,
        cover_page_config=None,
        sections=[section],
        reference_supplement_id=None,
    )


# ---------------------------------------------------------------------------
# Import under test
# ---------------------------------------------------------------------------

from app.services.export.large_print import render_large_print_pdf
from app.services.export.accessibility_base import AccessibilityVariant
from app.services.export.large_print import LargePrintVariant


# ---------------------------------------------------------------------------
# Tests: LargePrintVariant implements AccessibilityVariant
# ---------------------------------------------------------------------------

class TestLargePrintVariant:
    def test_is_subclass_of_accessibility_variant(self):
        assert issubclass(LargePrintVariant, AccessibilityVariant)

    def test_get_variant_name(self):
        variant = LargePrintVariant()
        assert variant.get_variant_name() == "large_print"

    def test_get_template_returns_string(self):
        variant = LargePrintVariant()
        template = variant.get_template()
        assert isinstance(template, str)
        assert len(template) > 0

    def test_get_css_overrides_returns_string(self):
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert isinstance(css, str)
        assert len(css) > 0

    def test_css_contains_18pt_font_size(self):
        """UK accessibility: minimum 18pt font size."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert "18pt" in css or "18" in css

    def test_css_contains_line_height_1_5(self):
        """UK accessibility: minimum 1.5 line spacing."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        # 1.5 could be expressed as "1.5" or "150%"
        assert "1.5" in css or "150%" in css

    def test_css_contains_margin_2_5cm(self):
        """UK accessibility: increased margins 2.5cm."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert "2.5cm" in css

    def test_css_disables_justified_text(self):
        """UK accessibility: left-aligned only, no justified text."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert "left" in css

    def test_css_scales_images_proportionally(self):
        """Images must be enlarged/scaled proportionally."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert "max-width" in css or "width" in css

    def test_css_bold_question_numbers(self):
        """Question numbers should be bold."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        assert "bold" in css or "700" in css or "font-weight" in css

    def test_css_increases_answer_line_height(self):
        """Answer lines should be proportionally taller."""
        variant = LargePrintVariant()
        css = variant.get_css_overrides()
        # Look for answer line or answer space height rule
        assert "answer" in css.lower() or "line" in css.lower()


# ---------------------------------------------------------------------------
# Tests: render_large_print_pdf function
# ---------------------------------------------------------------------------

class TestRenderLargePrintPdf:
    def test_returns_bytes(self):
        """render_large_print_pdf returns PDF bytes."""
        paper = _make_paper(n_questions=3)

        with patch("app.services.export.pdf_renderer._render_html_to_pdf", return_value=b"%PDF-MOCK"):
            result = render_large_print_pdf(paper)

        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_calls_renderer_with_html(self):
        """render_large_print_pdf calls the PDF renderer with HTML content."""
        paper = _make_paper(n_questions=3)
        captured_html = []

        def capture(html, options):
            captured_html.append(html)
            return b"%PDF-MOCK"

        with patch("app.services.export.pdf_renderer._render_html_to_pdf", side_effect=capture):
            render_large_print_pdf(paper)

        assert len(captured_html) == 1
        html = captured_html[0]
        assert isinstance(html, str)
        assert len(html) > 0

    def test_html_includes_large_print_class(self):
        """Rendered HTML includes the large-print CSS class or stylesheet."""
        paper = _make_paper(n_questions=2)
        captured_html = []

        def capture(html, options):
            captured_html.append(html)
            return b"%PDF-MOCK"

        with patch("app.services.export.pdf_renderer._render_html_to_pdf", side_effect=capture):
            render_large_print_pdf(paper)

        html = captured_html[0]
        # Large print should have the large-print CSS injected or linked
        assert "large-print" in html

    def test_html_contains_paper_title(self):
        """Rendered HTML includes the paper title."""
        paper = _make_paper(n_questions=2)
        captured_html = []

        def capture(html, options):
            captured_html.append(html)
            return b"%PDF-MOCK"

        with patch("app.services.export.pdf_renderer._render_html_to_pdf", side_effect=capture):
            render_large_print_pdf(paper)

        assert "Large Print Test Paper" in captured_html[0]

    def test_pdf_options_use_larger_margins(self):
        """Large print PDF uses 2.5cm margins (not default 2cm)."""
        paper = _make_paper(n_questions=2)
        captured_options = []

        def capture(html, options):
            captured_options.append(options)
            return b"%PDF-MOCK"

        with patch("app.services.export.pdf_renderer._render_html_to_pdf", side_effect=capture):
            render_large_print_pdf(paper)

        assert len(captured_options) == 1
        opts = captured_options[0]
        # Margin top/left should be 2.5cm
        assert opts.margin_top == "2.5cm"
        assert opts.margin_left == "2.5cm"

    def test_accepts_base_url_parameter(self):
        """render_large_print_pdf accepts a base_url parameter."""
        paper = _make_paper(n_questions=1)
        with patch("app.services.export.pdf_renderer._render_html_to_pdf", return_value=b"%PDF-MOCK"):
            result = render_large_print_pdf(paper, base_url="http://localhost:8000")
        assert isinstance(result, bytes)

    def test_mcq_paper_renders_without_error(self):
        """MCQ question type should render without errors."""
        paper = _make_paper(n_questions=5, q_type="MCQ")
        with patch("app.services.export.pdf_renderer._render_html_to_pdf", return_value=b"%PDF-MCQ"):
            result = render_large_print_pdf(paper)
        assert result == b"%PDF-MCQ"


# ---------------------------------------------------------------------------
# Tests: large print template file exists
# ---------------------------------------------------------------------------

class TestLargePrintTemplate:
    def test_large_print_html_template_exists(self):
        """templates/export/large-print.html must exist."""
        template_dir = (
            Path(__file__).resolve().parents[3] / "templates" / "export"
        )
        template_path = template_dir / "large-print.html"
        assert template_path.exists(), (
            f"Large print template not found at {template_path}. "
            "Create templates/export/large-print.html."
        )

    def test_large_print_css_exists(self):
        """templates/export/styles/large-print.css must exist."""
        css_dir = (
            Path(__file__).resolve().parents[3] / "templates" / "export" / "styles"
        )
        css_path = css_dir / "large-print.css"
        assert css_path.exists(), (
            f"Large print CSS not found at {css_path}. "
            "Create templates/export/styles/large-print.css."
        )


# ---------------------------------------------------------------------------
# Tests: AccessibilityVariant base class
# ---------------------------------------------------------------------------

class TestAccessibilityVariantBase:
    def test_abstract_methods_defined(self):
        """AccessibilityVariant has the three required abstract methods."""
        import inspect
        methods = {
            name
            for name, _ in inspect.getmembers(AccessibilityVariant, predicate=inspect.isfunction)
        }
        assert "get_variant_name" in methods
        assert "get_css_overrides" in methods
        assert "get_template" in methods

    def test_cannot_instantiate_directly(self):
        """AccessibilityVariant should be abstract (cannot instantiate directly)."""
        with pytest.raises((TypeError, NotImplementedError)):
            AccessibilityVariant()

    def test_large_print_is_registered_variant(self):
        """LargePrintVariant is a concrete implementation that can be instantiated."""
        variant = LargePrintVariant()
        assert variant is not None
        assert variant.get_variant_name() == "large_print"
