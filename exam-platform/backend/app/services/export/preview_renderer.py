"""
services/export/preview_renderer.py — Render PaperBuild -> HTML string.

This is the canonical source of truth for exam paper layout. The HTML
produced here is used by:
  - The browser preview (served directly with screen.css applied)
  - Playwright PDF export (printed to PDF with print.css only)
  - DOCX export (converted from this HTML)

Architecture: HTML-first rendering. The template files in
`templates/export/` define all layout. This module uses Jinja2 to render
those templates with PaperBuild data.

Public API:
  render_paper_html(paper, options)       -> str (full paper HTML)
  render_mark_scheme_html(paper, options) -> str (standalone mark scheme HTML)
  compute_extra_space_pages(paper)        -> list[ExtraSpacePage]
  PreviewRenderOptions                    — dataclass for rendering configuration
  ExtraSpacePage                          — dataclass for extra working space page
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from app.constants.answer_space import (
    CALCULATION_SPACE_TYPE,
    DIAGRAM_ANNOTATION_SPACE,
    EXTENDED_WRITING_FULL_PAGE_THRESHOLD,
    LINES_PER_MARK_STRUCTURED,
    MCQ_ANSWER_SPACE,
)
from app.services.export.watermark import apply_watermark, apply_header_footer

# ---------------------------------------------------------------------------
# Template directory — relative to this file, go up to exam-platform root
# ---------------------------------------------------------------------------

_TEMPLATE_DIR = (
    Path(__file__).resolve().parents[4] / "templates" / "export"
)

# ---------------------------------------------------------------------------
# Jinja2 environment
# ---------------------------------------------------------------------------

_ENV = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


# ---------------------------------------------------------------------------
# Public dataclasses
# ---------------------------------------------------------------------------

@dataclass
class PreviewRenderOptions:
    """Configuration for HTML rendering."""
    screen_mode: bool = True
    """When True, include screen.css for browser preview chrome."""
    include_ms: bool = False
    """When True, include mark scheme pages at end of paper."""
    interleaved: bool = False
    """When True, render mark scheme inline after each question."""
    katex_cdn: bool = True
    """When True (screen_mode only), load KaTeX from CDN. False = local files."""
    base_url: str = ""
    """Base URL prefix for static files and image API endpoints."""


@dataclass
class ExtraSpacePage:
    """Represents one extra working space page at the end of the question section."""
    question_number: int
    """The 1-indexed question number this extra space relates to."""
    line_count: int
    """Number of ruled answer lines on this extra space page."""
    question_type: str = "Structured"
    """Question type driving the space allocation."""


# ---------------------------------------------------------------------------
# Answer space rendering helpers
# ---------------------------------------------------------------------------

# Roughly 30 ruled lines fit on one A4 page (within 2cm margins)
_LINES_PER_PAGE: int = 30

# Minimum lines for any question that gets answer space
_MIN_LINES: int = 4


def _answer_space_lines(marks: int, question_type: str) -> int:
    """Return the number of ruled answer lines for a given question type and mark count.

    MCQ returns 0 (no lines).
    Calculation returns 0 (uses grid, not lines).
    DiagramBased returns 0 (uses annotation space, not lines).
    Structured / ExtendedWriting uses the LINES_PER_MARK_STRUCTURED heuristic.
    """
    qtype = question_type.lower().replace("_", "").replace(" ", "")
    if qtype == "mcq" or MCQ_ANSWER_SPACE is None and qtype == "mcq":
        return 0
    if qtype == "calculation":
        return 0
    if qtype in ("diagrambased",):
        return 0
    if qtype in ("extendedwriting", "extended_writing"):
        if marks >= EXTENDED_WRITING_FULL_PAGE_THRESHOLD:
            return _LINES_PER_PAGE  # full page
        return max(_MIN_LINES, marks * LINES_PER_MARK_STRUCTURED)
    # Structured, DataResponse, default
    return max(_MIN_LINES, marks * LINES_PER_MARK_STRUCTURED)


def _grid_height_mm(marks: int) -> int:
    """Return the boxed grid height in mm for calculation questions."""
    # Each mark gets ~15mm of grid space; minimum 40mm
    return max(40, marks * 15)


def _annotation_size(marks: int) -> str:
    """Return the annotation space CSS class for diagram-based questions."""
    if marks >= EXTENDED_WRITING_FULL_PAGE_THRESHOLD:
        return "full-page"
    if marks >= 4:
        return "half-page"
    return "quarter-page"


def _render_answer_space_html(marks: int, question_type: str, override: Any) -> str:
    """Return an HTML fragment for the answer space of a question.

    Parameters
    ----------
    marks:
        Number of marks allocated to the question / sub-part.
    question_type:
        Question type string (e.g. "MCQ", "Calculation", "Structured").
    override:
        answer_space_override dict from PaperQuestion — may specify a custom
        line_count or space_type.
    """
    qtype = question_type.lower().replace("_", "").replace(" ", "")

    # Apply override if present
    if isinstance(override, dict):
        if "line_count" in override:
            lines = int(override["line_count"])
            return _ruled_lines_html(lines)
        if "space_type" in override:
            qtype = override["space_type"].lower()

    if qtype == "mcq":
        return ""  # No answer space for MCQ

    if qtype == "calculation":
        h = override.get("grid_height_mm", _grid_height_mm(marks)) if isinstance(override, dict) else _grid_height_mm(marks)
        return f'<div class="answer-grid" style="height:{h}mm;" aria-label="Working area"></div>'

    if qtype in ("diagrambased",):
        size = _annotation_size(marks)
        return f'<div class="annotation-space {size}" aria-label="Answer space"></div>'

    # Ruled lines (structured / extended writing / default)
    line_count = _answer_space_lines(marks, question_type)
    if line_count == 0:
        return ""
    return _ruled_lines_html(line_count)


def _ruled_lines_html(count: int) -> str:
    """Return HTML for ``count`` ruled answer lines."""
    lines = '\n'.join('<div class="answer-line" aria-hidden="true"></div>' for _ in range(count))
    return f'<div class="answer-lines">\n{lines}\n</div>'


# ---------------------------------------------------------------------------
# Mark scheme rendering helper (reused in both paper.html and mark-scheme.html)
# ---------------------------------------------------------------------------

def _render_ms_question_html(question_number: int, question: Any, marks: int) -> str:
    """Return HTML fragment for a single question's mark scheme entry."""
    ms = getattr(question, "mark_scheme", None)
    if ms is None:
        return ""

    parts = [
        f'<div class="mark-scheme-question no-break" id="ms-q{question_number}">',
        f'  <div class="mark-scheme-question-number">',
        f'    Question {question_number} [{marks} marks]',
        f'  </div>',
    ]

    stem = getattr(question, "stem_text", "")
    if stem:
        snippet = stem[:120] + ("…" if len(stem) > 120 else "")
        parts.append(
            f'  <div style="font-size:9.5pt;color:#444;font-style:italic;'
            f'margin-bottom:6pt;">{snippet}</div>'
        )

    # Level-based mark scheme
    levels = getattr(ms, "levels", None)
    points = getattr(ms, "points", None)
    text = getattr(ms, "text", None)
    examiner_notes = getattr(ms, "examiner_notes", None)
    ao_annotations = getattr(ms, "ao_annotations", None)

    if levels:
        rows = "\n".join(
            f'<tr><td>{lvl["level"]}</td><td>{lvl["marks"]}</td>'
            f'<td>{lvl["descriptor"]}</td></tr>'
            for lvl in levels
        )
        parts.append(
            '<table class="mark-scheme-level-table">'
            '<thead><tr><th>Level</th><th>Marks</th><th>Descriptor</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
        )
        if ao_annotations:
            anno = " ".join(f'<span style="margin-right:10pt;">{a}</span>' for a in ao_annotations)
            parts.append(f'<div style="margin-top:6pt;font-size:9pt;color:#444;">{anno}</div>')

    elif points:
        parts.append('<div class="mark-scheme-points">')
        for pt in points:
            pt_marks = pt.get("marks", "") if isinstance(pt, dict) else getattr(pt, "marks", "")
            pt_text = pt.get("text", "") if isinstance(pt, dict) else getattr(pt, "text", "")
            alloc = f'<span class="mark-scheme-allocation">[{pt_marks}]</span>' if pt_marks else ""
            parts.append(
                f'  <div class="mark-scheme-point">'
                f'    <span class="mark-scheme-bullet">•</span>'
                f'    <span class="mark-scheme-text">{pt_text}</span>'
                f'    {alloc}'
                f'  </div>'
            )
        parts.append('</div>')

    elif text:
        parts.append(f'<div style="font-size:10.5pt;line-height:1.5;">{text}</div>')
    else:
        parts.append(
            '<div style="font-size:9.5pt;color:#888;font-style:italic;">'
            'Mark scheme not available.</div>'
        )

    if examiner_notes:
        parts.append(
            f'<div style="margin-top:6pt;padding:6pt 8pt;background:#f8f8f8;'
            f'border-left:3pt solid #ccc;font-size:9.5pt;color:#333;">'
            f'<strong>Examiner notes:</strong> {examiner_notes}</div>'
        )

    parts.append("</div>")  # end mark-scheme-question
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Jinja2 global functions (registered as globals on the env)
# ---------------------------------------------------------------------------

