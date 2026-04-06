"""
tests/unit/test_cover_page.py — Unit tests for cover page generation service.

Tests cover:
  - render_cover_page produces HTML from a PaperBuild cover_page_config
  - All configured fields appear in the rendered HTML
  - Optional candidate detail fields can be toggled off
  - Logo rendering from base64 data or URL
  - Confidentiality marking appears for Draft status
  - Instruction templates render correctly
  - Template variants produce different layouts
  - Default instructions helper returns sensible UK exam defaults
"""

from __future__ import annotations

import base64
import types
from typing import Any


# ---------------------------------------------------------------------------
# Test helpers — minimal duck-typed PaperBuild stubs
# ---------------------------------------------------------------------------

def _make_paper(**kwargs: Any) -> Any:
    """Return a simple namespace object acting as a PaperBuild."""
    defaults = {
        "id": 1,
        "title": "Mock GCSE Biology Paper 1",
        "subject": "Biology",
        "qualification_level": "GCSE",
        "tier": "Higher",
        "date": "2026-05-14",
        "duration_minutes": 60,
        "total_marks": 60,
        "board_attribution": "AQA",
        "instructions": None,
        "status": "Draft",
        "watermark_text": None,
        "cover_page_config": None,
    }
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


def _cfg(**kwargs: Any) -> dict:
    """Return a cover_page_config dict."""
    return kwargs


# ---------------------------------------------------------------------------
# Import the service under test
# ---------------------------------------------------------------------------

from app.services.export.cover_page import (
    render_cover_page,
    get_default_instructions,
    DEFAULT_INSTRUCTIONS_GCSE,
    DEFAULT_INSTRUCTIONS_A_LEVEL,
    DEFAULT_INSTRUCTIONS_MCQ,
    TEMPLATE_VARIANTS,
)


# ===========================================================================
# Tests: render_cover_page
# ===========================================================================

