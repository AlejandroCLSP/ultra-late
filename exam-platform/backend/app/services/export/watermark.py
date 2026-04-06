"""
services/export/watermark.py — Watermark and header/footer branding service.

Public API:
  WatermarkOption                                           — enum of watermark options
  resolve_watermark_text(paper, watermark_config) -> str   — resolve final watermark text
  apply_watermark(html, paper, watermark_config)  -> str   — inject watermark into HTML
  apply_header_footer(html, branding_config)      -> str   — inject header/footer CSS/HTML

Architecture: HTML-first.  Watermarks are rendered as CSS diagonal overlays
on the page (``position: fixed; transform: rotate(-45deg)``), not as PDF
annotations.  This means they print correctly in Playwright and appear in
both screen preview and PDF export without any PDF library dependency.

The watermark is injected by:
  1. Adding a ``<style>`` block with the watermark CSS rules.
  2. Adding a ``<div class="watermark-overlay">`` element immediately after
     ``<body>``.

Header/footer branding is injected via:
  1. A ``<style>`` block with ``@page`` margin-box rules for footer.
  2. A ``<div class="paper-header">`` element at the top of the paper wrapper.
"""

from __future__ import annotations

import enum
import re
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Watermark option enum
# ---------------------------------------------------------------------------

class WatermarkOption(str, enum.Enum):
    """Enumeration of supported watermark options."""

    NONE = "none"
    DRAFT = "DRAFT"
    MOCK_EXAM = "MOCK EXAM"
    NOT_FOR_DISTRIBUTION = "NOT FOR DISTRIBUTION"
    CONFIDENTIAL = "CONFIDENTIAL"
    SCHOOL_NAME = "school_name"
    CUSTOM = "custom"


# ---------------------------------------------------------------------------
# CSS for the diagonal watermark overlay
# ---------------------------------------------------------------------------

_WATERMARK_CSS_TEMPLATE = """
<style id="watermark-style">
/* Watermark overlay — printed on every page via CSS fixed positioning.
   Playwright prints fixed elements on each page, giving a true per-page
   watermark without PDF annotations. */
.watermark-overlay {{
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%) rotate(-45deg);
  font-size: 72pt;
  font-weight: 900;
  font-family: "Helvetica Neue", Arial, sans-serif;
  color: rgba(0, 0, 0, 0.08);
  white-space: nowrap;
  pointer-events: none;
  z-index: 9999;
  user-select: none;
  -webkit-user-select: none;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}}
@media print {{
  .watermark-overlay {{
    position: fixed;
    top: 50%;
    left: 50%;
    color: rgba(0, 0, 0, 0.07);
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
}}
</style>
"""

_WATERMARK_DIV_TEMPLATE = '<div class="watermark-overlay" aria-hidden="true">{text}</div>'


# ---------------------------------------------------------------------------
# CSS for header / footer branding
# ---------------------------------------------------------------------------

_HEADER_FOOTER_CSS_TEMPLATE = """
<style id="header-footer-style">
/* =========================================================================
   Header branding — institution name/logo above paper wrapper
   ========================================================================= */
.paper-header {{
  width: 100%;
  padding: 8pt 0 6pt 0;
  border-bottom: 1pt solid #ccc;
  margin-bottom: 10pt;
  display: flex;
  align-items: center;
  justify-content: {header_align};
  font-size: 9pt;
  font-family: "Helvetica Neue", Arial, sans-serif;
  color: #333;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}
.paper-header img {{
  max-height: 28pt;
  max-width: 80pt;
  margin-right: 6pt;
}}
@media print {{
  .paper-header {{
    position: running(pageHeader);
  }}
}}

/* =========================================================================
   Footer branding — page number + paper title + confidentiality note
   ========================================================================= */
@page {{
  @bottom-left {{
    content: {footer_left_content};
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8pt;
    color: #555;
  }}
  @bottom-right {{
    content: {footer_right_content};
    font-family: "Helvetica Neue", Arial, sans-serif;
    font-size: 8pt;
    color: #555;
  }}
}}
</style>
"""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _inject_after_body_open(html: str, content: str) -> str:
    """Insert ``content`` immediately after the opening ``<body>`` tag.

    Falls back to prepending to the full string if no ``<body>`` tag found.
    """
    match = re.search(r"(<body[^>]*>)", html, re.IGNORECASE)
    if match:
        pos = match.end()
        return html[:pos] + "\n" + content + html[pos:]
    return content + html