def _jinja_render_answer_space(marks: int, qtype: str, override: Any) -> Markup:
    """Jinja2 global: render answer space HTML, mark as safe."""
    return Markup(_render_answer_space_html(marks, qtype, override))


def _jinja_render_ms_question(q_num: int, q: Any, marks: int) -> Markup:
    """Jinja2 global: render single MS question HTML, mark as safe."""
    return Markup(_render_ms_question_html(q_num, q, marks))


_ENV.globals["_render_answer_space"] = _jinja_render_answer_space
_ENV.globals["_render_ms_question"] = _jinja_render_ms_question


# ---------------------------------------------------------------------------
# Extra working space calculation
# ---------------------------------------------------------------------------

def compute_extra_space_pages(paper: Any) -> list[ExtraSpacePage]:
    """Compute the extra working space pages for a PaperBuild.

    Extra working space pages appear after the question section and before the
    transitional page. Questions that are heavy on marks (calculation, extended
    writing, high-mark structured) get proportionally more extra space.

    Rules:
    - MCQ questions: no extra space page
    - Calculation questions: always get extra space (boxed grid on extra page)
    - Questions >= EXTENDED_WRITING_FULL_PAGE_THRESHOLD marks: one extra page
    - Structured questions >= 4 marks: proportional extra lines
    """
    extra_pages: list[ExtraSpacePage] = []
    q_counter = 1

    for section in (paper.sections or []):
        for pq in (section.questions or []):
            q = getattr(pq, "question", pq)
            qtype = getattr(q, "question_type", "Structured").lower().replace("_", "")
            marks = int(getattr(pq, "effective_marks", getattr(pq, "custom_marks", None) or 1))

            if qtype == "mcq":
                q_counter += 1
                continue

            extra_lines = 0

            if qtype == "calculation":
                # Always get an extra working page
                extra_lines = _LINES_PER_PAGE

            elif qtype in ("extendedwriting",):
                if marks >= EXTENDED_WRITING_FULL_PAGE_THRESHOLD:
                    extra_lines = _LINES_PER_PAGE
                elif marks >= 4:
                    extra_lines = min(marks * 4, _LINES_PER_PAGE)

            elif qtype in ("structured", "dataresponse", "diagrambased"):
                if marks >= 6:
                    extra_lines = min(marks * 3, _LINES_PER_PAGE)

            if extra_lines > 0:
                extra_pages.append(
                    ExtraSpacePage(
                        question_number=q_counter,
                        line_count=extra_lines,
                        question_type=qtype,
                    )
                )

            q_counter += 1

    return extra_pages


