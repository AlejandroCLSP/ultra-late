"""
services/export/tiered_export.py — Tiered paper splitting and export.

Implements the "Tiered Paper" mode where Foundation and Higher variants of the
same paper are generated simultaneously from one build session.

Three question states (tier_assignment on PaperQuestion):
  "Foundation" — appears only in Foundation paper
  "Higher"     — appears only in Higher paper
  "Shared"     — appears in both papers
  None / ""    — treated as Shared

On export, generates four PDFs:
  1. Foundation paper PDF      (shared + foundation-only questions)
  2. Foundation mark scheme PDF
  3. Higher paper PDF          (shared + higher-only questions)
  4. Higher mark scheme PDF

Each paper has its own question numbering (independent, starting at 1).
Each paper's cover page shows the tier label ("Foundation Tier" / "Higher Tier").
Marks totals are auto-calculated from each tier's subset.

Public API:
  generate_tiered_exports(paper_build) -> TieredExportResult
  filter_paper_for_tier(paper_build, tier) -> FilteredPaper (stub-compatible)
  compute_tier_marks(paper_build, tier) -> int
  TieredExportResult                    — dataclass for the four-PDF output
  FOUNDATION_TIER, HIGHER_TIER, SHARED_TIER — canonical tier string constants
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from app.services.export import pdf_renderer as _pdf_renderer

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tier constants
# ---------------------------------------------------------------------------

FOUNDATION_TIER = "Foundation"
HIGHER_TIER = "Higher"
SHARED_TIER = "Shared"

# Questions with these tier_assignment values are included when building
# the Foundation paper.
_FOUNDATION_ASSIGNMENTS = {FOUNDATION_TIER, SHARED_TIER, None, ""}

# Questions with these tier_assignment values are included when building
# the Higher paper.
_HIGHER_ASSIGNMENTS = {HIGHER_TIER, SHARED_TIER, None, ""}


# ---------------------------------------------------------------------------
# TieredExportResult
# ---------------------------------------------------------------------------

@dataclass
class TieredExportResult:
    """Container for the four PDFs produced by a tiered export."""

    foundation_paper_pdf: bytes
    foundation_ms_pdf: bytes
    higher_paper_pdf: bytes
    higher_ms_pdf: bytes
    foundation_marks: int
    higher_marks: int

    def as_dict(self) -> dict[str, Any]:
        """Return a dict with all six fields (matches expected API schema)."""
        return {
            "foundation_paper_pdf": self.foundation_paper_pdf,
            "foundation_ms_pdf": self.foundation_ms_pdf,
            "higher_paper_pdf": self.higher_paper_pdf,
            "higher_ms_pdf": self.higher_ms_pdf,
            "foundation_marks": self.foundation_marks,
            "higher_marks": self.higher_marks,
        }


# ---------------------------------------------------------------------------
# Tier label helper
# ---------------------------------------------------------------------------

def _tier_label(tier: str) -> str:
    """Return the display label for a tier, e.g. 'Foundation Tier'."""
    if tier == FOUNDATION_TIER:
        return "Foundation Tier"
    if tier == HIGHER_TIER:
        return "Higher Tier"
    return tier


# ---------------------------------------------------------------------------
# Public: filter_paper_for_tier
# ---------------------------------------------------------------------------

def filter_paper_for_tier(paper: Any, tier: str) -> Any:
    """Return a shallow-filtered copy of *paper* containing only questions for *tier*.

    The returned object is duck-typed to match the PaperBuild ORM model
    structure (SimpleNamespace or equivalent) and is safe to pass to the
    existing render functions.

    Rules:
    - "Foundation" tier: includes questions with tier_assignment in
      {"Foundation", "Shared", None, ""}
    - "Higher" tier: includes questions with tier_assignment in
      {"Higher", "Shared", None, ""}
    - Sections that become empty after filtering are excluded.
    - question.order_index is renumbered sequentially (0-based) within
      each section.
    - paper.tier is set to the tier display label ("Foundation Tier" /
      "Higher Tier").
    - paper.total_marks is updated to the filtered tier's total marks.

    Parameters
    ----------
    paper:
        PaperBuild instance (ORM or duck-typed stub).
    tier:
        One of FOUNDATION_TIER or HIGHER_TIER.

    Returns
    -------
    SimpleNamespace (or original type) duck-typed PaperBuild for the tier.
    """
    if tier == FOUNDATION_TIER:
        allowed_assignments = _FOUNDATION_ASSIGNMENTS
    elif tier == HIGHER_TIER:
        allowed_assignments = _HIGHER_ASSIGNMENTS
    else:
        raise ValueError(f"Unknown tier: {tier!r}. Expected {FOUNDATION_TIER!r} or {HIGHER_TIER!r}.")

    # Build filtered sections
    filtered_sections = []
    for section in paper.sections:
        # Filter questions for this tier
        tier_questions = [
            pq for pq in section.questions
            if (pq.tier_assignment in allowed_assignments)
        ]
        if not tier_questions:
            # Section is empty after filtering — exclude it
            continue

        # Renumber order_index within section (preserve relative order)
        renumbered = []
        for new_idx, pq in enumerate(sorted(tier_questions, key=lambda q: q.order_index)):
            pq_copy = SimpleNamespace(**vars(pq)) if isinstance(pq, SimpleNamespace) else _copy_orm(pq)
            pq_copy.order_index = new_idx
            renumbered.append(pq_copy)

        # Build section copy
        section_copy = SimpleNamespace(
            id=section.id,
            title=section.title,
            instructions=getattr(section, "instructions", None),
            question_type_descriptor=getattr(section, "question_type_descriptor", None),
            order_index=section.order_index,
            marks=sum(
                pq.custom_marks if pq.custom_marks is not None else pq.question.marks
                for pq in renumbered
            ),
            questions=renumbered,
        )
        filtered_sections.append(section_copy)

    # Compute marks for this tier
    tier_marks = sum(
        pq.custom_marks if pq.custom_marks is not None else pq.question.marks
        for section_copy in filtered_sections
        for pq in section_copy.questions
    )

    # Build paper copy
    paper_copy = SimpleNamespace(
        id=paper.id,
        title=paper.title,
        subject=getattr(paper, "subject", None),
        board_attribution=getattr(paper, "board_attribution", None),
        qualification_level=getattr(paper, "qualification_level", None),
        tier=_tier_label(tier),
        tiered_mode=getattr(paper, "tiered_mode", True),
        date=getattr(paper, "date", None),
        duration_minutes=getattr(paper, "duration_minutes", None),
        instructions=getattr(paper, "instructions", None),
        total_marks=tier_marks,
        watermark_text=getattr(paper, "watermark_text", None),
        cover_page_config=getattr(paper, "cover_page_config", None),
        sections=filtered_sections,
        reference_supplement_id=getattr(paper, "reference_supplement_id", None),
    )
    return paper_copy


def _copy_orm(orm_obj: Any) -> SimpleNamespace:
    """Shallow-copy an ORM object to a SimpleNamespace for mutation safety."""
    attrs: dict[str, Any] = {}
    for col in orm_obj.__table__.columns:
        attrs[col.name] = getattr(orm_obj, col.name, None)
    # Copy non-column attributes that we depend on
    for extra in ("question", "tier_assignment", "custom_marks", "answer_space_override"):
        if hasattr(orm_obj, extra):
            attrs[extra] = getattr(orm_obj, extra)
    return SimpleNamespace(**attrs)


# ---------------------------------------------------------------------------
# Public: compute_tier_marks
# ---------------------------------------------------------------------------

def compute_tier_marks(paper: Any, tier: str) -> int:
    """Return the total marks for the given tier within *paper*.

    Uses custom_marks if set on PaperQuestion, otherwise falls back to
    question.marks.

    Parameters
    ----------
    paper:
        PaperBuild instance (ORM or duck-typed stub).
    tier:
        FOUNDATION_TIER or HIGHER_TIER.

    Returns
    -------
    int  Total marks for this tier (0 if no questions match).
    """
    if tier == FOUNDATION_TIER:
        allowed = _FOUNDATION_ASSIGNMENTS
    elif tier == HIGHER_TIER:
        allowed = _HIGHER_ASSIGNMENTS
    else:
        raise ValueError(f"Unknown tier: {tier!r}")

    total = 0
    for section in paper.sections:
        for pq in section.questions:
            if pq.tier_assignment in allowed:
                marks = pq.custom_marks if pq.custom_marks is not None else pq.question.marks
                total += marks
    return total


# ---------------------------------------------------------------------------
# Public: generate_tiered_exports
# ---------------------------------------------------------------------------

def generate_tiered_exports(paper: Any, base_url: str = "") -> TieredExportResult:
    """Generate the four PDFs for a tiered paper build.

    Splits *paper* into Foundation and Higher variants, then renders each
    using the existing PDF export pipeline.

    Parameters
    ----------
    paper:
        PaperBuild instance with tiered_mode=True and PaperQuestion records
        each having a tier_assignment field.
    base_url:
        Base URL for the PDF renderer (image endpoints).

    Returns
    -------
    TieredExportResult
        Contains foundation_paper_pdf, foundation_ms_pdf, higher_paper_pdf,
        higher_ms_pdf, foundation_marks, higher_marks.

    Raises
    ------
    ValueError
        If paper.tiered_mode is not True.
    """
    if not getattr(paper, "tiered_mode", False):
        raise ValueError(
            "generate_tiered_exports() called on a paper with tiered_mode=False. "
            "Enable tiered mode before calling this function."
        )

    logger.info("Generating tiered exports for paper id=%s title=%r", paper.id, paper.title)

    # Build filtered paper for each tier
    foundation_paper = filter_paper_for_tier(paper, FOUNDATION_TIER)
    higher_paper = filter_paper_for_tier(paper, HIGHER_TIER)

    foundation_marks = foundation_paper.total_marks
    higher_marks = higher_paper.total_marks

    logger.info(
        "Foundation: %d questions, %d marks | Higher: %d questions, %d marks",
        sum(len(s.questions) for s in foundation_paper.sections),
        foundation_marks,
        sum(len(s.questions) for s in higher_paper.sections),
        higher_marks,
    )

    # Render Foundation paper + mark scheme
    # Uses _pdf_renderer module reference so tests can patch render_pdf / render_mark_scheme_pdf
    logger.debug("Rendering Foundation paper PDF")
    foundation_paper_pdf = _pdf_renderer.render_pdf(foundation_paper, base_url=base_url, print_ready=True)

    logger.debug("Rendering Foundation mark scheme PDF")
    foundation_ms_pdf = _pdf_renderer.render_mark_scheme_pdf(foundation_paper, base_url=base_url)

    # Render Higher paper + mark scheme
    logger.debug("Rendering Higher paper PDF")
    higher_paper_pdf = _pdf_renderer.render_pdf(higher_paper, base_url=base_url, print_ready=True)

    logger.debug("Rendering Higher mark scheme PDF")
    higher_ms_pdf = _pdf_renderer.render_mark_scheme_pdf(higher_paper, base_url=base_url)

    logger.info("Tiered export complete for paper id=%s", paper.id)

    return TieredExportResult(
        foundation_paper_pdf=foundation_paper_pdf,
        foundation_ms_pdf=foundation_ms_pdf,
        higher_paper_pdf=higher_paper_pdf,
        higher_ms_pdf=higher_ms_pdf,
        foundation_marks=foundation_marks,
        higher_marks=higher_marks,
    )
