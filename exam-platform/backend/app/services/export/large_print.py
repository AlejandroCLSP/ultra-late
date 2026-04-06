"""
services/export/large_print.py — Large print PDF export variant.

Implements the first concrete AccessibilityVariant: large print.

UK exam accessibility modifications (per JCQ guidelines):
  - Font size: 18pt minimum (standard 11-12pt)
  - Line spacing: 1.5 minimum (standard 1.45)
  - Margins: 2.5cm (standard 2cm)
  - Answer lines: 24pt height (standard 12-14pt)
  - Images: max-width 100%, height auto (proportionally scaled)
  - Text alignment: left only (no justified text)
  - Question numbers: bold (font-weight 700)
  - MCQ option spacing: enlarged gap between options

Public API:
  render_large_print_pdf(paper, base_url="") -> bytes
  LargePrintVariant                          — AccessibilityVariant subclass
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.services.export.accessibility_base import AccessibilityVariant
from app.services.export import pdf_renderer as _pdf_renderer
from app.services.export.pdf_renderer import PdfExportOptions

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Template directory
# ---------------------------------------------------------------------------

_TEMPLATE_DIR = Path(__file__).resolve().parents[4] / "templates" / "export"

_ENV = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

# ---------------------------------------------------------------------------
# Large print PDF export options (enlarged margins)
# ---------------------------------------------------------------------------

_LARGE_PRINT_OPTIONS = PdfExportOptions(
    print_ready=True,
    scale=2,
    print_background=True,
    format="A4",
    margin_top="2.5cm",      # Standard is 2cm
    margin_bottom="3cm",     # Extra bottom for page footer
    margin_left="2.5cm",     # Standard is 2cm
    margin_right="2.5cm",    # Standard is 2cm
)

# ---------------------------------------------------------------------------
# LargePrintVariant
# ---------------------------------------------------------------------------

@AccessibilityVariant.register
class LargePrintVariant(AccessibilityVariant):
    """Large print accessibility variant for UK exam papers.

    Applies the full set of JCQ large print modifications:
    font size 18pt, line spacing 1.5, margins 2.5cm, enlarged answer spaces,
    proportionally scaled images, left-aligned text, bold question numbers.
    """

    def get_variant_name(self) -> str:
        return "large_print"

    def get_template(self) -> str:
        return "large-print.html"

    def get_css_overrides(self) -> str:
        """Return the large print CSS overrides as a string.

        Reads the large-print.css file from the templates directory.
        Returns an empty string with a warning if the file does not exist.
        """
        css_path = _TEMPLATE_DIR / "styles" / "large-print.css"
        if css_path.exists():
            return css_path.read_text(encoding="utf-8")
        logger.warning(
            "large-print.css not found at %s — large print CSS overrides will be missing",
            css_path,
        )
        return (
            "/* large-print.css not found */\n"
            "html, body { font-size: 18pt !important; line-height: 1.5 !important; "
            "text-align: left !important; }\n"
            "@page { margin: 2.5cm !important; }\n"
            ".large-print-answer-line { height: 24pt !important; }\n"
            "img { max-width: 100%; height: auto; }\n"
            ".large-print-question-num { font-weight: 700; }\n"
        )

    def render(self, paper: Any, base_url: str = "") -> bytes:
        """Render a PaperBuild to a large print PDF.

        See render_large_print_pdf() for full documentation.
        """
        return render_large_print_pdf(paper, base_url=base_url)


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def render_large_print_pdf(paper: Any, base_url: str = "") -> bytes:
    """Render a PaperBuild as a large print PDF.

    Uses the large-print.html template and enlarged CSS overrides.
    The same content as the standard paper but with:
      - 18pt font
      - 1.5 line spacing
      - 2.5cm margins
      - Enlarged answer lines (24pt height)
      - Proportionally scaled images
      - Left-aligned text only
      - Bold question numbers

    Parameters
    ----------
    paper:
        PaperBuild instance (ORM or duck-typed stub).
    base_url:
        Base URL for image/equation API endpoints.

    Returns
    -------
    bytes
        Large print PDF file content.
    """
    logger.info(
        "Rendering large print PDF for paper id=%s title=%r",
        getattr(paper, "id", "?"),
        getattr(paper, "title", "?"),
    )

    # Render HTML from large-print template
    html = _render_large_print_html(paper, base_url=base_url)

    # Render to PDF with enlarged margins (via module reference for testability)
    pdf_bytes = _pdf_renderer._render_html_to_pdf(html, _LARGE_PRINT_OPTIONS)

    logger.info(
        "Large print PDF complete: %d bytes for paper id=%s",
        len(pdf_bytes),
        getattr(paper, "id", "?"),
    )
    return pdf_bytes


def _render_large_print_html(paper: Any, base_url: str = "") -> str:
    """Render the large-print.html Jinja2 template to an HTML string.

    Prepares the template context using the same pattern as preview_renderer.py.
    """
    template = _ENV.get_template("large-print.html")

    # Build sections context (same structure as preview_renderer)
    sections_ctx = _build_sections_context(paper)

    html = template.render(
        paper=paper,
        sections=sections_ctx,
        base_url=base_url,
        large_print=True,
        screen_mode=False,
        katex_cdn=False,
    )
    return html


def _build_sections_context(paper: Any) -> list[Any]:
    """Extract sections from paper in a template-safe format.

    Handles both ORM objects and duck-typed SimpleNamespace stubs.
    """
    sections = getattr(paper, "sections", []) or []
    return sections
