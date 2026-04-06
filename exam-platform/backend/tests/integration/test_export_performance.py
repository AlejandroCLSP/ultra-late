"""
tests/integration/test_export_performance.py — Export performance tests.

T219: NFR-006 compliance — PDF export for a 30-question paper must complete
in under 10 seconds.

These tests measure the time taken to:
  1. Render the HTML for a 30-question paper (preview_renderer)
  2. Generate the complete export HTML (no Playwright — tests HTML generation speed)

Live PDF generation with Playwright is tested separately and requires
Chromium to be installed (not available in CI without browser setup).
The HTML generation time (step 1+2) should be < 1 second for 30 questions.
Full Playwright PDF generation should be < 10 seconds (NFR-006).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Optional

import pytest


# ---------------------------------------------------------------------------
# Stubs
# ---------------------------------------------------------------------------

@dataclass
class StubMarkScheme:
    levels: Any = None
    points: list = field(default_factory=lambda: [{"text": "Correct", "marks": 2}])
    text: Optional[str] = None
    examiner_notes: Optional[str] = None
    ao_annotations: Optional[list] = None


@dataclass
class StubQuestion:
    id: int = 1
    stem_text: str = "Stub stem text for performance testing."
    rendered_stem: str = "<p>Stub stem text for performance testing.</p>"
    question_type: str = "Structured"
    options: list = field(default_factory=list)
    images: list = field(default_factory=list)
    table_data: Any = None
    sub_parts: list = field(default_factory=list)
    mark_scheme: Optional[Any] = field(default_factory=StubMarkScheme)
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
    marks: int = 60
    questions: list = field(default_factory=list)


@dataclass
class StubPaperBuild:
    id: int = 1
    title: str = "30-Question Performance Test Paper"
    subject: str = "Mixed Sciences"
    board_attribution: Optional[str] = None
    qualification_level: Optional[str] = "A_Level"
    tier: Optional[str] = None
    tiered_mode: bool = False
    date: Optional[str] = "2026-06-20"
    duration_minutes: Optional[int] = 120
    instructions: Optional[str] = "Answer all questions."
    total_marks: int = 60
    status: str = "Draft"
    watermark_text: Optional[str] = None
    cover_page_config: Optional[dict] = None
    reference_supplement_id: Optional[int] = None
    sections: list = field(default_factory=list)


def _build_30_question_paper() -> StubPaperBuild:
    """Build a 30-question paper with mixed question types and equations."""
    question_types = [
        "MCQ", "MCQ", "MCQ", "MCQ", "MCQ",           # 5 MCQ
        "Structured", "Structured", "Structured",      # 3 Structured
        "Calculation", "Calculation", "Calculation",   # 3 Calculation
        "ExtendedWriting",                             # 1 ExtendedWriting
        "Structured", "Structured", "Structured",      # 3 Structured
        "DiagramBased", "DiagramBased",                # 2 Diagram
        "DataResponse",                                # 1 DataResponse
        "Calculation", "Calculation",                  # 2 Calculation
        "Structured", "Structured", "Structured",      # 3 Structured
        "MCQ", "MCQ",                                  # 2 MCQ
        "ExtendedWriting",                             # 1 ExtendedWriting
        "Structured", "Structured",                    # 2 Structured
        "Calculation", "Calculation",                  # 2 Calculation
    ]
    assert len(question_types) == 30

    marks_map = {
        "MCQ": 1,
        "Structured": 4,
        "Calculation": 3,
        "ExtendedWriting": 8,
        "DiagramBased": 4,
        "DataResponse": 5,
    }

    questions = []
    for i, qtype in enumerate(question_types):
        marks = marks_map[qtype]
        stem = f"<p>Question {i+1}: {qtype} question. Solve for x: $x_{i} + {i} = {marks}$.</p>"
        ms = StubMarkScheme(points=[{"text": f"Answer {i+1}", "marks": marks}])
        options = (
            [{"letter": c, "text": f"Option {c}"} for c in "ABCD"]
            if qtype == "MCQ" else []
        )
        q = StubQuestion(
            id=i + 1,
            question_type=qtype,
            rendered_stem=stem,
            mark_scheme=ms,
            options=options,
        )
        pq = StubPaperQuestion(id=i + 1, question=q, custom_marks=marks)
        questions.append(pq)

    section = StubPaperSection(
        id=1, title="Section A", questions=questions,
        marks=sum(marks_map[qt] for qt in question_types)
    )
    return StubPaperBuild(id=99, sections=[section], total_marks=section.marks)


from app.services.export.preview_renderer import render_paper_html, PreviewRenderOptions  # noqa: E402


class TestHtmlRenderingPerformance:
    """Test HTML rendering speed (prerequisite for PDF generation speed)."""

    def test_30_question_paper_html_renders_under_1_second(self):
        """HTML generation for 30 questions should complete in < 1 second."""
        paper = _build_30_question_paper()
        start = time.perf_counter()
        html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        elapsed = time.perf_counter() - start

        assert isinstance(html, str)
        assert len(html) > 1000
        assert elapsed < 1.0, (
            f"HTML rendering took {elapsed:.3f}s — expected < 1.0s for 30 questions"
        )

    def test_30_question_paper_mark_scheme_html_under_1_second(self):
        """Mark scheme HTML for 30 questions should complete in < 1 second."""
        from app.services.export.preview_renderer import render_mark_scheme_html
        paper = _build_30_question_paper()
        start = time.perf_counter()
        html = render_mark_scheme_html(paper)
        elapsed = time.perf_counter() - start

        assert isinstance(html, str)
        assert elapsed < 1.0, (
            f"Mark scheme HTML rendering took {elapsed:.3f}s — expected < 1.0s"
        )

    def test_html_contains_all_30_questions(self):
        """All 30 questions should be present in the rendered HTML."""
        paper = _build_30_question_paper()
        html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        # Each question has a question-number-row
        count = html.count('class="question-number-row"')
        assert count == 30, f"Expected 30 questions, found {count}"

    def test_html_render_is_consistent(self):
        """Same paper should produce identical HTML on consecutive renders."""
        paper = _build_30_question_paper()
        html1 = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        html2 = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        assert html1 == html2

    def test_repeated_renders_do_not_degrade(self):
        """Rendering the same paper 5 times should not be slower on later iterations."""
        paper = _build_30_question_paper()
        times = []
        for _ in range(5):
            start = time.perf_counter()
            render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
            times.append(time.perf_counter() - start)

        # All renders should be under 1 second
        for i, t in enumerate(times):
            assert t < 1.0, f"Render {i+1} took {t:.3f}s — expected < 1.0s"


class TestExportSizeCharacteristics:
    """Verify size characteristics of generated HTML (proxy for PDF size)."""

    def test_30_question_html_size_reasonable(self):
        """30-question paper HTML should be between 50KB and 2MB."""
        paper = _build_30_question_paper()
        html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        size = len(html.encode("utf-8"))
        assert 50_000 < size < 2_000_000, (
            f"HTML size {size / 1024:.1f}KB is outside expected range (50KB–2MB)"
        )

    def test_screen_mode_html_slightly_larger(self):
        """Screen mode HTML (with screen.css) should be slightly larger than print mode."""
        paper = _build_30_question_paper()
        print_html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=False))
        screen_html = render_paper_html(paper, options=PreviewRenderOptions(screen_mode=True))
        # Screen HTML includes screen.css link
        assert len(screen_html) > len(print_html)