def _inject_before_body_close(html: str, content: str) -> str:
    """Insert ``content`` immediately before the closing ``</body>`` tag."""
    match = re.search(r"(</body\s*>)", html, re.IGNORECASE)
    if match:
        pos = match.start()
        return html[:pos] + content + "\n" + html[pos:]
    return html + content


def _inject_before_head_close(html: str, content: str) -> str:
    """Insert ``content`` immediately before ``</head>``."""
    match = re.search(r"(</head\s*>)", html, re.IGNORECASE)
    if match:
        pos = match.start()
        return html[:pos] + content + "\n" + html[pos:]
    # No </head>: inject at top
    return content + html


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def resolve_watermark_text(
    paper: Any,
    watermark_config: Optional[dict],
) -> Optional[str]:
    """Resolve the final watermark text string for a paper.

    Priority order:
    1. Explicit ``watermark_config`` option (if provided):
       - NONE   → None (suppress)
       - DRAFT  → "DRAFT"
       - MOCK_EXAM → "MOCK EXAM"
       - NOT_FOR_DISTRIBUTION → "NOT FOR DISTRIBUTION"
       - CONFIDENTIAL → "CONFIDENTIAL"
       - SCHOOL_NAME → institution_name from cover_page_config
       - CUSTOM → watermark_config["custom_text"] (or None if empty)
    2. paper.watermark_text (legacy field, used when no config provided)
    3. Auto-rule: Draft status → "DRAFT", Final → None

    Parameters
    ----------
    paper:
        PaperBuild ORM instance or duck-typed stub.
    watermark_config:
        Dict with optional keys: "option" (WatermarkOption value),
        "custom_text" (str, used when option=CUSTOM).
        None means fall back to auto-rules.

    Returns
    -------
    Optional[str]
        The watermark text string, or None for no watermark.
    """
    # --- Explicit config provided ---
    if watermark_config is not None:
        option_str = watermark_config.get("option")
        if option_str is None:
            # Config provided but no option key — fall through to auto rules
            pass
        else:
            try:
                option = WatermarkOption(option_str)
            except ValueError:
                option = WatermarkOption.NONE

            if option == WatermarkOption.NONE:
                return None
            if option == WatermarkOption.DRAFT:
                return "DRAFT"
            if option == WatermarkOption.MOCK_EXAM:
                return "MOCK EXAM"
            if option == WatermarkOption.NOT_FOR_DISTRIBUTION:
                return "NOT FOR DISTRIBUTION"
            if option == WatermarkOption.CONFIDENTIAL:
                return "CONFIDENTIAL"
            if option == WatermarkOption.SCHOOL_NAME:
                cfg = getattr(paper, "cover_page_config", None) or {}
                institution = cfg.get("institution_name") if isinstance(cfg, dict) else None
                return institution or None
            if option == WatermarkOption.CUSTOM:
                text = watermark_config.get("custom_text", "")
                return text or None

    # --- Legacy watermark_text field ---
    legacy = getattr(paper, "watermark_text", None)
    if legacy:
        return str(legacy)

    # --- Auto-rules based on status ---
    status = getattr(paper, "status", "Draft")
    if str(status).lower() in ("draft",):
        return "DRAFT"

    return None


