"""
services/export/docx_exporter.py — DOCX export via HTML-to-DOCX conversion.

Architecture:
  The DOCX export converts the same HTML produced by preview_renderer.py
  to DOCX format. Two backends are supported (tried in order):

  1. pandoc (preferred): system binary, high-fidelity HTML->DOCX conversion.
     Invoked as a subprocess: pandoc --from=html --to=docx
     Supports tables, headings, basic formatting. Complex CSS (grids, floats)
     falls back to simplified DOCX structures.

  2. html-docx-js (fallback): Node.js subprocess using the html-docx-js
     npm package. Lighter-weight, lower fidelity.

  Known conversion limitations (documented per R-005 constraints):
  - CSS Grid layout does not translate to DOCX — answer space lines are
    replaced with underscored text ("_" × line length)
  - KaTeX HTML (complex SVG/spans) may not convert cleanly — LaTeX source
    is injected as a text fallback: [EQUATION: <latex>]
  - Background colours on table headers may be lost — structure preserved
  - Page breaks via CSS break-before are mapped to DOCX paragraph breaks

Public API:
  render_docx(paper, base_url) -> bytes (DOCX file content)
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

from app.services.export.preview_renderer import PreviewRenderOptions, render_paper_html

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# DOCX HTML pre-processor
# ---------------------------------------------------------------------------

def _simplify_html_for_docx(html: str) -> str:
    """Pre-process the exam paper HTML to improve DOCX conversion fidelity.

    Transformations applied:
    - Replace CSS grid answer lines with DOCX-compatible underscored lines
    - Replace KaTeX HTML with [EQUATION: <latex>] text fallback
    - Remove page break divs (DOCX handles pagination differently)
    - Simplify .question-figure to simple <img> tags
    - Remove screen-only elements (page-number-indicator, preview-toolbar)
    """
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        # If BeautifulSoup is not available, return HTML as-is
        return html

    soup = BeautifulSoup(html, "lxml")

    # 1. Replace .answer-lines with underscored lines (DOCX-compatible)
    for answer_div in soup.find_all("div", class_="answer-lines"):
        lines = answer_div.find_all("div", class_="answer-line")
        n_lines = len(lines)
        replacement = soup.new_tag("p")
        for _ in range(n_lines):
            line = soup.new_tag("p")
            line.string = "_" * 80
            replacement.insert_after(line)
        answer_div.replace_with(replacement)

    # 2. Replace .answer-grid (boxed grid) with a placeholder paragraph
    for grid in soup.find_all("div", class_="answer-grid"):
        p = soup.new_tag("p")
        p.string = "[Working space]"
        grid.replace_with(p)

    # 3. Replace .annotation-space with a placeholder
    for ann in soup.find_all("div", class_="annotation-space"):
        p = soup.new_tag("p")
        p.string = "[Annotation space]"
        ann.replace_with(p)

    # 4. Replace KaTeX output spans with text fallback
    # KaTeX renders as <span class="katex">...</span>
    for katex_span in soup.find_all("span", class_="katex"):
        text = katex_span.get_text(separator=" ")
        plain = soup.new_tag("span")
        plain.string = f"[EQUATION: {text.strip()}]"
        katex_span.replace_with(plain)

    # 5. Remove screen-only elements
    for cls in ["page-number-indicator", "preview-toolbar", "watermark"]:
        for el in soup.find_all(class_=cls):
            el.decompose()

    # 6. Remove link tags (CSS not needed in DOCX intermediate HTML)
    for link in soup.find_all("link"):
        link.decompose()

    # 7. Remove script tags
    for script in soup.find_all("script"):
        script.decompose()

    return str(soup)


# ---------------------------------------------------------------------------
# pandoc conversion
# ---------------------------------------------------------------------------

def _pandoc_html_to_docx(html: str) -> bytes:
    """Convert HTML to DOCX using pandoc subprocess.

    pandoc must be installed on the system path.
    """
    pandoc_bin = shutil.which("pandoc")
    if pandoc_bin is None:
        raise RuntimeError("pandoc not found on PATH")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as html_file:
        html_file.write(html)
        html_path = Path(html_file.name)

    docx_path = html_path.with_suffix(".docx")

    try:
        result = subprocess.run(
            [
                pandoc_bin,
                str(html_path),
                "--from=html",
                "--to=docx",
                f"--output={docx_path}",
                "--standalone",
            ],
            capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode(errors="replace")
            raise RuntimeError(f"pandoc failed (exit {result.returncode}): {stderr}")

        return docx_path.read_bytes()

    finally:
        try:
            html_path.unlink()
        except OSError:
            pass
        try:
            docx_path.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# html-docx-js fallback (Node.js)
# ---------------------------------------------------------------------------

_HTML_DOCX_JS_SCRIPT = """\
const htmlDocx = require('html-docx-js');
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf-8');
const docx = htmlDocx.asBlob(html, { orientation: 'portrait', margins: { top: 720, bottom: 720, left: 720, right: 720 } });
docx.arrayBuffer().then(buf => {
  process.stdout.write(Buffer.from(buf));
});
"""


def _html_docx_js_html_to_docx(html: str) -> bytes:
    """Convert HTML to DOCX using html-docx-js Node.js subprocess.

    Requires: npm install -g html-docx-js (or local node_modules)
    """
    node_bin = shutil.which("node")
    if node_bin is None:
        raise RuntimeError("node not found on PATH")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as html_file:
        html_file.write(html)
        html_path = Path(html_file.name)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", delete=False
    ) as js_file:
        js_file.write(_HTML_DOCX_JS_SCRIPT)
        js_path = Path(js_file.name)

    try:
        result = subprocess.run(
            [node_bin, str(js_path), str(html_path)],
            capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            stderr = result.stderr.decode(errors="replace")
            raise RuntimeError(f"html-docx-js failed (exit {result.returncode}): {stderr}")

        return result.stdout

    finally:
        try:
            html_path.unlink()
        except OSError:
            pass
        try:
            js_path.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Minimal DOCX fallback (python-docx)
# ---------------------------------------------------------------------------

def _python_docx_fallback(html: str) -> bytes:
    """Last-resort DOCX generation using python-docx.

    Strips all HTML tags and generates a simple plain-text DOCX with
    paragraph structure only. Used when neither pandoc nor html-docx-js
    is available.
    """
    try:
        from docx import Document
        from docx.shared import Cm
    except ImportError:
        raise RuntimeError(
            "python-docx not installed. Install with: pip install python-docx"
        )

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        # Extract text paragraph by paragraph
        paragraphs = []
        for tag in soup.find_all(["p", "h1", "h2", "h3", "h4", "li", "div"]):
            text = tag.get_text(separator=" ", strip=True)
            if text:
                paragraphs.append(text)
    except Exception:
        # Strip HTML tags manually
        import re
        text = re.sub(r"<[^>]+>", " ", html)
        paragraphs = [line.strip() for line in text.split("\n") if line.strip()]

    doc = Document()
    # Set A4 margins
    section = doc.sections[0]
    section.page_width = int(21.0 * 914400 / 25.4)   # 210mm in EMUs
    section.page_height = int(29.7 * 914400 / 25.4)  # 297mm in EMUs

    for para_text in paragraphs:
        doc.add_paragraph(para_text)

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        doc.save(tmp.name)
        tmp_path = Path(tmp.name)

    try:
        return tmp_path.read_bytes()
    finally:
        try:
            tmp_path.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def render_docx(paper: Any, base_url: str = "") -> bytes:
    """Convert a PaperBuild to DOCX bytes.

    The conversion pipeline:
    1. Render paper HTML (non-screen mode, no KaTeX CDN)
    2. Pre-process HTML for DOCX fidelity (simplify CSS elements)
    3. Try pandoc -> html-docx-js -> python-docx fallback in order

    Parameters
    ----------
    paper:
        PaperBuild ORM model or duck-typed stub.
    base_url:
        Base URL for image API endpoints.

    Returns
    -------
    bytes
        DOCX file content.

    Known limitations:
    - Complex CSS grid layouts are replaced with simplified underline text
    - KaTeX equations are replaced with [EQUATION: ...] text fallback
    - Background table colours may be lost
    - Page breaks are approximated
    """
    render_opts = PreviewRenderOptions(
        screen_mode=False,
        include_ms=False,
        interleaved=False,
        katex_cdn=False,
        base_url=base_url,
    )
    raw_html = render_paper_html(paper, render_opts)
    simplified_html = _simplify_html_for_docx(raw_html)

    # Try conversion backends in order
    backends = [
        ("pandoc", _pandoc_html_to_docx),
        ("html-docx-js", _html_docx_js_html_to_docx),
        ("python-docx", _python_docx_fallback),
    ]

    last_error: Optional[Exception] = None
    for name, converter in backends:
        try:
            result = converter(simplified_html)
            if result and len(result) > 100:  # sanity check — non-empty DOCX
                logger.info("DOCX export succeeded using %s backend", name)
                return result
        except Exception as exc:
            logger.warning("DOCX backend %s failed: %s", name, exc)
            last_error = exc

    raise RuntimeError(
        f"All DOCX export backends failed. Last error: {last_error}"
    )
