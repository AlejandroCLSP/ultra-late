"""
services/export/json_exporter.py — JSON build file export.

Exports a PaperBuild as a structured JSON document containing the full
paper structure, sections, questions, metadata, and spec mappings.

The JSON is designed to be reimportable: a future import endpoint can
read this file and recreate the PaperBuild from it.

Public API:
  export_json(paper_build) -> str (JSON string)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional


def _question_to_dict(q: Any) -> dict:
    """Serialise a Question ORM model to a dict."""
    result: dict = {
        "id": getattr(q, "id", None),
        "stem_text": getattr(q, "stem_text", ""),
        "question_type": getattr(q, "question_type", ""),
    }

    # Options (MCQ)
    options = getattr(q, "options", None)
    if options:
        result["options"] = [
            {"letter": o.get("letter", ""), "text": o.get("text", "")}
            if isinstance(o, dict)
            else {"letter": getattr(o, "letter", ""), "text": getattr(o, "text", "")}
            for o in options
        ]

    # Sub-parts (Structured)
    sub_parts = getattr(q, "sub_parts", None)
    if sub_parts:
        result["sub_parts"] = [
            {
                "label": p.get("label", "") if isinstance(p, dict) else getattr(p, "label", ""),
                "text": p.get("text", "") if isinstance(p, dict) else getattr(p, "text", ""),
                "marks": p.get("marks", 0) if isinstance(p, dict) else getattr(p, "marks", 0),
            }
            for p in sub_parts
        ]

    # Images
    images = getattr(q, "images", None)
    if images:
        result["images"] = [
            {
                "id": i.get("id", None) if isinstance(i, dict) else getattr(i, "id", None),
                "alt_text": i.get("alt_text", "") if isinstance(i, dict) else getattr(i, "alt_text", ""),
            }
            for i in images
        ]

    # Mark scheme (summary only — not full content for re-import)
    ms = getattr(q, "mark_scheme", None)
    if ms is not None:
        result["has_mark_scheme"] = True
        ms_points = getattr(ms, "points", None)
        if ms_points:
            result["mark_scheme_points"] = ms_points
        ms_levels = getattr(ms, "levels", None)
        if ms_levels:
            result["mark_scheme_levels"] = ms_levels

    # Spec point mappings
    spec_mappings = getattr(q, "spec_mappings", None)
    if spec_mappings:
        result["spec_point_ids"] = [
            getattr(sp, "id", None) for sp in spec_mappings
        ]

    # Source metadata
    for field in ["source_paper_id", "board", "year", "session", "question_number"]:
        val = getattr(q, field, None)
        if val is not None:
            result[field] = val

    return result


def _paper_question_to_dict(pq: Any) -> dict:
    """Serialise a PaperQuestion to a dict."""
    q = getattr(pq, "question", None)
    return {
        "id": getattr(pq, "id", None),
        "question_id": getattr(pq, "question_id", None),
        "order_index": getattr(pq, "order_index", 0),
        "effective_marks": getattr(pq, "effective_marks", getattr(pq, "custom_marks", None)),
        "custom_marks": getattr(pq, "custom_marks", None),
        "tier_assignment": getattr(pq, "tier_assignment", "Shared"),
        "answer_space_override": getattr(pq, "answer_space_override", None),
        "question": _question_to_dict(q) if q is not None else None,
    }


def _section_to_dict(section: Any) -> dict:
    """Serialise a PaperSection to a dict."""
    questions = getattr(section, "questions", []) or []
    return {
        "id": getattr(section, "id", None),
        "title": getattr(section, "title", ""),
        "instructions": getattr(section, "instructions", None),
        "question_type_descriptor": getattr(section, "question_type_descriptor", None),
        "order_index": getattr(section, "order_index", 0),
        "marks": getattr(section, "marks", 0),
        "questions": [_paper_question_to_dict(pq) for pq in questions],
    }


def export_json(paper: Any) -> str:
    """Serialise a PaperBuild to a JSON string.

    The output JSON contains the full paper structure and is designed to be
    reimportable to recreate the paper build.

    Parameters
    ----------
    paper:
        PaperBuild ORM model or duck-typed stub.

    Returns
    -------
    str
        JSON string (UTF-8, pretty-printed with 2-space indent).
    """
    sections = getattr(paper, "sections", []) or []

    doc = {
        "schema_version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "paper": {
            "id": getattr(paper, "id", None),
            "title": getattr(paper, "title", ""),
            "subject": getattr(paper, "subject", None),
            "board_attribution": getattr(paper, "board_attribution", None),
            "qualification_level": getattr(paper, "qualification_level", None),
            "tier": getattr(paper, "tier", None),
            "tiered_mode": getattr(paper, "tiered_mode", False),
            "date": getattr(paper, "date", None),
            "duration_minutes": getattr(paper, "duration_minutes", None),
            "instructions": getattr(paper, "instructions", None),
            "total_marks": getattr(paper, "total_marks", 0),
            "status": getattr(paper, "status", "Draft"),
            "watermark_text": getattr(paper, "watermark_text", None),
            "cover_page_config": getattr(paper, "cover_page_config", None),
            "reference_supplement_id": getattr(paper, "reference_supplement_id", None),
        },
        "sections": [_section_to_dict(s) for s in sections],
        "summary": {
            "total_questions": sum(
                len(getattr(s, "questions", []) or []) for s in sections
            ),
            "total_sections": len(sections),
            "total_marks": getattr(paper, "total_marks", 0),
        },
    }

    return json.dumps(doc, ensure_ascii=False, indent=2, default=str)