def apply_watermark(
    html: str,
    paper: Any,
    watermark_config: Optional[dict],
) -> str:
    """Inject a CSS diagonal watermark overlay into an HTML document.

    The watermark is rendered as a ``position: fixed`` element with
    ``transform: rotate(-45deg)`` so it appears on every printed page.
    No PDF annotations are used.

    Parameters
    ----------
    html:
        Complete HTML document string.
    paper:
        PaperBuild ORM instance or duck-typed stub.
    watermark_config:
        Dict with watermark option settings, or None (uses auto-rules).

    Returns
    -------
    str
        HTML document with watermark CSS and overlay div injected.
    """
    text = resolve_watermark_text(paper, watermark_config)
    if not text:
        return html

    # Inject CSS into <head>
    css = _WATERMARK_CSS_TEMPLATE
    html = _inject_before_head_close(html, css)

    # Inject watermark div after <body>
    wm_div = _WATERMARK_DIV_TEMPLATE.format(text=text)
    html = _inject_after_body_open(html, wm_div)

    return html


def apply_header_footer(
    html: str,
    branding_config: dict,
) -> str:
    """Inject header/footer branding into an HTML document.

    Header: institution name (and optionally logo) displayed above the
    paper wrapper, configurable alignment (left / center / right).

    Footer: injected via CSS ``@page`` margin-box rules:
      - ``@bottom-left``  — paper title or confidentiality note
      - ``@bottom-right`` — page number (``counter(page)``)

    These rules work with Playwright's headless Chromium print pipeline.

    Parameters
    ----------
    html:
        Complete HTML document string.
    branding_config:
        Dict with optional keys:
          header_show (bool)              — include header element
          header_institution_name (str)   — text for header
          header_institution_logo_url     — img src for header logo
          header_alignment (str)          — "left" | "center" | "right"
          footer_show (bool)              — include footer CSS
          footer_show_page_number (bool)  — show page/pages counter
          footer_paper_title (str)        — paper title in footer
          footer_confidentiality_note (str) — note in footer left

    Returns
    -------
    str
        HTML document with header/footer injected.
    """
    header_show = branding_config.get("header_show", False)
    footer_show = branding_config.get("footer_show", False)

    if not header_show and not footer_show:
        return html

    # ---- Build CSS ----
    header_align = branding_config.get("header_alignment", "left")
    if header_align not in ("left", "center", "right"):
        header_align = "left"
    css_align_map = {"left": "flex-start", "center": "center", "right": "flex-end"}
    css_align = css_align_map[header_align]

    # Footer CSS @page content strings
    foot_left_parts: list[str] = []
    conf_note = branding_config.get("footer_confidentiality_note", "")
    paper_title = branding_config.get("footer_paper_title", "")
    if paper_title:
        foot_left_parts.append(f'"{paper_title}"')
    if conf_note:
        if foot_left_parts:
            foot_left_parts.append('" — "')
        foot_left_parts.append(f'"{conf_note}"')
    footer_left_content = " ".join(foot_left_parts) if foot_left_parts else '""'

    show_page_num = branding_config.get("footer_show_page_number", True)
    if show_page_num:
        footer_right_content = 'counter(page) " of " counter(pages)'
    else:
        footer_right_content = '""'

    css = _HEADER_FOOTER_CSS_TEMPLATE.format(
        header_align=css_align,
        footer_left_content=footer_left_content,
        footer_right_content=footer_right_content,
    )
    html = _inject_before_head_close(html, css)

    # ---- Build header div ----
    if header_show:
        inst_name = branding_config.get("header_institution_name", "")
        logo_url = branding_config.get("header_institution_logo_url", "")
        logo_b64 = branding_config.get("header_institution_logo_b64", "")
        logo_mime = branding_config.get("header_institution_logo_mime", "png")

        header_parts: list[str] = ['<div class="paper-header">']
        if logo_b64:
            header_parts.append(
                f'<img src="data:image/{logo_mime};base64,{logo_b64}" '
                f'alt="{inst_name or "Institution"} logo">'
            )
        elif logo_url:
            header_parts.append(
                f'<img src="{logo_url}" alt="{inst_name or "Institution"} logo">'
            )
        if inst_name:
            header_parts.append(f'<span class="header-institution-name">{inst_name}</span>')
        header_parts.append("</div>")

        header_html = "\n".join(header_parts)
        html = _inject_after_body_open(html, header_html)

    return html
