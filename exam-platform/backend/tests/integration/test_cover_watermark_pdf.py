"""
tests/integration/test_cover_watermark_pdf.py — Integration tests for cover page
and watermark in the full HTML/PDF render pipeline.

These tests use the real Jinja2 rendering pipeline (preview_renderer.py) with
duck-typed paper stubs.  They do NOT launch Playwright (no PDF bytes generated)
— they verify the rendered HTML contains the correct elements.

Tests:
  - Cover page fields appear in rendered paper HTML
  - Watermark CSS is injected for Draft papers
  - Watermark suppressed for Final papers with NONE option
  - Header branding injected when configured
  - Footer branding injected when configured
  - Draft auto-watermark flows through the pipeline
  - Custom watermark text appears in rendered HTML
  - MOCK EXAM watermark appears in rendered HTML
  - Candidate box toggles respected in pipeline render
  - Institution name injected into header when branding configured
"""

from __future__ import annotations

import types
from typing import Any


# ---------------------------------------------------------------------------
# Stubs for PaperBuild, PaperSection, PaperQuestion, Question
# ---------------------------------------------------------------------------

def _make_question(qid: int = 1, marks: int = 4, qtype: str = "Structured") -> Any:
    ms = types.SimpleNamespace(
        levels=None,
        points=[{"text": "Correct answer", "marks": marks}],
        text=None,
        examiner_notes=None,
        ao_annotations=None,
    )
    return types.SimpleNamespace(
        id=qid,
        question_type=qtype,
        stem_text="Describe the process of photosynthesis.",
        rendered_stem="<p>Describe the process of photosynthesis.</p>",
        images=None,
        table_data=None,
        options=None,
        sub_parts=None,
        group_id=None,
        mark_scheme=ms,
        question_group_id=None,
    )


def _make_paper_question(qid: int = 1, marks: int = 4, qtype: str = "Structured") -> Any:
    q = _make_question(qid, marks, qtype)
    return types.SimpleNamespace(
        id=qid,
        question_id=qid,
        question=q,
        order_index=0,
        effective_marks=marks,
        custom_marks=None,
        tier_assignment=None,
        answer_space_override=None,
    )


def _make_section(section_id: int = 1, questions: list | None = None) -> Any:
    return types.SimpleNamespace(
        id=section_id,
        title="Section A",
        instructions=None,
        question_type_descriptor=None,
        order_index=0,
        marks=4,
        questions=questions or [_make_paper_question()],
    )


def _make_paper(**kwargs: Any) -> Any:
    defaults = {
        "id": 1,
        "title": "Year 11 Biology Mock",
        "subject": "Biology",
        "qualification_level": "GCSE",
        "tier": "Higher",
        "date": "2026-05-14",
        "duration_minutes": 60,
        "total_marks": 60,
        "board_attribution": "AQA",
        "instructions": "<ul><li>Answer ALL questions.</li></ul>",
        "status": "Draft",
        "watermark_text": None,
        "cover_page_config": {},
        "sections": [_make_section()],
        "tiered_mode": False,
    }
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


# ---------------------------------------------------------------------------
# Import pipeline
# ---------------------------------------------------------------------------

from app.services.export.preview_renderer import (
    PreviewRenderOptions,
    render_paper_html,
)
from app.services.export.watermark import WatermarkOption


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _render(paper: Any, **kwargs: Any) -> str:
    opts = PreviewRenderOptions(
        screen_mode=kwargs.pop("screen_mode", True),
        include_ms=kwargs.pop("include_ms", False),
        interleaved=kwargs.pop("interleaved", False),
        katex_cdn=kwargs.pop("katex_cdn", False),
        base_url=kwargs.pop("base_url", ""),
    )
    return render_paper_html(paper, opts)


# ===========================================================================
# Tests: Cover page in rendered HTML
# ===========================================================================

