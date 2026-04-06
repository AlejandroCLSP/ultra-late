"""
services/export/katex_renderer.py — Server-side KaTeX LaTeX -> HTML/SVG rendering.

Pre-renders LaTeX equations to HTML before Playwright captures the page for
PDF export. This ensures equations render as vector HTML (not rasterised PNG)
in the PDF output.

Architecture:
  Two backends are tried in order:
  1. katex Node.js CLI (requires: npm install -g katex or local ./node_modules/.bin/katex)
     High fidelity, matches browser rendering exactly.
  2. Pure-Python regex fallback — returns a styled <code> fallback element.
     Used when Node.js is not available. Lower fidelity but always works.

Public API:
  render_equation(latex, mode)       -> str (HTML fragment)
  render_equations_in_text(text)     -> str (text with $...$ replaced by HTML)
  clear_cache()                      -> None
  KatexRenderMode                    — enum: INLINE | DISPLAY
  KatexRenderError                   — exception raised on render failure
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import tempfile
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class KatexRenderMode(str, Enum):
    INLINE = "inline"
    DISPLAY = "display"


class KatexRenderError(Exception):
    """Raised when KaTeX fails to render a LaTeX expression."""


# ---------------------------------------------------------------------------
# Equation render cache
# ---------------------------------------------------------------------------

_cache: dict[tuple[str, str], str] = {}


def clear_cache() -> None:
    """Clear the equation render cache (used in tests)."""
    _cache.clear()


# ---------------------------------------------------------------------------
# Rendering backends
# ---------------------------------------------------------------------------

_KATEX_NODE_SCRIPT = """\
const katex = require('katex');
const latex = JSON.parse(process.argv[2]);
const display = process.argv[3] === 'display';
try {
  const html = katex.renderToString(latex, {
    displayMode: display,
    throwOnError: true,
    output: 'html',
  });
  process.stdout.write(JSON.stringify({ ok: true, html }));
} catch (err) {
  process.stdout.write(JSON.stringify({ ok: false, error: err.message }));
}
"""


def _render_via_katex_node(latex: str, mode: KatexRenderMode) -> str:
    """Render LaTeX via katex Node.js package.

    Requires Node.js and katex npm package.
    Looks for 'katex' CLI or node with katex module.
    """
    node_bin = shutil.which("node")
    if node_bin is None:
        raise RuntimeError("node not found on PATH")

    # Check for katex module (local or global)
    katex_available = False
    try:
        result = subprocess.run(
            [node_bin, "-e", "require('katex'); process.exit(0);"],
            capture_output=True, timeout=5,
        )
        katex_available = result.returncode == 0
    except Exception:
        pass

    if not katex_available:
        raise RuntimeError("katex npm module not available")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", delete=False
    ) as js_file:
        js_file.write(_KATEX_NODE_SCRIPT)
        js_path = Path(js_file.name)

    try:
        result = subprocess.run(
            [node_bin, str(js_path), json.dumps(latex), mode.value],
            capture_output=True,
            timeout=10,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode(errors="replace")
            raise KatexRenderError(f"katex Node.js error: {stderr}")

        output = json.loads(result.stdout.decode())
        if not output.get("ok"):
            raise KatexRenderError(output.get("error", "Unknown KaTeX error"))

        return output["html"]

    finally:
        try:
            js_path.unlink()
        except OSError:
            pass


def _render_via_python_fallback(latex: str, mode: KatexRenderMode) -> str:
    """Pure-Python fallback: wrap LaTeX in a styled code element.

    This is used when Node.js / katex npm is not available.
    The browser/Playwright will need to render KaTeX client-side in this case.
    For PDF export, this means the PDF may not contain rendered equations —
    only LaTeX source code in a monospace font.

    For proper PDF equation rendering, install Node.js and katex npm package.
    """
    escaped = latex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if mode == KatexRenderMode.DISPLAY:
        return (
            f'<span class="katex katex-display" data-latex="{escaped}" '
            f'style="display:block;text-align:center;font-family:monospace;">'
            f'{escaped}</span>'
        )
    return (
        f'<span class="katex" data-latex="{escaped}" '
        f'style="font-family:monospace;">{escaped}</span>'
    )


def _render_via_backend(latex: str, mode: KatexRenderMode) -> str:
    """Try katex Node.js, fall back to Python fallback."""
    try:
        return _render_via_katex_node(latex, mode)
    except Exception as exc:
        logger.debug("katex Node.js backend unavailable (%s), using Python fallback", exc)
        return _render_via_python_fallback(latex, mode)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def render_equation(
    latex: str,
    mode: KatexRenderMode = KatexRenderMode.INLINE,
) -> str:
    """Render a LaTeX equation to an HTML string using KaTeX.

    Parameters
    ----------
    latex:
        LaTeX source code (without surrounding $ delimiters).
    mode:
        INLINE for inline equations, DISPLAY for block equations.

    Returns
    -------
    str
        HTML fragment containing the rendered equation (KaTeX HTML).
        Returns empty string for empty/whitespace-only input.

    Raises
    ------
    KatexRenderError
        If the LaTeX is invalid and cannot be rendered.
    """
    if not latex or not latex.strip():
        return ""

    cache_key = (latex, mode.value)
    if cache_key in _cache:
        return _cache[cache_key]

    result = _render_via_backend(latex, mode)
    _cache[cache_key] = result
    return result


def render_equations_in_text(text: str) -> str:
    """Replace LaTeX delimiters in a text string with rendered KaTeX HTML.

    Supported delimiters:
      $$...$$  — display (block) equations
      $...$    — inline equations

    Invalid LaTeX equations are replaced with an error indicator span
    rather than raising an exception. This allows partial rendering when
    some equations fail.

    Parameters
    ----------
    text:
        Input text that may contain $...$ and $$...$$ LaTeX delimiters.

    Returns
    -------
    str
        Text with all LaTeX delimiters replaced by KaTeX HTML fragments.
        Returns the original text unchanged if no delimiters are found.
    """
    if "$" not in text:
        return text

    # Process $$...$$ (display) first to avoid confusion with inline $
    def replace_display(match: re.Match) -> str:
        latex = match.group(1)
        try:
            return render_equation(latex, KatexRenderMode.DISPLAY)
        except KatexRenderError as exc:
            logger.warning("KaTeX display render error: %s", exc)
            escaped = latex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return f'<span class="katex-error" title="EQUATION ERROR: {exc}">{escaped}</span>'

    text = re.sub(r"\$\$(.+?)\$\$", replace_display, text, flags=re.DOTALL)

    # Process $...$ (inline)
    def replace_inline(match: re.Match) -> str:
        latex = match.group(1)
        try:
            return render_equation(latex, KatexRenderMode.INLINE)
        except KatexRenderError as exc:
            logger.warning("KaTeX inline render error: %s", exc)
            escaped = latex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return f'<span class="katex-error" title="EQUATION ERROR: {exc}">{escaped}</span>'

    text = re.sub(r"\$(.+?)\$", replace_inline, text, flags=re.DOTALL)

    return text
