"""
tests/unit/test_preview_renderer.py — Tests for the preview renderer service.

TDD: these tests are written BEFORE the implementation in
     app/services/export/preview_renderer.py.

The preview renderer generates HTML from a PaperBuild object using Jinja2
templates (templates/export/paper.html). The HTML IS the preview — identical
to what Playwright prints to PDF.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Lightweight stubs matching the shape of ORM models (no DB needed)
# ---------------------------------------------------------------------------

@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "What is the capital of France?"
    rendered_stem: str = "<p>What is the capital of France?</p>"
    question_type: str = "MCQ"
    options: list[dict] = field(default_factory=lambda: [
        {"letter": "A", "text": "London"},
        {"letter": "B", "text": "Paris"},
        {"letter": "C", "text": "Berlin"},
        {"letter": "D", "text": "Madrid"},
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
    custom_marks: Optional[int] = None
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
    title: str = "Test Exam Paper"
    subject: str = "Mathematics"
    board_attribution: Optional[str] = "Practice"
    qualification_level: Optional[str] = "GCSE"
    tier: Optional[str] = "Higher"
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-10"
    duration_minutes: Optional[int] = 90
    instructions: Optional[str] = "Answer all questions."
    total_marks: int = 4
    status: str = "Draft"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_simple_paper() -> StubPaperBuild:
    """Return a PaperBuild with one section and one MCQ question."""
    q = StubQuestion(id=10, question_type="MCQ")
    pq = StubPaperQuestion(id=100, question_id=10, question=q, custom_marks=1)
    section = StubPaperSection(id=1, title="Section A", questions=[pq], marks=1)
    paper = StubPaperBuild(id=1, sections=[section], total_marks=1)
    return paper


def _make_structured_paper() -> StubPaperBuild:
    """Return a paper with a structured question (sub-parts)."""
    q = StubQuestion(
        id=20,
        question_type="Structured",
        rendered_stem="<p>Explain Newton's first law.</p>",
        sub_parts=[
            {"label": "a", "text": "Define inertia.", "marks": 2},
            {"label": "b", "text": "Give an example.", "marks": 2},
        ],
    )
    pq = StubPaperQuestion(id=200, question=q, custom_marks=4)
    section = StubPaperSection(id=2, title="Section B", questions=[pq], marks=4)
    paper = StubPaperBuild(
        id=2, title="Physics Paper", subject="Physics",
        sections=[section], total_marks=4
    )
    return paper


def _make_equation_paper() -> StubPaperBuild:
    """Return a paper whose question stem contains KaTeX markup."""
    q = StubQuestion(
        id=30,
        question_type="Calculation",
        rendered_stem="<p>Solve: <span class='katex'>x^2 + 2x + 1 = 0</span></p>",
    )
    pq = StubPaperQuestion(id=300, question=q, custom_marks=3)
    section = StubPaperSection(id=3, title="Section A", questions=[pq], marks=3)
    paper = StubPaperBuild(id=3, sections=[section], total_marks=3)
    return paper


def _make_multi_section_paper() -> StubPaperBuild:
    """Return a paper with two sections and multiple questions."""
    q1 = StubQuestion(id=41, question_type="MCQ", rendered_stem="<p>Q1</p>")
    q2 = StubQuestion(id=42, question_type="MCQ", rendered_stem="<p>Q2</p>")
    q3 = StubQuestion(
        id=43, question_type="ExtendedWriting",
        rendered_stem="<p>Discuss the causes.</p>"
    )
    pq1 = StubPaperQuestion(id=401, question=q1, custom_marks=1)
    pq2 = StubPaperQuestion(id=402, question=q2, custom_marks=1)
    pq3 = StubPaperQuestion(id=403, question=q3, custom_marks=8)
    s1 = StubPaperSection(id=4, title="Section A", questions=[pq1, pq2], marks=2)
    s2 = StubPaperSection(id=5, title="Section B", questions=[pq3], marks=8)
    paper = StubPaperBuild(id=4, sections=[s1, s2], total_marks=10)
    return paper


# ---------------------------------------------------------------------------
# Import the service under test
# ---------------------------------------------------------------------------

from app.services.export.preview_renderer import (  # noqa: E402
    ExtraSpacePage,
    PreviewRenderOptions,
    compute_extra_space_pages,
    render_mark_scheme_html,
    render_paper_html,
)


# ===========================================================================
# Tests: render_paper_html
# ===========================================================================

class TestRenderPaperHtml:

    def test_returns_html_string(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert isinstance(html, str)
        assert len(html) > 100

    def test_contains_doctype(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "<!DOCTYPE html>" in html.lower() or "<!doctype html>" in html.lower()

    def test_contains_paper_title(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert paper.title in html

    def test_contains_section_header(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "Section A" in html

    def test_contains_question_marks(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        # effective_marks = 1
        assert "1" in html

    def test_contains_question_stem(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "What is the capital of France?" in html

    def test_mcq_options_rendered(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "London" in html
        assert "Paris" in html
        assert "Berlin" in html

    def test_mcq_option_letters_rendered(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "A." in html or ">A<" in html

    def test_cover_page_present(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "cover-page" in html

    def test_cover_page_shows_total_marks(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert str(paper.total_marks) in html

    def test_cover_page_shows_duration(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "90" in html  # duration_minutes

    def test_structured_subparts_rendered(self):
        paper = _make_structured_paper()
        html = render_paper_html(paper)
        assert "Define inertia" in html
        assert "Give an example" in html

    def test_structured_subpart_labels_rendered(self):
        paper = _make_structured_paper()
        html = render_paper_html(paper)
        assert "(a)" in html or ">a<" in html

    def test_equation_markup_preserved(self):
        paper = _make_equation_paper()
        html = render_paper_html(paper)
        # The katex span must appear in the output unchanged
        assert "katex" in html
        assert "x^2 + 2x + 1 = 0" in html

    def test_multi_section_numbered_sequentially(self):
        """Question numbers must be sequential across sections."""
        paper = _make_multi_section_paper()
        html = render_paper_html(paper)
        # Should have questions numbered 1, 2, 3
        assert "1." in html
        assert "2." in html
        assert "3." in html

    def test_two_sections_both_rendered(self):
        paper = _make_multi_section_paper()
        html = render_paper_html(paper)
        assert "Section A" in html
        assert "Section B" in html

    def test_screen_mode_includes_screen_css(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=True))
        assert "screen.css" in html

    def test_non_screen_mode_excludes_screen_css(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        assert "screen.css" not in html

    def test_watermark_rendered_when_set(self):
        paper = _make_simple_paper()
        paper.watermark_text = "DRAFT"
        html = render_paper_html(paper)
        assert "DRAFT" in html
        assert "watermark" in html

    def test_no_watermark_when_not_set(self):
        paper = _make_simple_paper()
        paper.watermark_text = None
        html = render_paper_html(paper)
        assert "watermark" not in html or 'class="watermark"' not in html

    def test_paper_wrapper_present(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "paper-wrapper" in html

    def test_image_url_embedded_when_question_has_image(self):
        paper = _make_simple_paper()
        q = paper.sections[0].questions[0].question
        q.images = [{"id": 99, "alt_text": "Diagram", "caption": None}]
        html = render_paper_html(paper)
        assert "/api/images/questions/10/99" in html

    def test_include_ms_false_no_mark_scheme(self):
        paper = _make_simple_paper()
        html = render_paper_html(
            paper, options=PreviewRenderOptions(include_ms=False)
        )
        assert "mark-scheme-header" not in html
        assert "transitional-page" not in html

    def test_include_ms_true_renders_transitional_page(self):
        paper = _make_simple_paper()
        q = paper.sections[0].questions[0].question
        q.mark_scheme = MagicMock(
            levels=None,
            points=[{"text": "Paris", "marks": 1}],
            text=None,
            examiner_notes=None
        )
        html = render_paper_html(
            paper, options=PreviewRenderOptions(include_ms=True)
        )
        assert "transitional" in html
        assert "mark scheme" in html.lower()

    def test_includes_print_css(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "print.css" in html

    def test_candidate_box_rendered_by_default(self):
        paper = _make_simple_paper()
        html = render_paper_html(paper)
        assert "candidate-box" in html

    def test_instructions_rendered_when_set(self):
        paper = _make_simple_paper()
        paper.instructions = "Answer all questions in this section."
        html = render_paper_html(paper)
        assert "Answer all questions in this section." in html

    def test_cover_page_config_institution_name_rendered(self):
        paper = _make_simple_paper()
        paper.cover_page_config = {"institution_name": "St. Mary's High School"}
        html = render_paper_html(paper)
        assert "St. Mary&#39;s High School" in html or "St. Mary's High School" in html

    def test_interleaved_false_no_interleaved_ms(self):
        paper = _make_simple_paper()
        html = render_paper_html(
            paper, options=PreviewRenderOptions(interleaved=False)
        )
        assert "interleaved-ms-page" not in html

    def test_base_url_used_in_image_src(self):
        paper = _make_simple_paper()
        q = paper.sections[0].questions[0].question
        q.images = [{"id": 5, "alt_text": "Chart", "caption": None}]
        html = render_paper_html(
            paper,
            options=PreviewRenderOptions(base_url="http://localhost:8000")
        )
        assert "http://localhost:8000/api/images/questions/10/5" in html

    def test_calculation_question_renders_grid(self):
        paper = _make_equation_paper()  # question_type = Calculation
        html = render_paper_html(paper)
        assert "answer-grid" in html

    def test_extended_writing_renders_many_lines(self):
        """ExtendedWriting with 8+ marks should produce full-page space."""
        paper = _make_multi_section_paper()  # has ExtendedWriting 8 marks
        html = render_paper_html(paper)
        # Should have many answer-line divs
        assert html.count("answer-line") >= 8

    def test_empty_sections_render_without_error(self):
        """A paper with a section that has no questions should not crash."""
        paper = StubPaperBuild(
            id=99,
            sections=[StubPaperSection(id=99, title="Section A", questions=[])],
        )
        html = render_paper_html(paper)
        assert "Section A" in html


# ===========================================================================
# Tests: compute_extra_space_pages
# ===========================================================================

class TestComputeExtraSpacePages:

    def test_returns_list(self):
        paper = _make_simple_paper()
        result = compute_extra_space_pages(paper)
        assert isinstance(result, list)

    def test_mcq_produces_no_extra_space(self):
        """MCQ questions do not generate extra working space pages."""
        paper = _make_simple_paper()  # MCQ only
        result = compute_extra_space_pages(paper)
        # MCQ has no answer space; extra working pages are for heavy-mark questions
        # MCQ with 1 mark: should not produce extra space page
        assert len(result) == 0

    def test_high_mark_question_produces_extra_space(self):
        """A question with >= 8 marks should produce an extra space page."""
        paper = _make_multi_section_paper()  # 8-mark ExtendedWriting
        result = compute_extra_space_pages(paper)
        q_numbers = [esp.question_number for esp in result]
        # Question 3 is the 8-mark extended writing (in section B)
        assert 3 in q_numbers

    def test_extra_space_page_has_question_number(self):
        paper = _make_multi_section_paper()
        result = compute_extra_space_pages(paper)
        for esp in result:
            assert isinstance(esp, ExtraSpacePage)
            assert esp.question_number > 0

    def test_extra_space_line_count_proportional_to_marks(self):
        """Higher-mark questions get proportionally more extra lines."""
        # 8-mark question should get more lines than 4-mark question
        paper = _make_multi_section_paper()
        result = compute_extra_space_pages(paper)
        high_mark_pages = [e for e in result if e.question_number == 3]
        if high_mark_pages:
            assert high_mark_pages[0].line_count >= 20

    def test_calculation_question_gets_extra_space(self):
        """Calculation questions always get extra working area."""
        paper = _make_equation_paper()  # Calculation, 3 marks
        result = compute_extra_space_pages(paper)
        assert len(result) >= 1


# ===========================================================================
# Tests: render_mark_scheme_html
# ===========================================================================

class TestRenderMarkSchemeHtml:

    def _make_paper_with_ms(self):
        ms = MagicMock()
        ms.levels = None
        ms.points = [{"text": "Paris (accept: City of Light)", "marks": 1}]
        ms.text = None
        ms.examiner_notes = None

        q = StubQuestion(id=50, question_type="MCQ", mark_scheme=ms)
        pq = StubPaperQuestion(id=500, question=q, custom_marks=1)
        section = StubPaperSection(id=10, title="Section A", questions=[pq], marks=1)
        paper = StubPaperBuild(id=10, sections=[section], total_marks=1)
        return paper

    def test_returns_html_string(self):
        paper = self._make_paper_with_ms()
        html = render_mark_scheme_html(paper)
        assert isinstance(html, str)
        assert len(html) > 100

    def test_contains_mark_scheme_header(self):
        paper = self._make_paper_with_ms()
        html = render_mark_scheme_html(paper)
        assert "Mark Scheme" in html

    def test_contains_transitional_text(self):
        paper = self._make_paper_with_ms()
        html = render_mark_scheme_html(paper)
        assert "The next page contains the mark scheme" in html

    def test_mark_scheme_point_rendered(self):
        paper = self._make_paper_with_ms()
        html = render_mark_scheme_html(paper)
        assert "Paris" in html

    def test_level_based_ms_renders_table(self):
        ms = MagicMock()
        ms.levels = [
            {"level": 3, "marks": "7-8", "descriptor": "Excellent"},
            {"level": 2, "marks": "4-6", "descriptor": "Good"},
        ]
        ms.points = None
        ms.text = None
        ms.ao_annotations = None
        ms.examiner_notes = None

        q = StubQuestion(id=60, question_type="ExtendedWriting", mark_scheme=ms)
        pq = StubPaperQuestion(id=600, question=q, custom_marks=8)
        section = StubPaperSection(id=11, title="Section B", questions=[pq], marks=8)
        paper = StubPaperBuild(id=11, sections=[section], total_marks=8)
        html = render_mark_scheme_html(paper)
        assert "mark-scheme-level-table" in html
        assert "Excellent" in html

    def test_teacher_only_note_rendered(self):
        paper = self._make_paper_with_ms()
        html = render_mark_scheme_html(paper)
        assert "teacher use only" in html.lower() or "not for distribution" in html.lower()

    def test_extra_space_pages_in_ms_html(self):
        """Extra space pages should appear in the mark scheme document too."""
        ms = MagicMock()
        ms.levels = None
        ms.points = [{"text": "See mark scheme.", "marks": 8}]
        ms.text = None
        ms.examiner_notes = None

        q = StubQuestion(id=70, question_type="ExtendedWriting", mark_scheme=ms)
        pq = StubPaperQuestion(id=700, question=q, custom_marks=8)
        section = StubPaperSection(id=12, title="Section A", questions=[pq], marks=8)
        paper = StubPaperBuild(id=12, sections=[section], total_marks=8)
        html = render_mark_scheme_html(paper)
        assert "extra-space" in html


# ===========================================================================
# Tests: PreviewRenderOptions
# ===========================================================================

class TestPreviewRenderOptions:

    def test_defaults(self):
        opts = PreviewRenderOptions()
        assert opts.screen_mode is True
        assert opts.include_ms is False
        assert opts.interleaved is False
        assert opts.katex_cdn is True
        assert opts.base_url == ""

    def test_custom_options(self):
        opts = PreviewRenderOptions(
            screen_mode=False,
            include_ms=True,
            interleaved=True,
            katex_cdn=False,
            base_url="http://localhost:8000",
        )
        assert opts.screen_mode is False
        assert opts.include_ms is True
        assert opts.katex_cdn is False
        assert opts.base_url == "http://localhost:8000"