class TestCoverPageInPipeline:
    """Cover page fields appear in the rendered paper HTML."""

    def test_paper_title_in_html(self):
        paper = _make_paper(title="Integration Test Paper")
        html = _render(paper)
        assert "Integration Test Paper" in html

    def test_subject_in_html(self):
        paper = _make_paper(subject="Chemistry")
        html = _render(paper)
        assert "Chemistry" in html

    def test_total_marks_in_html(self):
        paper = _make_paper(total_marks=80)
        html = _render(paper)
        assert "80" in html

    def test_duration_in_html(self):
        paper = _make_paper(duration_minutes=90)
        html = _render(paper)
        assert "90" in html

    def test_date_in_html(self):
        paper = _make_paper(date="2026-06-01")
        html = _render(paper)
        assert "2026-06-01" in html

    def test_instructions_in_html(self):
        paper = _make_paper(instructions="<p>Answer all questions.</p>")
        html = _render(paper)
        assert "Answer all questions" in html

    def test_candidate_box_shown_by_default(self):
        paper = _make_paper(cover_page_config={})
        html = _render(paper)
        assert "Candidate Number" in html or "candidate" in html.lower()

    def test_candidate_box_hidden_when_toggled(self):
        paper = _make_paper(
            cover_page_config={"show_candidate_box": False}
        )
        html = _render(paper)
        assert "candidate-box" not in html

    def test_institution_name_in_html(self):
        paper = _make_paper(
            cover_page_config={"institution_name": "St George's Academy"}
        )
        html = _render(paper)
        assert "St George" in html

    def test_board_logo_url_in_html(self):
        paper = _make_paper(
            cover_page_config={"institution_logo_url": "/static/logos/aqa.png"}
        )
        html = _render(paper)
        assert "/static/logos/aqa.png" in html


# ===========================================================================
# Tests: Watermark in rendered HTML
# ===========================================================================

class TestWatermarkInPipeline:
    """Watermark CSS overlay injected correctly by the render pipeline."""

    def test_draft_paper_auto_watermark(self):
        """Draft paper with no explicit config auto-gets DRAFT watermark."""
        paper = _make_paper(status="Draft", cover_page_config={})
        html = _render(paper)
        assert "DRAFT" in html

    def test_final_paper_no_auto_watermark(self):
        """Final paper with no explicit config has no DRAFT watermark."""
        paper = _make_paper(status="Final", cover_page_config={})
        html = _render(paper)
        assert "watermark-overlay" not in html

    def test_explicit_none_watermark_suppresses_draft(self):
        """Explicit NONE option suppresses auto-DRAFT on a Draft paper."""
        paper = _make_paper(
            status="Draft",
            cover_page_config={
                "watermark_config": {"option": WatermarkOption.NONE.value}
            },
        )
        html = _render(paper)
        assert "watermark-overlay" not in html

    def test_mock_exam_watermark_in_html(self):
        paper = _make_paper(
            status="Final",
            cover_page_config={
                "watermark_config": {"option": WatermarkOption.MOCK_EXAM.value}
            },
        )
        html = _render(paper)
        assert "MOCK EXAM" in html
        assert "watermark-overlay" in html

    def test_not_for_distribution_watermark(self):
        paper = _make_paper(
            status="Final",
            cover_page_config={
                "watermark_config": {
                    "option": WatermarkOption.NOT_FOR_DISTRIBUTION.value
                }
            },
        )
        html = _render(paper)
        assert "NOT FOR DISTRIBUTION" in html

    def test_confidential_watermark(self):
        paper = _make_paper(
            status="Final",
            cover_page_config={
                "watermark_config": {"option": WatermarkOption.CONFIDENTIAL.value}
            },
        )
        html = _render(paper)
        assert "CONFIDENTIAL" in html

    def test_custom_watermark_text_in_html(self):
        paper = _make_paper(
            status="Final",
            cover_page_config={
                "watermark_config": {
                    "option": WatermarkOption.CUSTOM.value,
                    "custom_text": "INTERNAL ONLY",
                }
            },
        )
        html = _render(paper)
        assert "INTERNAL ONLY" in html

    def test_school_name_watermark_uses_institution_name(self):
        paper = _make_paper(
            status="Final",
            cover_page_config={
                "institution_name": "Maple Tree Academy",
                "watermark_config": {"option": WatermarkOption.SCHOOL_NAME.value},
            },
        )
        html = _render(paper)
        assert "Maple Tree Academy" in html

    def test_watermark_css_class_present_when_watermark_active(self):
        paper = _make_paper(
            status="Draft",
            cover_page_config={
                "watermark_config": {"option": WatermarkOption.DRAFT.value}
            },
        )
        html = _render(paper)
        assert "watermark-overlay" in html

    def test_watermark_is_css_not_annotation(self):
        """Watermark uses CSS transform, not PDF annotations."""
        paper = _make_paper(status="Draft", cover_page_config={})
        html = _render(paper)
        assert "transform" in html