# ---------------------------------------------------------------------------
# Main render functions
# ---------------------------------------------------------------------------

def render_paper_html(paper: Any, options: Optional[PreviewRenderOptions] = None) -> str:
    """Render a PaperBuild as a complete HTML document string.

    Parameters
    ----------
    paper:
        A PaperBuild ORM model instance (or duck-typed stub for testing).
        Must have: .title, .sections (list of PaperSection with .questions
        list of PaperQuestion with .question attribute).
    options:
        Rendering options. Defaults to screen_mode=True (browser preview).

    Returns
    -------
    str
        Complete HTML document ready to serve in browser or pass to Playwright.
    """
    if options is None:
        options = PreviewRenderOptions()

    extra_spaces = compute_extra_space_pages(paper)

    template = _ENV.get_template("paper.html")
    html = template.render(
        paper=paper,
        sections=getattr(paper, "sections", []),
        extra_spaces=extra_spaces,
        include_ms=options.include_ms,
        interleaved=options.interleaved,
        screen_mode=options.screen_mode,
        katex_cdn=options.katex_cdn,
        base_url=options.base_url,
        reference_supplement=None,  # Phase 10: populated when reference_supplement_id is set
    )

    # Phase 9: Apply watermark and header/footer branding
    cfg: dict = {}
    raw_cfg = getattr(paper, "cover_page_config", None)
    if isinstance(raw_cfg, dict):
        cfg = raw_cfg

    watermark_config = cfg.get("watermark_config")
    html = apply_watermark(html, paper, watermark_config)

    branding_config = cfg.get("branding_config")
    if isinstance(branding_config, dict):
        html = apply_header_footer(html, branding_config)

    return html


def render_mark_scheme_html(paper: Any, options: Optional[PreviewRenderOptions] = None) -> str:
    """Render a standalone mark scheme HTML document for a PaperBuild.

    Layout (canonical):
    1. Cover/header page for the mark scheme document
    2. Extra working space pages (mirroring student paper)
    3. Transitional page
    4. Mark scheme pages with question-by-question mark scheme

    Parameters
    ----------
    paper:
        A PaperBuild ORM instance or duck-typed stub.
    options:
        Rendering options. Defaults to screen_mode=True.

    Returns
    -------
    str
        Complete HTML document for the mark scheme.
    """
    if options is None:
        options = PreviewRenderOptions()

    extra_spaces = compute_extra_space_pages(paper)

    template = _ENV.get_template("mark-scheme.html")
    html = template.render(
        paper=paper,
        sections=getattr(paper, "sections", []),
        extra_spaces=extra_spaces,
        screen_mode=options.screen_mode,
        katex_cdn=options.katex_cdn,
        base_url=options.base_url,
    )
    return html
