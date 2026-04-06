"""
table_extractor.py — Table detection and extraction from exam PDFs.

Uses pdfplumber's built-in table detection to find and extract tables.
Converts each table to a JSON-serialisable structure:
  rows: list of list of str (first row is typically headers).

Tables are stored as JSON under questions/tables/[question_id]/ by the
pipeline orchestrator.  This module only extracts; storage is handled
upstream.

No AI/ML — pdfplumber uses computer-vision line detection for table boundaries.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class TableResult:
    """A single extracted table.

    Attributes:
        rows: 2D list of cell strings. First row is typically headers.
              None cells are normalised to empty string.
        page_number: 1-based page number where the table appears.
        bbox: (x0, y0, x1, y1) bounding box in PDF points.
        position_index: 0-based index across all tables in the document.
    """

    rows: list[list[str]]
    page_number: int
    bbox: tuple[float, float, float, float]
    position_index: int


def extract_tables(pdf_bytes: bytes) -> list[TableResult]:
    """Extract all tables from a PDF.

    Args:
        pdf_bytes: Raw PDF bytes.

    Returns:
        List of TableResult objects. Empty list on error or no tables found.
    """
    if not pdf_bytes:
        return []

    try:
        import pdfplumber
    except ImportError:
        logger.error("pdfplumber is not installed")
        return []

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            results: list[TableResult] = []
            position_index = 0

            for page_num, page in enumerate(pdf.pages, start=1):
                # pdfplumber table settings — tuned for typical exam paper layouts
                settings = {
                    "vertical_strategy": "lines",
                    "horizontal_strategy": "lines",
                    "intersection_tolerance": 5,
                    "snap_tolerance": 3,
                    "join_tolerance": 3,
                    "edge_min_length": 3,
                    "min_words_vertical": 3,
                    "min_words_horizontal": 1,
                }

                try:
                    tables = page.extract_tables(table_settings=settings)
                except Exception as exc:
                    logger.debug("Table extraction failed on page %d: %s", page_num, exc)
                    tables = []

                if not tables:
                    continue

                # Get table bounding boxes via find_tables
                try:
                    found_tables = page.find_tables(table_settings=settings)
                except Exception:
                    found_tables = []

                for t_idx, raw_table in enumerate(tables):
                    if not raw_table:
                        continue

                    # Normalise: replace None cells with ""
                    rows = [
                        [cell if cell is not None else "" for cell in row]
                        for row in raw_table
                        if any(cell for cell in row)
                    ]

                    if not rows:
                        continue

                    # Get bbox
                    bbox = (0.0, 0.0, float(page.width), float(page.height))
                    if t_idx < len(found_tables):
                        try:
                            t_bbox = found_tables[t_idx].bbox
                            bbox = (
                                float(t_bbox[0]),
                                float(t_bbox[1]),
                                float(t_bbox[2]),
                                float(t_bbox[3]),
                            )
                        except Exception:
                            pass

                    results.append(
                        TableResult(
                            rows=rows,
                            page_number=page_num,
                            bbox=bbox,
                            position_index=position_index,
                        )
                    )
                    position_index += 1

            return results

    except Exception as exc:
        logger.warning("Table extraction failed: %s", exc)
        return []


def table_to_dict(table: TableResult) -> dict[str, Any]:
    """Serialise a TableResult to a JSON-compatible dict."""
    return {
        "rows": table.rows,
        "page_number": table.page_number,
        "bbox": list(table.bbox),
        "position_index": table.position_index,
    }
