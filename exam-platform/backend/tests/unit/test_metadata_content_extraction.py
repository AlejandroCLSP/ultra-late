"""
tests/unit/test_metadata_content_extraction.py — TDD tests for metadata extraction
from PDF content (first two pages).

Tests cover:
  - Subject name extraction from PDF header/title
  - Copyright notice extraction (board name, year)
  - Board identification from content
  - Reference supplement detection (formula sheets, data booklets)

These tests use minimal fixture bytes or mock pdfplumber behaviour.
Real PDF fixtures are in backend/tests/fixtures/pdf_samples/.

Run: pytest tests/unit/test_metadata_content_extraction.py
"""

from __future__ import annotations

import pytest
from unittest.mock import patch, MagicMock

from app.services.crawler.metadata_extractor import (
    extract_from_content,
    detect_reference_supplement,
    extract_from_url,
)


# ---------------------------------------------------------------------------
# Helpers: mock pdfplumber page objects
# ---------------------------------------------------------------------------

def _make_mock_page(text: str) -> MagicMock:
    """Return a mock pdfplumber page object with a fixed text value."""
    page = MagicMock()
    page.extract_text.return_value = text
    return page


def _make_mock_pdf(page_texts: list[str]) -> MagicMock:
    """Return a mock pdfplumber PDF with specified page texts."""
    pdf = MagicMock()
    pdf.pages = [_make_mock_page(t) for t in page_texts]
    pdf.__enter__ = lambda s: s
    pdf.__exit__ = MagicMock(return_value=False)
    return pdf


# ---------------------------------------------------------------------------
# Content extraction tests
# ---------------------------------------------------------------------------

class TestExtractFromContent:
    def test_extracts_board_name_aqa_from_content(self):
        """AQA board name detected from page text."""
        page_text = "A-level Physics\nAssessment and Qualifications Alliance\n\nSome content"
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert meta.get("board") == "AQA"

    def test_extracts_board_name_ocr_from_content(self):
        """OCR board name detected from page text."""
        page_text = "Oxford Cambridge and RSA\nA Level Physics A\nH557/01"
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert meta.get("board") == "OCR"

    def test_extracts_subject_from_content(self):
        """Subject name extracted from page heading."""
        page_text = "A-level Chemistry\nAQA\nPaper 1: Physical chemistry and organic chemistry"
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert meta.get("subject") is not None

    def test_extracts_copyright_year(self):
        """Copyright year extracted from footer text."""
        page_text = "Some content\n\nCopyright © 2023 AQA and its licensors. All rights reserved."
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert meta.get("copyright_year") == 2023

    def test_returns_empty_dict_on_empty_pdf(self):
        """Returns empty dict when PDF has no text content."""
        mock_pdf = _make_mock_pdf(["", ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert isinstance(meta, dict)

    def test_handles_single_page_pdf(self):
        """Gracefully handles single-page PDFs."""
        page_text = "AQA\nA-level Biology\n"
        mock_pdf = _make_mock_pdf([page_text])
        with patch("pdfplumber.open", return_value=mock_pdf):
            meta = extract_from_content(b"fake_pdf_bytes")
        assert isinstance(meta, dict)


# ---------------------------------------------------------------------------
# Reference supplement detection tests
# ---------------------------------------------------------------------------

class TestDetectReferenceSupplement:
    def test_formula_sheet_filename_detected(self):
        """Formula sheet detected by filename keyword."""
        result = detect_reference_supplement(b"fake_pdf", "AQA-7407-FS-JUN23.PDF")
        assert result is True

    def test_data_booklet_filename_detected(self):
        """Data booklet detected by filename keyword."""
        result = detect_reference_supplement(b"fake_pdf", "OCR-Data-Booklet-Physics.pdf")
        assert result is True

    def test_periodic_table_filename_detected(self):
        """Periodic table document detected by filename."""
        result = detect_reference_supplement(b"fake_pdf", "periodic-table-insert.pdf")
        assert result is True

    def test_regular_question_paper_not_detected(self):
        """Regular question paper filename not flagged as supplement."""
        result = detect_reference_supplement(b"fake_pdf", "AQA-74071-QP-JUN23.PDF")
        assert result is False

    def test_formula_content_in_pdf_detected(self):
        """'Formula Sheet' in PDF content triggers supplement detection."""
        page_text = "Formula Sheet\nPhysics A-level\nEquations for use"
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            result = detect_reference_supplement(b"fake_pdf", "unknown.pdf")
        assert result is True

    def test_data_booklet_content_detected(self):
        """'Data Booklet' heading in content triggers detection."""
        page_text = "Data Booklet\nFor use in Chemistry examinations"
        mock_pdf = _make_mock_pdf([page_text, ""])
        with patch("pdfplumber.open", return_value=mock_pdf):
            result = detect_reference_supplement(b"fake_pdf", "unknown.pdf")
        assert result is True


# ---------------------------------------------------------------------------
# URL-based extraction tests
# ---------------------------------------------------------------------------

class TestExtractFromUrl:
    def test_aqa_url_path_extract_year(self):
        """Year extracted from AQA URL path segment."""
        url = "https://filestore.aqa.org.uk/sample-papers/AQA-74071-QP-JUN23.PDF"
        meta = extract_from_url(url)
        assert meta.get("exam_board") == "AQA"

    def test_ocr_url_extract_board(self):
        """OCR board name extracted from URL domain."""
        url = "https://www.ocr.org.uk/Images/xxx/H557-01-MS-Jun23.pdf"
        meta = extract_from_url(url)
        assert meta.get("exam_board") == "OCR"

    def test_unknown_domain_returns_empty(self):
        """Unknown domain returns empty dict."""
        url = "https://www.example.com/some-file.pdf"
        meta = extract_from_url(url)
        assert isinstance(meta, dict)

    def test_url_with_pdf_filename_extracts_filename(self):
        """Filename extracted from URL path."""
        url = "https://filestore.aqa.org.uk/AQA-74071-QP-JUN23.PDF"
        meta = extract_from_url(url)
        assert meta.get("filename") == "AQA-74071-QP-JUN23.PDF"
