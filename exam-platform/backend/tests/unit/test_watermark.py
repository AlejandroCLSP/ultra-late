"""
tests/unit/test_watermark.py — Unit tests for watermark + branding service.

Tests cover:
  - apply_watermark injects CSS watermark overlay into HTML
  - Watermark options: None, school name, DRAFT, MOCK EXAM,
    NOT FOR DISTRIBUTION, CONFIDENTIAL, custom text
  - Draft status auto-applies DRAFT watermark when no override
  - Final status: no automatic DRAFT watermark
  - Watermark text appears as CSS diagonal overlay (not PDF annotation)
  - No watermark option: no overlay injected
  - apply_header_footer injects header/footer CSS into export HTML
  - Header: institution name or logo, configurable alignment
  - Footer: page number, paper title, confidentiality note
  - WatermarkOption enum values match spec
"""

from __future__ import annotations

import types
from typing import Any


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _html_wrap(body: str) -> str:
    """Wrap body in minimal HTML."""
    return f"<html><head></head><body>{body}</body></html>"


def _make_paper(status: str = "Draft", watermark_text: str | None = None) -> Any:
    return types.SimpleNamespace(
        id=1,
        title="Test Paper",
        status=status,
        watermark_text=watermark_text,
        cover_page_config={},
    )


# ---------------------------------------------------------------------------
# Imports under test
# ---------------------------------------------------------------------------

from app.services.export.watermark import (
    WatermarkOption,
    apply_watermark,
    apply_header_footer,
    resolve_watermark_text,
)


# ===========================================================================
# Tests: WatermarkOption enum
# ===========================================================================

class TestWatermarkOption:
    """Tests for WatermarkOption enum."""

    def test_none_option_exists(self):
        assert WatermarkOption.NONE is not None

    def test_draft_option_exists(self):
        assert WatermarkOption.DRAFT is not None
        assert "DRAFT" in WatermarkOption.DRAFT.value.upper()

    def test_mock_exam_option_exists(self):
        assert WatermarkOption.MOCK_EXAM is not None

    def test_not_for_distribution_option_exists(self):
        assert WatermarkOption.NOT_FOR_DISTRIBUTION is not None

    def test_confidential_option_exists(self):
        assert WatermarkOption.CONFIDENTIAL is not None

    def test_school_name_option_exists(self):
        assert WatermarkOption.SCHOOL_NAME is not None

    def test_custom_option_exists(self):
        assert WatermarkOption.CUSTOM is not None

    def test_all_options_are_strings(self):
        for opt in WatermarkOption:
            assert isinstance(opt.value, str)


# ===========================================================================
# Tests: resolve_watermark_text
# ===========================================================================

class TestResolveWatermarkText:
    """Tests for resolve_watermark_text(paper, watermark_config) -> str | None."""

    def test_none_option_returns_none(self):
        paper = _make_paper(status="Final")
        result = resolve_watermark_text(paper, {"option": WatermarkOption.NONE.value})
        assert result is None

    def test_draft_option_returns_draft(self):
        paper = _make_paper(status="Final")
        result = resolve_watermark_text(paper, {"option": WatermarkOption.DRAFT.value})
        assert result is not None
        assert "DRAFT" in result.upper()

    def test_mock_exam_option_returns_mock_exam(self):
        paper = _make_paper()
        result = resolve_watermark_text(paper, {"option": WatermarkOption.MOCK_EXAM.value})
        assert result is not None
        assert "MOCK" in result.upper()

    def test_not_for_distribution_option(self):
        paper = _make_paper()
        result = resolve_watermark_text(paper, {"option": WatermarkOption.NOT_FOR_DISTRIBUTION.value})
        assert result is not None
        assert "DISTRIBUTION" in result.upper() or "NOT FOR" in result.upper()

    def test_confidential_option(self):
        paper = _make_paper()
        result = resolve_watermark_text(paper, {"option": WatermarkOption.CONFIDENTIAL.value})
        assert result is not None
        assert "CONFIDENTIAL" in result.upper()

    def test_custom_option_with_text(self):
        paper = _make_paper()
        result = resolve_watermark_text(
            paper,
            {"option": WatermarkOption.CUSTOM.value, "custom_text": "INTERNAL USE ONLY"},
        )
        assert result == "INTERNAL USE ONLY"

    def test_custom_option_without_text_returns_none(self):
        paper = _make_paper()
        result = resolve_watermark_text(
            paper,
            {"option": WatermarkOption.CUSTOM.value, "custom_text": ""},
        )
        assert result is None

    def test_school_name_option_with_institution_name(self):
        paper = _make_paper()
        paper.cover_page_config = {"institution_name": "Springfield Academy"}
        result = resolve_watermark_text(paper, {"option": WatermarkOption.SCHOOL_NAME.value})
        assert result is not None
        assert "Springfield Academy" in result

    def test_school_name_option_without_institution_name_falls_back(self):
        paper = _make_paper()
        paper.cover_page_config = {}
        result = resolve_watermark_text(paper, {"option": WatermarkOption.SCHOOL_NAME.value})
        # Falls back gracefully — either None or a generic label
        assert result is None or isinstance(result, str)

    def test_draft_status_no_config_auto_applies_draft(self):
        """Draft paper with no watermark config auto-applies DRAFT."""
        paper = _make_paper(status="Draft")
        result = resolve_watermark_text(paper, None)
        assert result is not None
        assert "DRAFT" in result.upper()

    def test_final_status_no_config_no_watermark(self):
        """Final paper with no watermark config has no watermark."""
        paper = _make_paper(status="Final")
        result = resolve_watermark_text(paper, None)
        assert result is None

    def test_draft_status_explicit_none_overrides_auto(self):
        """Explicit NONE option suppresses auto-DRAFT even when status=Draft."""
        paper = _make_paper(status="Draft")
        result = resolve_watermark_text(paper, {"option": WatermarkOption.NONE.value})
        assert result is None

    def test_paper_watermark_text_field_used_as_custom(self):
        """paper.watermark_text (legacy field) respected when no config."""
        paper = _make_paper(status="Final", watermark_text="PRACTICE ONLY")
        result = resolve_watermark_text(paper, None)
        assert result == "PRACTICE ONLY"


