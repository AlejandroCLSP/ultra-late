"""
metadata_tagger.py — Metadata tagging and classification for extracted questions.

This module provides three main functions:

1. classify_question_type(question_data) -> QuestionType
   Rule-based classifier using MCQ options, sub-part patterns, image presence,
   calculation keywords, and data reference keywords.

2. assign_metadata(question, source_resource) -> None
   Inherits structured metadata (board, subject, year, etc.) from the parent
   Resource record and fills in extraction-level fields.

3. assign_topic_tags(question_data, taxonomy) -> list[str]
   Keyword-matching against the loaded topic taxonomy trees to assign initial
   topic tags. Returns a list of matched topic paths.

Design decisions:
- Algorithmic only — no ML, no embeddings.
- MCQ detection requires >= 3 options labelled A/B/C/D (upper or lower).
- Priority order: MCQ > DiagramBased > DataResponse > Calculation >
  ExtendedWriting > Structured.
- Extended writing threshold: marks >= 8 OR answer_lines >= 16.
- All string matching is case-insensitive.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.models import QuestionType

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Keyword lists (case-insensitive matching applied at runtime)
# ---------------------------------------------------------------------------

_CALCULATION_KEYWORDS = [
    "calculate",
    "find the value",
    "determine",
    "compute",
    "show that",
    "work out",
    "solve",
    "simplify",
    "differentiate",
    "integrate",
    "expand",
    "factorise",
    "factorize",
    "prove that",
]

_DATA_RESPONSE_KEYWORDS = [
    r"\btable\b",
    r"\bfigure\b",
    r"\bgraph\b",
    r"\bsource\b",
    r"\bextract\b",
    r"\bdata\b",
    r"\bchart\b",
    r"\bstatistic",
    r"refer to",
    r"using the information",
    r"from the passage",
    r"in the table",
    r"in the figure",
    r"from source",
]

_EXTENDED_WRITING_KEYWORDS = [
    r"\bevaluate\b",
    r"\bto what extent\b",
    r"\bdiscuss\b",
    r"\bassess\b",
    r"\bjustify\b",
    r"\bargue\b",
    r"\banalys[ei]",
    r"\bcritically\b",
]

_EXTENDED_WRITING_MARKS_THRESHOLD = 8
_EXTENDED_WRITING_LINES_THRESHOLD = 16

# MCQ requires at least 3 labelled options
_MCQ_MIN_OPTIONS = 3
_MCQ_OPTION_LABELS = set("ABCD")
_MCQ_OPTION_LABELS_LOWER = set("abcd")


# ---------------------------------------------------------------------------
# Public API — classify_question_type
# ---------------------------------------------------------------------------

def classify_question_type(question_data: dict[str, Any]) -> QuestionType:
    """Classify a question into a QuestionType enum value.

    Args:
        question_data: Dict with keys:
            question_stem (str), mcq_options (list), marks (int|None),
            has_image (bool), has_equation (bool), has_table (bool),
            sub_parts (list[str]), answer_lines (int), answer_boxes (int).

    Returns:
        QuestionType enum member.

    Priority order:
        MCQ > DiagramBased > DataResponse > Calculation > ExtendedWriting > Structured
    """
    stem: str = question_data.get("question_stem") or ""
    mcq_options: list = question_data.get("mcq_options") or []
    marks: int | None = question_data.get("marks")
    has_image: bool = bool(question_data.get("has_image", False))
    has_equation: bool = bool(question_data.get("has_equation", False))
    has_table: bool = bool(question_data.get("has_table", False))
    sub_parts: list = question_data.get("sub_parts") or []
    answer_lines: int = int(question_data.get("answer_lines") or 0)

    stem_lower = stem.lower()

    # 1. MCQ — strongest signal; requires >= 3 options with A/B/C/D labels
    if _is_mcq(mcq_options):
        return QuestionType.MCQ

    # 2. Diagram-based — image presence without explicit data/table reference
    # If the question references a figure/graph/source AND has an image, treat
    # as DataResponse (the image is the data stimulus, not a diagram label task).
    if has_image and not _is_data_response(stem_lower, has_table=False):
        return QuestionType.DIAGRAM_BASED

    # 3. Data response — references to tables/figures/sources/extracts
    if _is_data_response(stem_lower, has_table):
        return QuestionType.DATA_RESPONSE

    # 4. Calculation — mathematical working keywords or equations
    if _is_calculation(stem_lower, has_equation):
        return QuestionType.CALCULATION

    # 5. Extended writing — high marks, large answer space, or essay keywords
    if _is_extended_writing(stem_lower, marks, answer_lines):
        return QuestionType.EXTENDED_WRITING

    # 6. Structured — sub-parts (default for multi-part without other signals)
    if len(sub_parts) >= 2:
        return QuestionType.STRUCTURED

    # 7. Fallback — Structured (most common question type)
    return QuestionType.STRUCTURED


# ---------------------------------------------------------------------------
# Public API — assign_metadata
# ---------------------------------------------------------------------------

def assign_metadata(question: Any, source_resource: Any) -> None:
    """Inherit metadata from the parent Resource record.

    Copies board, subject, subject_code, qualification_level, year, session,
    component, region, and is_pre_reform from the source Resource onto the
    Question object.  Also assigns marks and question_number from extraction
    results if not already set.

    Args:
        question: A Question ORM instance (or any object with attribute access).
        source_resource: A Resource ORM instance providing metadata context.
    """
    # Inherit parent resource metadata fields
    _copy_attr(question, source_resource, "exam_board")
    _copy_attr(question, source_resource, "subject")
    _copy_attr(question, source_resource, "subject_code")
    _copy_attr(question, source_resource, "qualification_level")
    _copy_attr(question, source_resource, "year")
    _copy_attr(question, source_resource, "session")
    _copy_attr(question, source_resource, "component")
    _copy_attr(question, source_resource, "region")
    _copy_attr(question, source_resource, "is_pre_reform")
    _copy_attr(question, source_resource, "tier")

    logger.debug(
        "Metadata assigned to question %s from resource %s",
        getattr(question, "id", "?"),
        getattr(source_resource, "id", "?"),
    )


# ---------------------------------------------------------------------------
# Public API — assign_topic_tags
# ---------------------------------------------------------------------------

def assign_topic_tags(question_data: dict[str, Any], taxonomy: dict) -> list[str]:
    """Match question stem against topic taxonomy and return matched topic paths.

    Uses keyword matching: each taxonomy node has a list of keywords; if a
    keyword appears in the question stem, the topic path is returned.

    Args:
        question_data: Dict with at least a 'question_stem' key.
        taxonomy: Loaded taxonomy dict (from seed JSON), keyed by subject.
                  Each entry: {"path": str, "keywords": [str, ...], "children": [...]}

    Returns:
        List of matched topic path strings, e.g. ["Mathematics > Algebra > Linear equations"].
        Returns empty list if no matches.
    """
    stem: str = (question_data.get("question_stem") or "").lower()
    if not stem:
        return []

    matched: list[str] = []
    _match_taxonomy_node(stem, taxonomy, matched)
    # Deduplicate while preserving order
    seen: set[str] = set()
    result: list[str] = []
    for path in matched:
        if path not in seen:
            seen.add(path)
            result.append(path)
    return result


# ---------------------------------------------------------------------------
# Private helpers — classification signals
# ---------------------------------------------------------------------------

def _is_mcq(mcq_options: list) -> bool:
    """Return True if >= 3 options with A/B/C/D labels are present."""
    if len(mcq_options) < _MCQ_MIN_OPTIONS:
        return False
    labels = {
        str(opt.get("label", "")).strip().upper()
        for opt in mcq_options
        if isinstance(opt, dict)
    }
    return bool(labels & {"A", "B", "C", "D"} and len(labels) >= _MCQ_MIN_OPTIONS)


def _is_data_response(stem_lower: str, has_table: bool) -> bool:
    """Return True if the question references data tables, sources, or figures."""
    if has_table:
        return True
    for pattern in _DATA_RESPONSE_KEYWORDS:
        if re.search(pattern, stem_lower):
            return True
    return False


def _is_calculation(stem_lower: str, has_equation: bool) -> bool:
    """Return True if the question expects mathematical calculation."""
    for keyword in _CALCULATION_KEYWORDS:
        if keyword in stem_lower:
            return True
    # Equation present + imperative verb "find" / "work" etc.
    if has_equation and any(kw in stem_lower for kw in ("find", "work", "determine", "show")):
        return True
    return False


def _is_extended_writing(stem_lower: str, marks: int | None, answer_lines: int) -> bool:
    """Return True if the question requires extended written response.

    Triggers when:
    - marks >= threshold AND any essay keyword present, OR
    - marks >= threshold AND answer_lines >= line threshold, OR
    - answer_lines alone is very high (>= 1.5x threshold).
    """
    has_essay_keyword = any(re.search(p, stem_lower) for p in _EXTENDED_WRITING_KEYWORDS)
    high_marks = marks is not None and marks >= _EXTENDED_WRITING_MARKS_THRESHOLD
    high_lines = answer_lines >= _EXTENDED_WRITING_LINES_THRESHOLD

    if high_marks and has_essay_keyword:
        return True
    if high_marks and high_lines:
        return True
    # Very large answer space even without explicit marks
    if answer_lines >= int(_EXTENDED_WRITING_LINES_THRESHOLD * 1.5):
        return True
    return False


# ---------------------------------------------------------------------------
# Private helpers — taxonomy matching
# ---------------------------------------------------------------------------

def _match_taxonomy_node(stem_lower: str, node: Any, results: list[str]) -> None:
    """Recursively match topic taxonomy nodes against stem text.

    Supports two node formats:
    - Dict: {"path": str, "keywords": [str], "children": [node, ...]}
    - List: list of the above dicts (top-level taxonomy)
    """
    if isinstance(node, list):
        for child in node:
            _match_taxonomy_node(stem_lower, child, results)
        return

    if not isinstance(node, dict):
        return

    keywords: list[str] = node.get("keywords") or []
    path: str = node.get("path") or node.get("name") or ""

    if keywords and path:
        for kw in keywords:
            if kw.lower() in stem_lower:
                results.append(path)
                break  # One match per node is sufficient

    for child in node.get("children") or []:
        _match_taxonomy_node(stem_lower, child, results)


# ---------------------------------------------------------------------------
# Private helpers — generic
# ---------------------------------------------------------------------------

def _copy_attr(target: Any, source: Any, attr: str) -> None:
    """Copy attribute from source to target if target attribute is None or unset."""
    source_val = getattr(source, attr, None)
    if source_val is None:
        return
    current = getattr(target, attr, None)
    if current is None:
        try:
            setattr(target, attr, source_val)
        except AttributeError:
            pass  # frozen dataclass or read-only — skip silently