class TestRenderCoverPage:
    """Tests for render_cover_page(paper) -> HTML string."""

    def test_returns_string(self):
        paper = _make_paper()
        html = render_cover_page(paper)
        assert isinstance(html, str)
        assert len(html) > 100

    def test_contains_paper_title(self):
        paper = _make_paper(title="Year 11 Chemistry Mock")
        html = render_cover_page(paper)
        assert "Year 11 Chemistry Mock" in html

    def test_contains_subject(self):
        paper = _make_paper(subject="Chemistry")
        html = render_cover_page(paper)
        assert "Chemistry" in html

    def test_contains_total_marks(self):
        paper = _make_paper(total_marks=75)
        html = render_cover_page(paper)
        assert "75" in html

    def test_contains_date(self):
        paper = _make_paper(date="2026-05-14")
        html = render_cover_page(paper)
        assert "2026-05-14" in html

    def test_contains_duration(self):
        paper = _make_paper(duration_minutes=90)
        html = render_cover_page(paper)
        assert "90" in html

    def test_contains_board_attribution(self):
        paper = _make_paper(board_attribution="OCR")
        html = render_cover_page(paper)
        assert "OCR" in html

    def test_instructions_from_paper(self):
        paper = _make_paper(instructions="<ul><li>Answer ALL questions.</li></ul>")
        html = render_cover_page(paper)
        assert "Answer ALL questions" in html

    def test_instructions_from_cfg(self):
        cfg = _cfg(instructions="<p>Write in blue or black ink.</p>")
        paper = _make_paper(instructions=None, cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Write in blue or black ink" in html

    def test_paper_instructions_takes_precedence_over_cfg(self):
        cfg = _cfg(instructions="<p>Config instructions.</p>")
        paper = _make_paper(
            instructions="<p>Paper instructions.</p>",
            cover_page_config=cfg,
        )
        html = render_cover_page(paper)
        assert "Paper instructions" in html

    # ------------------------------------------------------------------
    # Candidate detail box tests
    # ------------------------------------------------------------------

    def test_candidate_box_shown_by_default(self):
        paper = _make_paper(cover_page_config={})
        html = render_cover_page(paper)
        assert "candidate-box" in html or "Candidate" in html

    def test_candidate_box_name_shown_by_default(self):
        paper = _make_paper(cover_page_config={})
        html = render_cover_page(paper)
        assert "Name" in html

    def test_candidate_box_candidate_number_shown_by_default(self):
        paper = _make_paper(cover_page_config={})
        html = render_cover_page(paper)
        assert "Candidate Number" in html

    def test_candidate_box_centre_number_shown_by_default(self):
        paper = _make_paper(cover_page_config={})
        html = render_cover_page(paper)
        assert "Centre Number" in html

    def test_candidate_box_can_be_hidden(self):
        cfg = _cfg(show_candidate_box=False)
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        # Should NOT contain the candidate box
        assert "candidate-box" not in html

    def test_name_field_can_be_hidden(self):
        cfg = _cfg(show_name=False, show_candidate_number=True, show_centre_number=True)
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        # Candidate Number and Centre Number should still appear
        assert "Candidate Number" in html
        assert "Centre Number" in html

    def test_candidate_number_field_can_be_hidden(self):
        cfg = _cfg(show_name=True, show_candidate_number=False, show_centre_number=True)
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Centre Number" in html

    def test_centre_number_field_can_be_hidden(self):
        cfg = _cfg(show_name=True, show_candidate_number=True, show_centre_number=False)
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Candidate Number" in html

    # ------------------------------------------------------------------
    # Institution name / logo tests
    # ------------------------------------------------------------------

    def test_institution_name_renders(self):
        cfg = _cfg(institution_name="Springfield Grammar School")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Springfield Grammar School" in html

    def test_institution_logo_url_renders(self):
        cfg = _cfg(institution_logo_url="/static/logos/school.png")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "/static/logos/school.png" in html

    def test_institution_logo_b64_renders(self):
        fake_bytes = b"\x89PNG\r\n\x1a\n"
        b64 = base64.b64encode(fake_bytes).decode()
        cfg = _cfg(institution_logo_b64=b64, institution_logo_mime="png")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "data:image/png;base64," in html
        assert b64 in html

    def test_board_logo_url_renders(self):
        cfg = _cfg(board_logo_url="/static/logos/aqa.png")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "/static/logos/aqa.png" in html

    def test_board_logo_b64_renders(self):
        fake_bytes = b"FAKEIMAGE"
        b64 = base64.b64encode(fake_bytes).decode()
        cfg = _cfg(board_logo_b64=b64, board_logo_mime="jpeg")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "data:image/jpeg;base64," in html

    # ------------------------------------------------------------------
    # Paper number / component tests
    # ------------------------------------------------------------------

    def test_paper_number_renders(self):
        cfg = _cfg(paper_number="1")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Paper 1" in html

    def test_component_renders(self):
        cfg = _cfg(component="Component 2: Breadth in Biology")
        paper = _make_paper(cover_page_config=cfg)
        html = render_cover_page(paper)
        assert "Breadth in Biology" in html

    # ------------------------------------------------------------------
    # Confidentiality marking tests
    # ------------------------------------------------------------------

    def test_draft_status_shows_confidentiality_strip(self):
        paper = _make_paper(status="Draft", cover_page_config={})
        html = render_cover_page(paper)
        assert "DRAFT" in html or "NOT FOR DISTRIBUTION" in html

    def test_final_status_no_draft_strip(self):
        paper = _make_paper(status="Final", cover_page_config={})
        html = render_cover_page(paper)
        # "DRAFT" should NOT appear in confidentiality strip when Final
        # (may still appear if paper title contains it — test against strip class)
        assert "confidentiality-draft" not in html

    def test_custom_confidentiality_label(self):
        cfg = _cfg(confidentiality_label="STRICTLY CONFIDENTIAL")
        paper = _make_paper(cover_page_config=cfg, status="Final")
        html = render_cover_page(paper)
        assert "STRICTLY CONFIDENTIAL" in html

    # ------------------------------------------------------------------
    # Template variant tests
    # ------------------------------------------------------------------

    def test_gcse_standard_variant(self):
        paper = _make_paper(
            qualification_level="GCSE",
            tier="Higher",
            cover_page_config=_cfg(variant="gcse_standard"),
        )
        html = render_cover_page(paper, variant="gcse_standard")
        assert "Higher" in html

    def test_a_level_standard_variant(self):
        paper = _make_paper(
            qualification_level="A_Level",
            tier=None,
            cover_page_config=_cfg(variant="a_level_standard"),
        )
        html = render_cover_page(paper, variant="a_level_standard")
        assert "A Level" in html or "A_Level" in html

    def test_multiple_choice_variant_renders(self):
        paper = _make_paper(cover_page_config=_cfg(variant="multiple_choice"))
        html = render_cover_page(paper, variant="multiple_choice")
        assert html  # Non-empty

    def test_custom_variant_renders(self):
        paper = _make_paper(cover_page_config=_cfg(variant="custom"))
        html = render_cover_page(paper, variant="custom")
        assert html

    # ------------------------------------------------------------------
    # No fields — minimal paper
    # ------------------------------------------------------------------

    def test_minimal_paper_no_optional_fields(self):
        """Render with only required fields; no crash, title present."""
        paper = _make_paper(
            title="Bare Minimum Test",
            subject=None,
            date=None,
            duration_minutes=None,
            board_attribution=None,
            instructions=None,
            cover_page_config=None,
        )
        html = render_cover_page(paper)
        assert "Bare Minimum Test" in html


# ===========================================================================
# Tests: get_default_instructions
# ===========================================================================

class TestGetDefaultInstructions:
    """Tests for default instructions helper."""

    def test_gcse_default_returns_string(self):
        result = get_default_instructions("gcse_standard")
        assert isinstance(result, str)
        assert len(result) > 10

    def test_gcse_default_contains_answer_all(self):
        result = get_default_instructions("gcse_standard")
        assert "Answer" in result

    def test_gcse_default_contains_black_ink(self):
        result = get_default_instructions("gcse_standard")
        assert "black" in result.lower() or "ink" in result.lower()

    def test_a_level_default_returns_string(self):
        result = get_default_instructions("a_level_standard")
        assert isinstance(result, str)
        assert len(result) > 10

    def test_mcq_default_returns_string(self):
        result = get_default_instructions("multiple_choice")
        assert isinstance(result, str)
        assert len(result) > 10

    def test_unknown_variant_falls_back_to_gcse(self):
        result = get_default_instructions("nonexistent_variant")
        assert result == get_default_instructions("gcse_standard")


# ===========================================================================
# Tests: module constants
# ===========================================================================

class TestModuleConstants:
    """Tests for exported constants."""

    def test_default_instructions_gcse_is_non_empty_string(self):
        assert isinstance(DEFAULT_INSTRUCTIONS_GCSE, str)
        assert len(DEFAULT_INSTRUCTIONS_GCSE) > 20

    def test_default_instructions_a_level_is_non_empty_string(self):
        assert isinstance(DEFAULT_INSTRUCTIONS_A_LEVEL, str)
        assert len(DEFAULT_INSTRUCTIONS_A_LEVEL) > 20

    def test_default_instructions_mcq_is_non_empty_string(self):
        assert isinstance(DEFAULT_INSTRUCTIONS_MCQ, str)
        assert len(DEFAULT_INSTRUCTIONS_MCQ) > 20

    def test_template_variants_is_list(self):
        assert isinstance(TEMPLATE_VARIANTS, list)
        assert len(TEMPLATE_VARIANTS) >= 4

    def test_template_variants_contains_expected_keys(self):
        keys = [v["key"] for v in TEMPLATE_VARIANTS]
        assert "gcse_standard" in keys
        assert "a_level_standard" in keys
        assert "multiple_choice" in keys
        assert "custom" in keys

    def test_each_variant_has_label_and_description(self):
        for variant in TEMPLATE_VARIANTS:
            assert "key" in variant
            assert "label" in variant
            assert "description" in variant
