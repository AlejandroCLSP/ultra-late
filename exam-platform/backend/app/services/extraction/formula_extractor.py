"""
formula_extractor.py — Individual formula extraction from formula sheet PDFs.

Processes reference supplement PDFs (formula sheets, data booklets) to extract
individual formulas as FormulaLibraryEntry records.

Pipeline:
1. Extract text blocks from the PDF.
2. Detect section headers to infer topic tags (e.g., "Mechanics", "Waves").
3. Run equation extraction to find individual formulas.
4. Convert to FormulaLibraryEntry with subject/topic/board metadata.

No AI/ML — purely algorithmic.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class FormulaLibraryEntry:
    """A single formula extracted from a reference supplement PDF.

    Attributes:
        formula_latex: LaTeX representation of the formula.
        formula_description: Human-readable description (from nearby text or None).
        subject: Subject area (e.g., "Physics", "Chemistry").
        topic: Sub-topic within subject (e.g., "Mechanics", "Waves").
        board: Exam board (e.g., "AQA", "OCR").
    """

    formula_latex: str
    formula_description: Optional[str]
    subject: str
    topic: Optional[str]
    board: str


def extract_formulas_from_sheet(
    pdf_bytes: bytes,
    subject: str,
    board: str,
    output_dir: Optional[Path] = None,
) -> list[FormulaLibraryEntry]:
    """Extract individual formulas from a formula sheet PDF.

    Args:
        pdf_bytes: Raw PDF bytes.
        subject: Subject label to assign to all entries (e.g. "Physics").
        board: Exam board label (e.g. "AQA").
        output_dir: Directory for equation fallback images.

    Returns:
        List of FormulaLibraryEntry. Empty on error or no formulas found.
    """
    if not pdf_bytes:
        return []

    if output_dir is None:
        import tempfile
        output_dir = Path(tempfile.mkdtemp())

    try:
        from app.services.extraction.text_extractor import extract_text_blocks
        from app.services.extraction.equation_extractor import extract_equations
        from app.services.extraction.structure_detector import detect_section_headers

        # Extract text blocks for section header detection
        blocks = extract_text_blocks(pdf_bytes)
        if not blocks:
            return []

        # Build topic mapping from section headers
        topic_map = _build_topic_map(blocks)

        # Extract equations using the equation extraction pipeline
        equation_results = extract_equations(pdf_bytes, output_dir=Path(output_dir))

        if not equation_results:
            return []

        entries: list[FormulaLibraryEntry] = []
        for eq in equation_results:
            # Skip low-confidence fallback images as formula entries
            if eq.confidence < 0.4:
                continue

            formula_text = eq.content if eq.content.strip() else eq.raw_extracted_text
            if not formula_text.strip():
                continue

            # Infer topic from the equation's position
            topic = _infer_topic(eq.position_index, topic_map)

            entries.append(
                FormulaLibraryEntry(
                    formula_latex=formula_text,
                    formula_description=None,
                    subject=subject,
                    topic=topic,
                    board=board,
                )
            )

        return entries

    except Exception as exc:
        logger.warning("Formula extraction failed: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_topic_map(blocks) -> dict[int, str]:
    """Return a mapping of {block_index: topic_label} from section headers.

    Formula sheet topic sections (e.g. "Mechanics", "Waves") appear as bold
    or larger-font text headers.  We assign the nearest preceding header as
    the topic for each formula block.
    """
    from app.services.extraction.structure_detector import detect_section_headers

    headers = detect_section_headers(blocks)
    topic_map: dict[int, str] = {}

    if not headers:
        return topic_map

    # Build list of (block_index, topic_text) for each header
    block_text_map = {id(b): i for i, b in enumerate(blocks)}
    header_positions = []
    for h in headers:
        idx = block_text_map.get(id(h), -1)
        if idx >= 0:
            header_positions.append((idx, h.text.strip()))

    header_positions.sort(key=lambda x: x[0])

    # Assign topic label to each subsequent formula up to the next header
    for i, (start_idx, label) in enumerate(header_positions):
        end_idx = header_positions[i + 1][0] if i + 1 < len(header_positions) else len(blocks)
        for block_idx in range(start_idx, end_idx):
            topic_map[block_idx] = label

    return topic_map


def _infer_topic(position_index: int, topic_map: dict[int, str]) -> Optional[str]:
    """Return the topic label for a given equation position index."""
    # Use closest key in topic_map <= position_index
    candidates = [k for k in topic_map if k <= position_index]
    if not candidates:
        return None
    return topic_map[max(candidates)]
