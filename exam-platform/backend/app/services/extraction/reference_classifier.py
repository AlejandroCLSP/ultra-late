"""
reference_classifier.py — Reference supplement PDF classification.

Identifies PDFs that are formula sheets, data booklets, periodic tables,
and other reference documents that should NOT be processed for individual
question extraction.

Classification uses two independent signals:
1. Filename pattern matching (fast, zero-overhead).
2. PDF content analysis: page title / header text extraction.

A document is classified as ReferenceSupplement if either signal fires with
sufficient confidence.

No AI/ML — purely pattern-based detection.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Filename patterns
# ---------------------------------------------------------------------------

_REFERENCE_FILENAME_PATTERNS = [
    (re.compile(r"formula[\s_\-]?sheet", re.IGNORECASE), "formula_sheet"),
    (re.compile(r"formulae[\s_\-]?sheet", re.IGNORECASE), "formula_sheet"),
    (re.compile(r"formula[\s_\-]?book(let)?", re.IGNORECASE), "formula_sheet"),
    (re.compile(r"data[\s_\-]?booklet", re.IGNORECASE), "data_booklet"),
    (re.compile(r"data[\s_\-]?sheet", re.IGNORECASE), "data_sheet"),
    (re.compile(r"periodic[\s_\-]?table", re.IGNORECASE), "periodic_table"),
    (re.compile(r"insert", re.IGNORECASE), "insert"),
    (re.compile(r"reference[\s_\-]?material", re.IGNORECASE), "reference_material"),
    (re.compile(r"resource[\s_\-]?booklet", re.IGNORECASE), "resource_booklet"),
    (re.compile(r"source[\s_\-]?booklet", re.IGNORECASE), "source_booklet"),
]

# Patterns that indicate the document is a QUESTION PAPER (not reference)
_QUESTION_PAPER_PATTERNS = [
    re.compile(r"-QP-", re.IGNORECASE),
    re.compile(r"question[\s_\-]paper", re.IGNORECASE),
    re.compile(r"-MS-", re.IGNORECASE),       # mark scheme
    re.compile(r"mark[\s_\-]scheme", re.IGNORECASE),
    re.compile(r"examiner[\s_\-]report", re.IGNORECASE),
]

# Content patterns — searched in first-page text
_CONTENT_PATTERNS = [
    (re.compile(r"formula\s*sheet", re.IGNORECASE), "formula_sheet", 0.85),
    (re.compile(r"formulae\s*sheet", re.IGNORECASE), "formula_sheet", 0.85),
    (re.compile(r"data\s*booklet", re.IGNORECASE), "data_booklet", 0.85),
    (re.compile(r"data\s*sheet", re.IGNORECASE), "data_sheet", 0.80),
    (re.compile(r"periodic\s*table", re.IGNORECASE), "periodic_table", 0.90),
    (re.compile(r"reference\s*material", re.IGNORECASE), "reference_material", 0.80),
    (re.compile(r"resource\s*booklet", re.IGNORECASE), "resource_booklet", 0.80),
]


@dataclass
class ReferenceClassifierResult:
    """Result of reference supplement classification.

    Attributes:
        is_reference_supplement: True if the document is a reference supplement.
        document_subtype: String label (e.g. "formula_sheet", "data_booklet").
                          None if not a reference supplement.
        confidence: 0.0–1.0 classification confidence.
        trigger_formula_extraction: True if this is a formula sheet and
                                    individual formula extraction should run.
    """

    is_reference_supplement: bool
    document_subtype: Optional[str]
    confidence: float
    trigger_formula_extraction: bool


def classify_reference_supplement(
    pdf_bytes: bytes,
    filename: str = "",
) -> ReferenceClassifierResult:
    """Classify a PDF as a reference supplement or not.

    Args:
        pdf_bytes: Raw PDF bytes (may be empty; filename used in that case).
        filename: Original filename of the PDF.

    Returns:
        ReferenceClassifierResult.
    """
    # Default result
    result = ReferenceClassifierResult(
        is_reference_supplement=False,
        document_subtype=None,
        confidence=0.0,
        trigger_formula_extraction=False,
    )

    # Step 1: filename-based detection (fast path)
    filename_result = _classify_by_filename(filename)
    if filename_result:
        subtype, confidence = filename_result
        return ReferenceClassifierResult(
            is_reference_supplement=True,
            document_subtype=subtype,
            confidence=confidence,
            trigger_formula_extraction=_should_extract_formulas(subtype),
        )

    # Step 2: content-based detection
    if not pdf_bytes:
        return result

    content_result = _classify_by_content(pdf_bytes)
    if content_result:
        subtype, confidence = content_result
        return ReferenceClassifierResult(
            is_reference_supplement=True,
            document_subtype=subtype,
            confidence=confidence,
            trigger_formula_extraction=_should_extract_formulas(subtype),
        )

    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _classify_by_filename(filename: str) -> Optional[tuple[str, float]]:
    """Match filename against reference supplement patterns.

    Returns (subtype, confidence) if matched, else None.
    """
    if not filename:
        return None

    # If it looks like a question paper, skip
    for qp_pattern in _QUESTION_PAPER_PATTERNS:
        if qp_pattern.search(filename):
            return None

    for pattern, subtype in _REFERENCE_FILENAME_PATTERNS:
        if pattern.search(filename):
            return subtype, 0.90

    return None


def _classify_by_content(pdf_bytes: bytes) -> Optional[tuple[str, float]]:
    """Extract text from the first two pages and check against content patterns.

    Returns (subtype, confidence) if matched, else None.
    """
    try:
        import pdfplumber
    except ImportError:
        return None

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if not pdf.pages:
                return None

            # Extract text from first two pages only
            pages_to_check = pdf.pages[:2]
            full_text = ""
            for page in pages_to_check:
                text = page.extract_text() or ""
                full_text += text + "\n"

            if not full_text.strip():
                return None

            for pattern, subtype, confidence in _CONTENT_PATTERNS:
                if pattern.search(full_text):
                    return subtype, confidence

    except Exception as exc:
        logger.debug("Content-based classification failed: %s", exc)

    return None


def _should_extract_formulas(subtype: Optional[str]) -> bool:
    """Return True if this document type warrants individual formula extraction."""
    if not subtype:
        return False
    return subtype in ("formula_sheet", "data_sheet", "data_booklet")
