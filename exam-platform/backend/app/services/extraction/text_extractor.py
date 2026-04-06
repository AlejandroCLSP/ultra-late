"""
text_extractor.py — PDF text extraction with position data.

Uses pdfplumber to extract text blocks with full positional metadata:
x, y coordinates, dimensions, font size, font name, and page number.
No AI/ML — purely algorithmic extraction.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TextBlock:
    """A single block of text with spatial and typographic metadata.

    Coordinates follow PDF convention: origin at bottom-left of page,
    y increases upward. pdfplumber normalises to top-left origin
    (y increases downward) which we preserve here for consistency.
    """

    text: str
    x: float          # left edge of bounding box
    y: float          # top edge of bounding box (pdfplumber convention)
    width: float
    height: float
    font_size: Optional[float]
    font_name: Optional[str]
    page_number: int  # 1-based


def extract_text_blocks(
    pdf_bytes: bytes,
    page_numbers: Optional[list[int]] = None,
) -> list[TextBlock]:
    """Extract all text blocks from a PDF with position data.

    Args:
        pdf_bytes: Raw PDF bytes.
        page_numbers: If provided, only extract from these 1-based page numbers.
                      Pages beyond the document length are silently ignored.

    Returns:
        List of TextBlock objects, one per word/character group as detected by
        pdfplumber.  Returns an empty list on corrupt or empty input.
    """
    if not pdf_bytes:
        return []

    try:
        import pdfplumber
    except ImportError:
        logger.error("pdfplumber is not installed — cannot extract text")
        return []

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if not pdf.pages:
                return []

            blocks: list[TextBlock] = []
            total_pages = len(pdf.pages)

            # Normalise requested page numbers
            if page_numbers is not None:
                requested = {p for p in page_numbers if 1 <= p <= total_pages}
                if not requested:
                    return []
                page_indices = sorted(p - 1 for p in requested)
            else:
                page_indices = list(range(total_pages))

            for page_idx in page_indices:
                page = pdf.pages[page_idx]
                page_num = page_idx + 1
                blocks.extend(_extract_page_blocks(page, page_num))

            return blocks

    except Exception as exc:
        logger.warning("Failed to extract text from PDF: %s", exc)
        return []


def _extract_page_blocks(page, page_number: int) -> list[TextBlock]:
    """Extract text blocks from a single pdfplumber page object."""
    blocks: list[TextBlock] = []

    # Extract words — pdfplumber returns dicts with x0, top, x1, bottom,
    # text, fontname, size fields.
    try:
        words = page.extract_words(
            x_tolerance=3,
            y_tolerance=3,
            keep_blank_chars=False,
            use_text_flow=False,
            extra_attrs=["fontname", "size"],
        )
    except Exception as exc:
        logger.debug("extract_words failed on page %d: %s", page_number, exc)
        words = []

    for word in words:
        text = word.get("text", "").strip()
        if not text:
            continue

        x = float(word.get("x0", 0))
        y = float(word.get("top", 0))
        x1 = float(word.get("x1", x))
        bottom = float(word.get("bottom", y))

        font_size_raw = word.get("size")
        font_size = float(font_size_raw) if font_size_raw is not None else None

        font_name = word.get("fontname") or None

        blocks.append(
            TextBlock(
                text=text,
                x=x,
                y=y,
                width=max(0.0, x1 - x),
                height=max(0.0, bottom - y),
                font_size=font_size,
                font_name=font_name,
                page_number=page_number,
            )
        )

    return blocks


def detect_columns(pdf_bytes: bytes, page_number: int = 1) -> int:
    """Detect the number of text columns on a page.

    Uses a horizontal gap analysis: look for wide blank vertical bands in
    the x-distribution of text blocks.  Single-column pages have no such
    gaps; two-column pages have a central gap.

    Returns:
        Integer column count (1 or 2). Defaults to 1 on error.
    """
    if not pdf_bytes:
        return 1

    try:
        import pdfplumber
    except ImportError:
        return 1

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            total = len(pdf.pages)
            if page_number < 1 or page_number > total:
                return 1
            page = pdf.pages[page_number - 1]
            page_width = float(page.width) if page.width else 595.0
            blocks = _extract_page_blocks(page, page_number)

            if not blocks:
                return 1

            # Build a histogram of x-positions across 20 equal-width buckets
            bucket_count = 20
            bucket_width = page_width / bucket_count
            histogram = [0] * bucket_count

            for b in blocks:
                centre_x = b.x + b.width / 2
                idx = int(centre_x / bucket_width)
                idx = max(0, min(bucket_count - 1, idx))
                histogram[idx] += 1

            # Look for a gap in the middle third of the page
            middle_start = bucket_count // 4
            middle_end = 3 * bucket_count // 4
            middle_section = histogram[middle_start:middle_end]

            if not middle_section:
                return 1

            # Gap = consecutive zero buckets in the middle third
            max_gap = 0
            current_gap = 0
            for count in middle_section:
                if count == 0:
                    current_gap += 1
                    max_gap = max(max_gap, current_gap)
                else:
                    current_gap = 0

            # A gap spanning >15% of page width suggests two columns
            gap_threshold = max(1, int(0.15 * bucket_count))
            return 2 if max_gap >= gap_threshold else 1

    except Exception as exc:
        logger.warning("Column detection failed: %s", exc)
        return 1
