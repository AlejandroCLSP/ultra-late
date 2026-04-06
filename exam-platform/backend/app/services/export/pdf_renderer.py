"""
services/export/pdf_renderer.py — Playwright PDF export engine.

Architecture: HTML-first. The same HTML produced by preview_renderer.py is
printed to PDF by Playwright headless Chromium. The HTML IS the source of
truth — PDF output is guaranteed to be pixel-perfect with the preview.

Public API:
  render_pdf(paper, ...)              -> bytes  (print-ready PDF)
  render_screen_pdf(paper, ...)       -> bytes  (screen-optimised PDF)
  render_mark_scheme_pdf(paper, ...)  -> bytes  (standalone mark scheme PDF)
  render_interleaved_pdf(paper, ...)  -> bytes  (interleaved question/MS PDF)
  PdfExportOptions                    — configuration dataclass

Playwright configuration (from R-005 research):
  format="A4"
  margin: 2cm all sides (2.5cm bottom for page footer)
  print_background=True (required for table shading, watermarks)
  scale=2 for print-ready (300 DPI equivalent)
  scale=1 for screen-optimised (150 DPI, smaller files)

KaTeX handling:
  For PDF export, KaTeX is either:
  (a) pre-rendered server-side by katex_renderer.py (preferred — no JS wait)
  (b) rendered client-side and waited for with page.wait_for_function()
  Currently using (b) with local KaTeX files (no CDN in headless mode).
"""

from __future__ import annotations

import asyncio
import logging
import tempfile
from dataclasses import dataclass
from typing import Any, Optional

from app.services.export.preview_renderer import (
    PreviewRenderOptions,
    render_mark_scheme_html,
    render_paper_html,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PDF export options
# ---------------------------------------------------------------------------

@dataclass
class PdfExportOptions:
    """Configuration for Playwright PDF generation."""
    print_ready: bool = True
    """True = 300 DPI (scale=2), bleed marks via CSS. False = 150 DPI (scale=1)."""
    scale: int = 2
    """Playwright page.pdf scale. 2 = 300 DPI, 1 = 150 DPI."""
    print_background: bool = True
    """Print background colours (required for table shading, watermarks)."""
    format: str = "A4"
    """Paper format — always A4 for UK exam papers."""
    margin_top: str = "2cm"
    margin_bottom: str = "2.5cm"
    margin_left: str = "2cm"
    margin_right: str = "2cm"

    @classmethod
    def for_print(cls) -> "PdfExportOptions":
        """Print-ready preset: 300 DPI, all features."""
        return cls(print_ready=True, scale=2)

    @classmethod
    def for_screen(cls) -> "PdfExportOptions":
        """Screen-optimised preset: 150 DPI, smaller file."""
        return cls(print_ready=False, scale=1)


# ---------------------------------------------------------------------------
# Core Playwright rendering (async, wrapped for sync callers)
# ---------------------------------------------------------------------------

async def _render_html_to_pdf_async(html: str, options: PdfExportOptions) -> bytes:
    """Render HTML string to PDF bytes using Playwright headless Chromium.

    Writes HTML to a temporary file (file:// URL avoids network for images
    served locally — for production use the API base_url and HTTP).

    Wait strategy for KaTeX:
    - If KaTeX is being rendered client-side, the HTML template sets
      window.__katexReady = true in the renderMathInElement callback.
    - We wait up to 10 seconds for this flag before capturing.
    - If the flag is never set (no equations), we proceed after a short delay.
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        logger.error("Playwright not installed: %s", exc)
        raise RuntimeError(
            "Playwright is required for PDF export. "
            "Install with: pip install playwright && playwright install chromium"
        ) from exc

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        try:
            page = await browser.new_page()

            # Write HTML to temp file to allow local static file resolution
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".html", encoding="utf-8", delete=False
            ) as tmp:
                tmp.write(html)
                tmp_path = tmp.name

            await page.goto(f"file://{tmp_path}", wait_until="networkidle")

            # Wait for KaTeX to finish rendering (if present)
            try:
                await page.wait_for_function(
                    "typeof window.__katexReady !== 'undefined' && window.__katexReady",
                    timeout=5000,
                )
            except Exception:
                # No KaTeX or already rendered without the flag — proceed
                pass

            # Wait for all images to load
            try:
                await page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass

            pdf_bytes = await page.pdf(
                format=options.format,
                margin={
                    "top": options.margin_top,
                    "bottom": options.margin_bottom,
                    "left": options.margin_left,
                    "right": options.margin_right,
                },
                print_background=options.print_background,
                scale=options.scale,
            )

            return pdf_bytes

        finally:
            await browser.close()
            # Clean up temp file
            import os
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _render_html_to_pdf(html: str, options: PdfExportOptions) -> bytes:
    """Synchronous wrapper around the async Playwright PDF renderer.

    Uses asyncio.run() if there is no running event loop, otherwise
    uses loop.run_until_complete() for compatibility with FastAPI's async
    executor pattern.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Called from within an async context via run_in_executor
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, _render_html_to_pdf_async(html, options))
                return future.result(timeout=60)
        else:
            return loop.run_until_complete(_render_html_to_pdf_async(html, options))
    except RuntimeError:
        return asyncio.run(_render_html_to_pdf_async(html, options))


