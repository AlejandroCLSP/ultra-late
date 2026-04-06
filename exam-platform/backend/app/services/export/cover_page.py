"""
services/export/cover_page.py — Cover page generation service.

Public API:
  render_cover_page(paper, variant, screen_mode, base_url) -> str (HTML)
  get_default_instructions(variant)                        -> str (HTML)
  DEFAULT_INSTRUCTIONS_GCSE                                — str constant
  DEFAULT_INSTRUCTIONS_A_LEVEL                             — str constant
  DEFAULT_INSTRUCTIONS_MCQ                                 — str constant
  TEMPLATE_VARIANTS                                        — list[dict]

The cover page is rendered as a self-contained HTML fragment that is either:
  1. Served standalone for preview (screen_mode=True adds screen.css)
  2. Prepended to the full paper HTML by preview_renderer.py / pdf_renderer.py

Architecture: HTML-first.  The template lives in
  templates/export/cover-page.html  (Jinja2).
All field values come from paper.cover_page_config (JSON dict) with
fallback to top-level PaperBuild fields.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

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
# Default instructions constants (UK exam standard)
# ---------------------------------------------------------------------------

DEFAULT_INSTRUCTIONS_GCSE: str = (
    "<ul>"
    "<li>Answer <strong>ALL</strong> questions.</li>"
    "<li>Write your answers in the spaces provided.</li>"
    "<li>Write in <strong>black ink</strong>. Pencil may only be used for diagrams.</li>"
    "<li>Do <strong>not</strong> use correction fluid.</li>"
    "<li>At the end of the examination, hand in this question paper.</li>"
    "<li>The marks for each question are shown in brackets.</li>"
    "</ul>"
)

DEFAULT_INSTRUCTIONS_A_LEVEL: str = (
    "<ul>"
    "<li>Answer <strong>ALL</strong> questions in Section A and the required questions "
    "in Section B.</li>"
    "<li>Write your answers in the spaces provided.</li>"
    "<li>Write in <strong>black ink</strong>.</li>"
    "<li>Do <strong>not</strong> use correction fluid.</li>"
    "<li>Show all working where required. Marks may be awarded for method even if the "
    "final answer is incorrect.</li>"
    "<li>The marks for each question are shown in brackets.</li>"
    "</ul>"
)

DEFAULT_INSTRUCTIONS_MCQ: str = (
    "<ul>"
    "<li>Answer <strong>ALL</strong> questions.</li>"
    "<li>For each question choose the answer you think is best and mark your choice "
    "clearly on the answer sheet.</li>"
    "<li>Use a <strong>pencil</strong> for the multiple choice answer sheet.</li>"
    "<li>If you change your mind, erase your first answer completely.</li>"
    "<li>Each correct answer scores <strong>1 mark</strong>. No marks are deducted for "
    "incorrect answers.</li>"
    "</ul>"
)

DEFAULT_INSTRUCTIONS_CUSTOM: str = (
    "<ul>"
    "<li>Answer all questions in the spaces provided.</li>"
    "<li>Write in black ink.</li>"
    "<li>The marks for each question are shown in brackets.</li>"
    "</ul>"
)


# ---------------------------------------------------------------------------
# Template variants catalogue
# ---------------------------------------------------------------------------

TEMPLATE_VARIANTS: list[dict] = [
    {
        "key": "gcse_standard",
        "label": "GCSE Standard",
        "description": "Standard GCSE cover page with tier row, candidate box, and full instructions.",
    },
    {
        "key": "a_level_standard",
        "label": "A Level / AS Level Standard",
        "description": "A Level / AS Level cover page without tier row; extended instructions.",
    },
    {
        "key": "multiple_choice",
        "label": "Multiple Choice Paper",
        "description": "Compact cover page for MCQ papers with pencil / answer sheet instructions.",
    },
    {
        "key": "custom",
        "label": "Custom",
        "description": "Minimal scaffold — all fields optional. Suitable for bespoke layouts.",
    },
]

_DEFAULT_INSTRUCTIONS_BY_VARIANT: dict[str, str] = {
    "gcse_standard": DEFAULT_INSTRUCTIONS_GCSE,
    "a_level_standard": DEFAULT_INSTRUCTIONS_A_LEVEL,
    "multiple_choice": DEFAULT_INSTRUCTIONS_MCQ,
    "custom": DEFAULT_INSTRUCTIONS_CUSTOM,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_default_instructions(variant: str) -> str:
    """Return the default HTML instructions block for a cover page variant.

    Parameters
    ----------
    variant:
        One of "gcse_standard", "a_level_standard", "multiple_choice", "custom".
        Unknown values fall back to "gcse_standard".

    Returns
    -------
    str
        HTML string (an <ul> list) safe for insertion into the instructions box.
    """
    return _DEFAULT_INSTRUCTIONS_BY_VARIANT.get(variant, DEFAULT_INSTRUCTIONS_GCSE)


def render_cover_page(
    paper: Any,
    variant: Optional[str] = None,
    screen_mode: bool = False,
    base_url: str = "",
) -> str:
    """Render a cover page HTML document from a PaperBuild.

    Parameters
    ----------
    paper:
        A PaperBuild ORM instance or duck-typed stub.  Must expose:
        .title, .subject, .qualification_level, .tier, .date,
        .duration_minutes, .total_marks, .board_attribution,
        .instructions, .status, .cover_page_config (dict or None).
    variant:
        Template variant key.  Falls back to cfg["variant"] or "gcse_standard".
    screen_mode:
        When True the rendered HTML includes screen.css for browser preview.
    base_url:
        Prefix for static file URLs (e.g. "/api" or "").

    Returns
    -------
    str
        Complete HTML document string.
    """
    cfg: dict = {}
    raw_cfg = getattr(paper, "cover_page_config", None)
    if isinstance(raw_cfg, dict):
        cfg = raw_cfg
    # Phase 12: show_time_estimate + time_estimate_minutes can be set in
    # cover_page_config to display an estimated completion time on the cover.
    # Example: {"show_time_estimate": true, "time_estimate_minutes": 45,
    #           "time_estimate_note": "approximate"}

    # Resolve variant: explicit arg > cfg key > "gcse_standard"
    resolved_variant = variant or cfg.get("variant") or "gcse_standard"

    template = _ENV.get_template("cover-page.html")
    html = template.render(
        paper=paper,
        cfg=cfg,
        template_variant=resolved_variant,
        screen_mode=screen_mode,
        base_url=base_url,
    )
    return html
