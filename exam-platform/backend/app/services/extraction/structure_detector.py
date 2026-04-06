"""
structure_detector.py — Heuristic question boundary detection.

Uses regex pattern matching on extracted TextBlocks to identify:
- Top-level question numbers (1, 2, Q1, Question 1)
- Sub-part labels ((a), (b), (i), (ii))
- Mark annotations ([2 marks], [1 mark], (3))
- Section headers (Section A, Part 1)

Returns QuestionBoundary objects with confidence scores.
No AI/ML — purely algorithmic / rule-based.
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass, field
from typing import Optional

from app.services.extraction.text_extractor import TextBlock

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------

# Top-level question number: "1", "2.", "Q1", "Question 1", "Question 2"
_TOP_LEVEL_RE = re.compile(
    r"^(?:Q(?:uestion)?\s*)?(\d{1,2})\.?\s*$",
    re.IGNORECASE,
)

# Sub-part: (a), (b), (i), (ii), (iii)
_SUBPART_RE = re.compile(
    r"^\(([a-z]{1,3}|[ivx]{1,5})\)\.?\s*$",
    re.IGNORECASE,
)

# Marks annotations: [2 marks], [1 mark], (3 marks), (3)
_MARKS_BRACKET_RE = re.compile(
    r"\[(\d+)\s*marks?\]",
    re.IGNORECASE,
)
_MARKS_PAREN_RE = re.compile(
    r"\((\d+)\s*marks?\)",
    re.IGNORECASE,
)

# Section headers: "Section A", "Part 1", "SECTION B"
_SECTION_HEADER_RE = re.compile(
    r"^(?:section|part)\s+[A-Z0-9]+\.?\s*$",
    re.IGNORECASE,
)

# Font-size threshold for headers (relative — computed dynamically)
_HEADER_FONT_SIZE_MULTIPLIER = 1.15


# ---------------------------------------------------------------------------
# Output dataclass
# ---------------------------------------------------------------------------

@dataclass
class QuestionBoundary:
    """Detected boundary of a single question or sub-part.

    Attributes:
        question_number: String label, e.g. "1", "(a)", "Q3b".
        marks: Detected mark allocation, or None if not found.
        confidence: 0.0–1.0 — how certain the detector is this is a real
                    question boundary.
        page_range: (start_page, end_page) — 1-based page numbers.
        start_block_index: Index into the TextBlock list where this question begins.
        end_block_index: Index into the TextBlock list where this question ends
                         (exclusive), or None if it extends to end of document.
    """

    question_number: str
    marks: Optional[int]
    confidence: float
    page_range: tuple[int, int]
    start_block_index: int
    end_block_index: Optional[int]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_question_boundaries(blocks: list[TextBlock]) -> list[QuestionBoundary]:
    """Analyse TextBlocks and return a list of QuestionBoundary objects.

    Detection strategy:
    1. Scan each block for question number patterns using regex.
    2. Assign confidence based on: pattern clarity, font size (larger = more
       confident), spatial gap before block (whitespace gap before question
       number is a strong signal).
    3. For each detected boundary, scan forward for marks annotations.
    4. Compute page_range from the page numbers of the blocks it spans.

    Args:
        blocks: List of TextBlock objects from extract_text_blocks().

    Returns:
        List of QuestionBoundary in document order.
    """
    if not blocks:
        return []

    # Compute median font size for relative comparisons
    font_sizes = [b.font_size for b in blocks if b.font_size and b.font_size > 0]
    median_font = _median(font_sizes) if font_sizes else 12.0

    # Find candidate boundary positions
    boundaries: list[QuestionBoundary] = []
    boundary_indices: list[int] = []

    for idx, block in enumerate(blocks):
        text = block.text.strip()
        if not text:
            continue

        q_num, confidence = _classify_block_as_boundary(block, blocks, idx, median_font)
        if q_num is not None and confidence > 0.0:
            boundary_indices.append(idx)
            # Marks: scan forward from this block up to 20 blocks
            marks = _find_marks_near(blocks, idx, window=20)
            # Page range: from this block's page to next boundary's page - 1
            start_page = block.page_number
            boundaries.append(
                QuestionBoundary(
                    question_number=q_num,
                    marks=marks,
                    confidence=min(1.0, confidence),
                    page_range=(start_page, start_page),  # updated below
                    start_block_index=idx,
                    end_block_index=None,  # updated below
                )
            )

    # Fill in end_block_index and final page_range for each boundary
    for i, qb in enumerate(boundaries):
        if i + 1 < len(boundaries):
            next_start = boundaries[i + 1].start_block_index
            qb.end_block_index = next_start
            end_page = blocks[next_start - 1].page_number if next_start > 0 else qb.page_range[0]
        else:
            qb.end_block_index = len(blocks)
            end_page = blocks[-1].page_number if blocks else qb.page_range[0]
        qb.page_range = (qb.page_range[0], end_page)

    return boundaries


def detect_section_headers(blocks: list[TextBlock]) -> list[TextBlock]:
    """Return blocks that match section header patterns.

    Used by the pipeline to skip headers when grouping question content.
    """
    headers = []
    font_sizes = [b.font_size for b in blocks if b.font_size and b.font_size > 0]
    median_font = _median(font_sizes) if font_sizes else 12.0

    for block in blocks:
        text = block.text.strip()
        if _SECTION_HEADER_RE.match(text):
            headers.append(block)
        elif block.font_size and block.font_size > median_font * _HEADER_FONT_SIZE_MULTIPLIER:
            if len(text) < 60 and not _is_marks_annotation(text):
                headers.append(block)

    return headers


def parse_marks_from_text(text: str) -> Optional[int]:
    """Extract integer mark count from an annotation string.

    Handles:
    - "[2 marks]", "[1 mark]"
    - "(4 marks)"

    Returns None if no marks pattern found.
    """
    m = _MARKS_BRACKET_RE.search(text)
    if m:
        return int(m.group(1))
    m = _MARKS_PAREN_RE.search(text)
    if m:
        return int(m.group(1))
    return None


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _classify_block_as_boundary(
    block: TextBlock,
    all_blocks: list[TextBlock],
    idx: int,
    median_font: float,
) -> tuple[Optional[str], float]:
    """Return (question_number, confidence) if block is a question boundary.

    Returns (None, 0.0) if not a boundary.

    Top-level question numbers must satisfy:
    - Match the regex pattern
    - Be at the left margin (x < 50pt)
    - The next block on the same line (if any) must be the question stem text,
      not a continuation of a sentence (i.e., the block before this one must
      not be on the same line).
    """
    text = block.text.strip()
    if not text:
        return None, 0.0

    confidence = 0.0
    q_num: Optional[str] = None

    # Check top-level question number pattern
    m = _TOP_LEVEL_RE.match(text)
    if m:
        # Positional constraint: question numbers are at the left margin
        if block.x > 50:
            return None, 0.0
        # Context constraint: the previous block on the same line should not
        # exist (i.e., this block starts a new line independently)
        if idx > 0:
            prev = all_blocks[idx - 1]
            # If previous block is on the same line (y within 3pt) and to the
            # left, this is likely mid-sentence (e.g. "17" in "has 17 protons")
            same_line = abs(prev.y - block.y) < 5
            if same_line:
                return None, 0.0

        q_num = m.group(1)
        confidence = 0.8
        # Boost if font size is larger than median (question numbers often bold/larger)
        if block.font_size and block.font_size > median_font:
            confidence = min(1.0, confidence + 0.1)
        # Boost if there is a vertical gap before this block
        if idx > 0:
            prev = all_blocks[idx - 1]
            gap = block.y - (prev.y + prev.height)
            if gap > 10:  # > 10pt gap
                confidence = min(1.0, confidence + 0.1)
        return q_num, confidence

    # Check sub-part pattern
    m = _SUBPART_RE.match(text)
    if m:
        q_num = f"({m.group(1)})"
        confidence = 0.7
        # Boost if indented (x > 20pt suggests sub-part indentation)
        if block.x > 20:
            confidence = min(1.0, confidence + 0.1)
        return q_num, confidence

    return None, 0.0


def _find_marks_near(
    blocks: list[TextBlock],
    start_idx: int,
    window: int = 30,
) -> Optional[int]:
    """Scan up to `window` blocks from `start_idx` for a marks annotation.

    Handles the case where pdfplumber splits "[2" and "marks]" into separate
    tokens by joining consecutive tokens and scanning the combined string.
    """
    end = min(start_idx + window, len(blocks))
    # Build a combined text window for regex scanning
    window_text = " ".join(b.text for b in blocks[start_idx:end])
    marks = parse_marks_from_text(window_text)
    if marks is not None:
        return marks
    # Also try individual blocks in case pattern spans within a single block
    for block in blocks[start_idx:end]:
        marks = parse_marks_from_text(block.text)
        if marks is not None:
            return marks
    return None


def _is_marks_annotation(text: str) -> bool:
    """Return True if text is a marks annotation."""
    return bool(_MARKS_BRACKET_RE.search(text) or _MARKS_PAREN_RE.search(text))


def _median(values: list[float]) -> float:
    """Compute median of a list. Returns 12.0 for empty lists."""
    if not values:
        return 12.0
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 0:
        return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2
    return sorted_vals[mid]