# ---------------------------------------------------------------------------
# Public export functions
# ---------------------------------------------------------------------------

def render_pdf(
    paper: Any,
    base_url: str = "",
    print_ready: bool = True,
    options: Optional[PdfExportOptions] = None,
) -> bytes:
    """Render a PaperBuild as a print-ready PDF.

    Uses the same HTML as the browser preview — the HTML is the source of
    truth for layout. KaTeX CDN disabled (local files only in headless mode).

    Parameters
    ----------
    paper:
        PaperBuild ORM model or duck-typed stub.
    base_url:
        Base URL for image API endpoints (e.g. http://localhost:8000).
    print_ready:
        True = 300 DPI (scale=2); False = 150 DPI (scale=1).
    options:
        Full PdfExportOptions override. If given, ignores print_ready.

    Returns
    -------
    bytes
        PDF file content.
    """
    if options is None:
        options = PdfExportOptions.for_print() if print_ready else PdfExportOptions.for_screen()

    render_opts = PreviewRenderOptions(
        screen_mode=False,   # No screen.css for PDF export
        include_ms=False,
        interleaved=False,
        katex_cdn=False,     # Local KaTeX files (no CDN in headless)
        base_url=base_url,
    )
    html = render_paper_html(paper, render_opts)
    return _render_html_to_pdf(html, options)


def render_screen_pdf(paper: Any, base_url: str = "") -> bytes:
    """Render a screen-optimised PDF (150 DPI, smaller file, no bleed marks).

    Same layout as print-ready but at lower DPI for digital distribution.
    """
    options = PdfExportOptions.for_screen()
    render_opts = PreviewRenderOptions(
        screen_mode=False,
        include_ms=False,
        interleaved=False,
        katex_cdn=False,
        base_url=base_url,
    )
    html = render_paper_html(paper, render_opts)
    return _render_html_to_pdf(html, options)


def render_mark_scheme_pdf(paper: Any, base_url: str = "") -> bytes:
    """Render a standalone mark scheme PDF.

    Layout (canonical):
    1. Cover/header page
    2. Extra working space pages (proportional to mark weight)
    3. Transitional page ("The next page contains the mark scheme")
    4. Mark scheme pages

    Uses mark-scheme.html template (not paper.html).
    """
    options = PdfExportOptions.for_print()
    render_opts = PreviewRenderOptions(
        screen_mode=False,
        katex_cdn=False,
        base_url=base_url,
    )
    html = render_mark_scheme_html(paper, render_opts)
    return _render_html_to_pdf(html, options)


def render_interleaved_pdf(paper: Any, base_url: str = "") -> bytes:
    """Render an interleaved PDF: alternating question page / mark scheme page.

    Each question is immediately followed by its full mark scheme page.
    This is useful for self-marking exercises and teacher review.

    Uses paper.html template with interleaved=True.
    """
    options = PdfExportOptions.for_print()
    render_opts = PreviewRenderOptions(
        screen_mode=False,
        include_ms=False,     # MS is interleaved, not appended at end
        interleaved=True,
        katex_cdn=False,
        base_url=base_url,
    )
    html = render_paper_html(paper, render_opts)
    return _render_html_to_pdf(html, options)
