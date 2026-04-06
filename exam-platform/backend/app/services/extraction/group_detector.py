"""
group_detector.py — QuestionGroup detection for multi-part and shared-stimulus questions.

Analyses QuestionBoundary objects to:
1. Identify multi-part questions: a top-level question followed by sub-part labels
   (a), (b), (c) — these are grouped as GroupType.MULTI_PART.
2. Identify shared-stimulus questions: a common preamble or image followed by
   multiple separate questions — grouped as GroupType.SHARED_STIMULUS.

Rules:
- Multi-part detection: a top-level number followed within 3 boundaries by
  at least 2 sub-part labels is grouped together.
- Stimulus text is the text between the top-level question number and the first
  sub-part label.

No AI/ML — purely rule-based analysis of detected boundaries.
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass, field
from typing import Optional

from app.models import GroupType
from app.services.extraction.structure_detector import QuestionBoundary
from app.services.extraction.text_extractor import TextBlock

logger = logging.getLogger(__name__)

# Sub-part regex — matches (a), (b), (i), (ii) etc.
_SUBPART_RE = re.compile(r"^\(([a-z]{1,3}|[ivx]{1,5})\)\.?\s*$", re.IGNORECASE)
# Top-level question number pattern
_TOPLEVEL_RE = re.compile(r"^(?:Q(?:uestion)?\s*)?(\d{1,2})\.?\s*$", re.IGNORECASE)


@dataclass
class QuestionGroupResult:
    """A detected group of related questions.

    Attributes:
        group_type: MULTI_PART or SHARED_STIMULUS.
        parent_number: The top-level question number (e.g. "2", "3").
        sub_parts: List of QuestionBoundary for each sub-part.
        stimulus_text: Text of the preamble/stimulus (may be empty string).
        all_boundaries: All boundaries that belong to this group, including
                        the parent boundary and all sub_parts.
    """

    group_type: GroupType
    parent_number: str
    sub_parts: list[QuestionBoundary]
    stimulus_text: Optional[str]
    all_boundaries: list[QuestionBoundary] = field(default_factory=list)


def detect_question_groups(
    boundaries: list[QuestionBoundary],
    blocks: list[TextBlock],
) -> list[QuestionGroupResult]:
    """Analyse boundaries and return groups.

    Args:
        boundaries: QuestionBoundary objects in document order.
        blocks: Full TextBlock list (used to extract stimulus text).

    Returns:
        List of QuestionGroupResult.  Only questions that are part of a group
        are included — standalone questions appear here only if they have
        sub-parts.
    """
    if not boundaries:
        return []

    groups: list[QuestionGroupResult] = []
    visited: set[int] = set()  # indices into `boundaries` already assigned to a group

    for i, boundary in enumerate(boundaries):
        if i in visited:
            continue

        q_num = boundary.question_number
        if not _is_top_level(q_num):
            continue

        # Look ahead for consecutive sub-parts belonging to this question
        sub_parts: list[QuestionBoundary] = []
        j = i + 1
        while j < len(boundaries):
            candidate = boundaries[j]
            if _is_subpart(candidate.question_number):
                sub_parts.append(candidate)
                visited.add(j)
                j += 1
            else:
                # Hit another top-level question — stop
                break

        if len(sub_parts) >= 2:
            # Multi-part group
            stimulus = _extract_stimulus_text(boundary, sub_parts, blocks)
            group = QuestionGroupResult(
                group_type=GroupType.MULTI_PART,
                parent_number=str(q_num),
                sub_parts=sub_parts,
                stimulus_text=stimulus,
                all_boundaries=[boundary] + sub_parts,
            )
            groups.append(group)
            visited.add(i)

    return groups


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_top_level(question_number: str) -> bool:
    """Return True if question_number matches a top-level pattern (e.g. "1", "Q2")."""
    return bool(_TOPLEVEL_RE.match(str(question_number).strip()))


def _is_subpart(question_number: str) -> bool:
    """Return True if question_number matches a sub-part pattern (e.g. "(a)")."""
    return bool(_SUBPART_RE.match(str(question_number).strip()))


def _extract_stimulus_text(
    parent: QuestionBoundary,
    sub_parts: list[QuestionBoundary],
    blocks: list[TextBlock],
) -> str:
    """Extract text between the parent question number and the first sub-part.

    This text is the 'stem' or 'stimulus' shared by all sub-parts.
    """
    if not sub_parts or not blocks:
        return ""

    first_sub_start = sub_parts[0].start_block_index
    parent_start = parent.start_block_index
    # Exclude the very first block (the question number itself) from stimulus
    stimulus_blocks = blocks[parent_start + 1: first_sub_start]
    tokens = [b.text for b in stimulus_blocks if b.text.strip()]
    return " ".join(tokens)