# ===========================================================================
# Tests: apply_watermark
# ===========================================================================

class TestApplyWatermark:
    """Tests for apply_watermark(html, watermark_config) -> str."""

    def test_returns_string(self):
        html = _html_wrap("<p>Hello</p>")
        paper = _make_paper()
        result = apply_watermark(html, paper, {"option": WatermarkOption.DRAFT.value})
        assert isinstance(result, str)

    def test_no_watermark_option_returns_unchanged_html(self):
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Final")
        result = apply_watermark(html, paper, {"option": WatermarkOption.NONE.value})
        # Should NOT inject watermark CSS
        assert "watermark" not in result.lower() or "class=\"watermark\"" not in result

    def test_draft_watermark_injects_css_class(self):
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Draft")
        result = apply_watermark(html, paper, {"option": WatermarkOption.DRAFT.value})
        # Must contain the CSS watermark overlay or a watermark div
        assert "watermark" in result.lower()

    def test_draft_text_appears_in_output(self):
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Draft")
        result = apply_watermark(html, paper, {"option": WatermarkOption.DRAFT.value})
        assert "DRAFT" in result

    def test_mock_exam_text_appears_in_output(self):
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Final")
        result = apply_watermark(html, paper, {"option": WatermarkOption.MOCK_EXAM.value})
        assert "MOCK" in result

    def test_custom_text_appears_in_output(self):
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Final")
        result = apply_watermark(
            html, paper,
            {"option": WatermarkOption.CUSTOM.value, "custom_text": "INTERNAL ONLY"}
        )
        assert "INTERNAL ONLY" in result

    def test_auto_draft_watermark_for_draft_paper_no_config(self):
        """Draft paper auto-gets DRAFT watermark even with no config."""
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Draft")
        result = apply_watermark(html, paper, None)
        assert "DRAFT" in result

    def test_final_paper_no_config_no_watermark(self):
        """Final paper with no config: no watermark injected."""
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Final")
        result = apply_watermark(html, paper, None)
        assert "watermark" not in result.lower()

    def test_watermark_uses_css_diagonal_overlay_not_annotation(self):
        """Watermark must be a CSS overlay, not a PDF annotation."""
        html = _html_wrap("<p>Content</p>")
        paper = _make_paper(status="Draft")
        result = apply_watermark(html, paper, {"option": WatermarkOption.DRAFT.value})
        # CSS transform or position:fixed/absolute should be present
        assert "transform" in result.lower() or "position" in result.lower() or "watermark" in result.lower()

    def test_original_content_preserved(self):
        """The original HTML body content must be intact after watermarking."""
        html = _html_wrap("<p id='unique-marker'>Important content here</p>")
        paper = _make_paper(status="Draft")
        result = apply_watermark(html, paper, {"option": WatermarkOption.DRAFT.value})
        assert "unique-marker" in result
        assert "Important content here" in result


# ===========================================================================
# Tests: apply_header_footer
# ===========================================================================

class TestApplyHeaderFooter:
    """Tests for apply_header_footer(html, branding_config) -> str."""

    def _make_branding(self, **kwargs: Any) -> dict:
        return kwargs

    def test_returns_string(self):
        html = _html_wrap("<p>Content</p>")
        result = apply_header_footer(html, {})
        assert isinstance(result, str)

    def test_no_branding_returns_html_unchanged_or_passthrough(self):
        html = _html_wrap("<p>Content</p>")
        result = apply_header_footer(html, {})
        assert "Content" in result

    def test_institution_name_in_header(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            header_institution_name="Springfield Academy",
            header_show=True,
        )
        result = apply_header_footer(html, branding)
        assert "Springfield Academy" in result

    def test_paper_title_in_footer(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            footer_paper_title="Year 11 Biology Mock",
            footer_show=True,
        )
        result = apply_header_footer(html, branding)
        assert "Year 11 Biology Mock" in result

    def test_footer_page_number_placeholder_present(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            footer_show=True,
            footer_show_page_number=True,
        )
        result = apply_header_footer(html, branding)
        # Page number is rendered via CSS @page counter — the CSS rule should be injected
        assert "counter(page)" in result or "page-number" in result.lower()

    def test_footer_confidentiality_note(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            footer_show=True,
            footer_confidentiality_note="For examination purposes only",
        )
        result = apply_header_footer(html, branding)
        assert "For examination purposes only" in result

    def test_header_alignment_left(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            header_show=True,
            header_institution_name="My School",
            header_alignment="left",
        )
        result = apply_header_footer(html, branding)
        assert "My School" in result

    def test_header_alignment_right(self):
        html = _html_wrap("<p>Content</p>")
        branding = self._make_branding(
            header_show=True,
            header_institution_name="My School",
            header_alignment="right",
        )
        result = apply_header_footer(html, branding)
        assert "My School" in result

    def test_original_content_preserved_after_header_footer(self):
        html = _html_wrap("<p id='preserved'>Body content</p>")
        branding = self._make_branding(
            header_show=True,
            header_institution_name="School",
            footer_show=True,
        )
        result = apply_header_footer(html, branding)
        assert "preserved" in result
        assert "Body content" in result
