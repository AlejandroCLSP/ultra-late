"""
tests/integration/test_large_print_performance.py — Large print performance test.

NFR-010: Large print PDF for a 30-question paper must complete within 15 seconds.

This test is skipped if Playwright is not available (CI without browser support).
When Playwright is available, it runs the full PDF generation pipeline and asserts
the wall-clock time is within the 15-second budget.
"""

from __future__ import annotations

import time
import pytest
from types import SimpleNamespace
from unittest.mock import patch


# ---------------------------------------------------------------------------
# Playwright availability check
# ---------------------------------------------------------------------------

def _playwright_available() -> bool:
    """Return True if Playwright and Chromium are available."""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            browser.close()
        return True
    except Exception:
        return False


PLAYWRIGHT_AVAILABLE = _playwright_available()


# ---------------------------------------------------------------------------
# Stub helpers
# ---------------------------------------------------------------------------

def _make_question(q_id: int, marks: int = 4) -> SimpleNamespace:
    return SimpleNamespace(
        id=q_id,
        marks=marks,
        question_text=(
            f"Question {q_id}: Explain the significance of the following passage "
            f"and discuss its implications for the field of study. "
            f"Use examples from your own knowledge to support your answer."
        ),
        question_type="Structured",
        images=[],
        equations=[],
        sub_questions=[],
        mcq_options=None,
    )


def _make_paper(n_questions: int = 30) -> SimpleNamespace:
    questions = [_make_question(i + 1, marks=4) for i in range(n_questions)]
    pqs = [
        SimpleNamespace(
            id=i + 1,
            question_id=q.id,
            question=q,
            tier_assignment=None,
            order_index=i,
            custom_marks=None,
            answer_space_override=None,
        )
        for i, q in enumerate(questions)
    ]
    section = SimpleNamespace(
        id=1,
        title="Section A",
        instructions=None,
        question_type_descriptor=None,
        order_index=0,
        marks=sum(q.marks for q in questions),
        questions=pqs,
    )
    return SimpleNamespace(
        id=1,
        title="Performance Test Paper (30 Questions)",
        subject="English Literature",
        board_attribution="AQA",
        qualification_level="A_Level",
        tier=None,
        tiered_mode=False,
        date="2026-06-15",
        duration_minutes=120,
        instructions="Answer all questions in the spaces provided.",
        total_marks=n_questions * 4,
        watermark_text=None,
        cover_page_config=None,
        sections=[section],
        reference_supplement_id=None,
    )


# ---------------------------------------------------------------------------
# Performance test
# ---------------------------------------------------------------------------

@pytest.mark.skipif(
    not PLAYWRIGHT_AVAILABLE,
    reason="Playwright/Chromium not available — skipping large print performance test",
)
def test_large_print_30_questions_within_15_seconds():
    """NFR-010: Large print PDF for 30-question paper must complete within 15 seconds.

    This test exercises the full Playwright rendering pipeline with a
    representative 30-question paper to validate the performance budget.
    """
    from app.services.export.large_print import render_large_print_pdf

    paper = _make_paper(n_questions=30)

    start = time.monotonic()
    pdf_bytes = render_large_print_pdf(paper)
    elapsed = time.monotonic() - start

    assert isinstance(pdf_bytes, bytes), "render_large_print_pdf must return bytes"
    assert len(pdf_bytes) > 0, "PDF must not be empty"
    assert elapsed < 15.0, (
        f"Large print PDF for 30 questions took {elapsed:.2f}s (> 15s limit). "
        f"NFR-010 performance gate failed."
    )


# ---------------------------------------------------------------------------
# Mocked performance test (always runs — validates pipeline structure)
# ---------------------------------------------------------------------------

def test_large_print_pipeline_structure_with_mock():
    """Validate that the large print pipeline renders HTML and calls the PDF renderer.

    This test runs with a mocked PDF renderer to validate pipeline structure
    without requiring Playwright. It checks:
    - HTML is rendered from the large-print.html template
    - PDF renderer is called with the correct (enlarged) options
    - 30-question paper HTML contains all question texts
    """
    from app.services.export.large_print import render_large_print_pdf
    from app.services.export.pdf_renderer import PdfExportOptions

    paper = _make_paper(n_questions=30)
    captured_html = []
    captured_options = []

    def mock_render(html: str, options: PdfExportOptions) -> bytes:
        captured_html.append(html)
        captured_options.append(options)
        return b"%PDF-MOCK-PERFORMANCE"

    with patch("app.services.export.pdf_renderer._render_html_to_pdf", side_effect=mock_render):
        result = render_large_print_pdf(paper)

    assert result == b"%PDF-MOCK-PERFORMANCE"
    assert len(captured_html) == 1
    assert len(captured_options) == 1

    # Verify HTML contains content
    html = captured_html[0]
    assert "Performance Test Paper" in html
    assert "large-print" in html

    # Verify 30 questions are rendered (check a selection)
    for qnum in [1, 10, 20, 30]:
        assert f"Question {qnum}" in html, (
            f"Question {qnum} text not found in large print HTML"
        )

    # Verify PDF options use enlarged margins
    opts = captured_options[0]
    assert opts.margin_top == "2.5cm"
    assert opts.margin_left == "2.5cm"
    assert opts.margin_right == "2.5cm"


def test_large_print_timing_with_mock_under_budget():
    """Validate that non-Playwright portions of the pipeline are fast.

    With a mocked PDF renderer (removing the Playwright bottleneck),
    the HTML rendering itself should be well within milliseconds for 30 questions.
    This tests that the Python rendering code does not introduce its own bottleneck.
    """
    from app.services.export.large_print import render_large_print_pdf

    paper = _make_paper(n_questions=30)

    with patch("app.services.export.pdf_renderer._render_html_to_pdf", return_value=b"%PDF-MOCK"):
        start = time.monotonic()
        render_large_print_pdf(paper)
        elapsed = time.monotonic() - start

    # Python HTML rendering (without Playwright) should be < 1 second
    assert elapsed < 1.0, (
        f"HTML rendering (without Playwright) took {elapsed:.3f}s (> 1s). "
        f"Possible bottleneck in Jinja2 template rendering."
    )
