"""
tests/unit/test_katex_ssr.py — Tests for KaTeX server-side rendering service.

T215: Tests for katex_renderer.py

KaTeX server-side rendering pre-renders LaTeX equations to HTML/SVG before
Playwright captures the page for PDF export. This ensures equations render
correctly in the PDF without requiring JavaScript execution during capture.

Rendering modes:
  - Inline: $x^2 + 1$ -> <span class="katex">...</span>
  - Display: $$E = mc^2$$ -> <span class="katex-display">...</span>

Two backends are supported (tried in order):
  1. katex Node.js CLI (fastest, highest fidelity)
  2. katex Python binding (pure Python, no Node needed)

Tests cover:
  - Inline and display equation rendering
  - Error handling for invalid LaTeX
  - Output is valid HTML containing KaTeX classes
  - Caching (same equation returns cached result without re-rendering)
  - Batch rendering (multiple equations in one call)
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


from app.services.export.katex_renderer import (  # noqa: E402
    KatexRenderError,
    KatexRenderMode,
    render_equation,
    render_equations_in_text,
    clear_cache,
)


# ===========================================================================
# Tests: KatexRenderMode
# ===========================================================================

class TestKatexRenderMode:

    def test_inline_value(self):
        assert KatexRenderMode.INLINE == "inline"

    def test_display_value(self):
        assert KatexRenderMode.DISPLAY == "display"


# ===========================================================================
# Tests: render_equation
# ===========================================================================

class TestRenderEquation:

    def setup_method(self):
        clear_cache()

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_returns_html_string(self, mock_backend):
        mock_backend.return_value = '<span class="katex">x</span>'
        result = render_equation("x")
        assert isinstance(result, str)
        assert len(result) > 0

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_inline_mode_default(self, mock_backend):
        mock_backend.return_value = '<span class="katex">x^2</span>'
        render_equation("x^2")
        args, kwargs = mock_backend.call_args
        assert args[1] == KatexRenderMode.INLINE

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_display_mode_parameter(self, mock_backend):
        mock_backend.return_value = '<span class="katex-display">E=mc^2</span>'
        render_equation("E=mc^2", mode=KatexRenderMode.DISPLAY)
        args, kwargs = mock_backend.call_args
        assert args[1] == KatexRenderMode.DISPLAY

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_result_cached_on_second_call(self, mock_backend):
        mock_backend.return_value = '<span class="katex">y</span>'
        render_equation("y")
        render_equation("y")
        # Backend called only once (second call uses cache)
        assert mock_backend.call_count == 1

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_different_equations_not_cached_together(self, mock_backend):
        mock_backend.return_value = '<span class="katex">x</span>'
        render_equation("x")
        render_equation("y")
        assert mock_backend.call_count == 2

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_clear_cache_forces_re_render(self, mock_backend):
        mock_backend.return_value = '<span class="katex">z</span>'
        render_equation("z")
        clear_cache()
        render_equation("z")
        assert mock_backend.call_count == 2

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_invalid_latex_raises_katex_render_error(self, mock_backend):
        mock_backend.side_effect = KatexRenderError("Unknown command: \\badcommand")
        with pytest.raises(KatexRenderError) as exc_info:
            render_equation("\\badcommand{x}")
        assert "badcommand" in str(exc_info.value)

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_output_contains_katex_class(self, mock_backend):
        mock_backend.return_value = '<span class="katex"><span class="katex-html">x^2</span></span>'
        result = render_equation("x^2")
        assert "katex" in result

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_empty_latex_returns_empty_string(self, mock_backend):
        result = render_equation("")
        # Empty LaTeX should not call the backend and return empty
        mock_backend.assert_not_called()
        assert result == ""

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_whitespace_only_latex_returns_empty_string(self, mock_backend):
        result = render_equation("   ")
        mock_backend.assert_not_called()
        assert result == ""


# ===========================================================================
# Tests: render_equations_in_text
# ===========================================================================

class TestRenderEquationsInText:

    def setup_method(self):
        clear_cache()

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_returns_string(self, mock_backend):
        mock_backend.return_value = '<span class="katex">x</span>'
        result = render_equations_in_text("Solve $x$ for positive values.")
        assert isinstance(result, str)

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_inline_dollar_replaced(self, mock_backend):
        mock_backend.return_value = '<span class="katex">x</span>'
        text = "Find $x$ where $x > 0$."
        result = render_equations_in_text(text)
        assert '<span class="katex">x</span>' in result
        assert "$x$" not in result

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_display_double_dollar_replaced(self, mock_backend):
        mock_backend.return_value = '<span class="katex-display">E=mc^2</span>'
        text = "The equation is $$E=mc^2$$."
        result = render_equations_in_text(text)
        assert "katex-display" in result
        assert "$$" not in result

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_no_equations_text_unchanged(self, mock_backend):
        text = "This is plain text with no equations."
        result = render_equations_in_text(text)
        assert result == text
        mock_backend.assert_not_called()

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_mixed_inline_and_display(self, mock_backend):
        inline_html = '<span class="katex">x</span>'
        display_html = '<span class="katex-display">x^2+y^2=r^2</span>'

        def side_effect(latex, mode):
            if mode == KatexRenderMode.DISPLAY:
                return display_html
            return inline_html

        mock_backend.side_effect = side_effect
        text = "Inline $x$ and display $$x^2+y^2=r^2$$."
        result = render_equations_in_text(text)
        assert "katex" in result
        assert "katex-display" in result

    @patch("app.services.export.katex_renderer._render_via_backend")
    def test_invalid_latex_in_text_replaced_with_error_span(self, mock_backend):
        """Invalid LaTeX within text should produce an error span, not raise."""
        mock_backend.side_effect = KatexRenderError("Unknown: \\bad")
        text = "Solve $\\bad{x}$ please."
        result = render_equations_in_text(text)
        # Should not raise; should replace with error indicator
        assert "katex-error" in result or "EQUATION ERROR" in result or "\\bad" in result


# ===========================================================================
# Tests: KatexRenderError
# ===========================================================================

class TestKatexRenderError:

    def test_is_exception(self):
        err = KatexRenderError("bad latex")
        assert isinstance(err, Exception)

    def test_message_preserved(self):
        err = KatexRenderError("Unknown command: \\foobar")
        assert "foobar" in str(err)