# ===========================================================================
# Tests: Header / footer branding in rendered HTML
# ===========================================================================

class TestHeaderFooterInPipeline:
    """Header and footer branding injected by render pipeline."""

    def _paper_with_branding(self, **branding_kwargs: Any) -> Any:
        return _make_paper(
            cover_page_config={"branding_config": branding_kwargs}
        )

    def test_institution_name_in_header(self):
        paper = self._paper_with_branding(
            header_show=True,
            header_institution_name="Westbrook College",
        )
        html = _render(paper)
        assert "Westbrook College" in html
        assert "paper-header" in html

    def test_no_header_when_disabled(self):
        paper = self._paper_with_branding(
            header_show=False,
            header_institution_name="Westbrook College",
        )
        html = _render(paper)
        assert "paper-header" not in html

    def test_footer_paper_title(self):
        paper = self._paper_with_branding(
            footer_show=True,
            footer_paper_title="Year 11 Mock Biology",
        )
        html = _render(paper)
        assert "Year 11 Mock Biology" in html

    def test_footer_page_number_counter_css(self):
        paper = self._paper_with_branding(
            footer_show=True,
            footer_show_page_number=True,
        )
        html = _render(paper)
        assert "counter(page)" in html

    def test_footer_confidentiality_note(self):
        paper = self._paper_with_branding(
            footer_show=True,
            footer_confidentiality_note="Do not photocopy",
        )
        html = _render(paper)
        assert "Do not photocopy" in html

    def test_no_footer_when_disabled(self):
        """No footer CSS when footer_show=False."""
        paper = self._paper_with_branding(
            footer_show=False,
            footer_paper_title="Year 11 Mock",
        )
        html = _render(paper)
        # "Year 11 Mock" might appear as paper title elsewhere — check CSS block not injected
        assert "header-footer-style" not in html


# ===========================================================================
# Tests: Status-aware watermark flows
# ===========================================================================

class TestStatusAwareWatermark:
    """Status transitions affect watermark via the full pipeline."""

    def test_draft_status_paper_gets_watermark(self):
        paper = _make_paper(status="Draft", cover_page_config={})
        html = _render(paper)
        assert "DRAFT" in html

    def test_final_status_paper_no_watermark(self):
        paper = _make_paper(status="Final", cover_page_config={})
        html = _render(paper)
        assert "watermark-overlay" not in html

    def test_archived_status_no_auto_watermark(self):
        """Archived papers have no auto-watermark."""
        paper = _make_paper(status="Archived", cover_page_config={})
        html = _render(paper)
        assert "watermark-overlay" not in html

    def test_legacy_watermark_text_field_respected(self):
        """paper.watermark_text (legacy) is used when no watermark_config."""
        paper = _make_paper(
            status="Final",
            watermark_text="PRACTICE PAPER",
            cover_page_config={},
        )
        html = _render(paper)
        assert "PRACTICE PAPER" in html
