"""
T043 — Tests for PDF text extractor.

The text extractor must return structured text blocks with position data
(x, y, font_size, font_name), preserve layout, and handle multi-column
detection.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"
MULTIPART_PDF = FIXTURES / "multipart_question.pdf"
MCQ_PDF = FIXTURES / "mcq_paper.pdf"


# ---------------------------------------------------------------------------
# Structural / import tests
# ---------------------------------------------------------------------------

def test_text_extractor_importable():
    """Module must be importable."""
    from app.services.extraction.text_extractor import extract_text_blocks
    assert callable(extract_text_blocks)


def test_text_block_dataclass_importable():
    """TextBlock dataclass must be importable."""
    from app.services.extraction.text_extractor import TextBlock
    assert hasattr(TextBlock, "__dataclass_fields__") or hasattr(TextBlock, "_fields")


# ---------------------------------------------------------------------------
# Basic extraction
# ---------------------------------------------------------------------------

def test_extract_returns_list(tmp_path):
    """extract_text_blocks must return a list."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = extract_text_blocks(pdf_bytes)
    assert isinstance(result, list)


def test_extract_non_empty_for_valid_pdf():
    """Non-empty PDF produces at least one text block."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    assert len(blocks) > 0


def test_extract_empty_bytes_returns_empty():
    """Passing empty bytes returns an empty list without raising."""
    from app.services.extraction.text_extractor import extract_text_blocks
    result = extract_text_blocks(b"")
    assert result == []


def test_extract_invalid_pdf_returns_empty():
    """Passing obviously non-PDF bytes returns empty list."""
    from app.services.extraction.text_extractor import extract_text_blocks
    result = extract_text_blocks(b"not a pdf at all")
    assert result == []


# ---------------------------------------------------------------------------
# TextBlock field checks
# ---------------------------------------------------------------------------

def test_text_block_has_required_fields():
    """Each TextBlock must expose text, x, y, width, height, font_size, font_name, page_number."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    assert len(blocks) > 0
    block = blocks[0]
    for field in ("text", "x", "y", "width", "height", "font_size", "font_name", "page_number"):
        assert hasattr(block, field), f"TextBlock missing field: {field}"


def test_text_block_text_is_string():
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    for b in blocks:
        assert isinstance(b.text, str)


def test_text_block_coordinates_are_numeric():
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    for b in blocks:
        assert isinstance(b.x, (int, float))
        assert isinstance(b.y, (int, float))
        assert isinstance(b.width, (int, float))
        assert isinstance(b.height, (int, float))


def test_text_block_page_number_is_positive_integer():
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    for b in blocks:
        assert isinstance(b.page_number, int)
        assert b.page_number >= 1


def test_text_block_font_size_positive():
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    for b in blocks:
        assert b.font_size is None or b.font_size > 0


# ---------------------------------------------------------------------------
# Content correctness
# ---------------------------------------------------------------------------

def test_extracts_question_number_text():
    """Extracted blocks must include question number text."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    all_text = " ".join(b.text for b in blocks)
    # Our fixture has questions 1 and 2
    assert "1" in all_text
    assert "2" in all_text


def test_extracts_marks_annotations():
    """[2 marks] and [1 mark] should appear in extracted text."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    all_text = " ".join(b.text for b in blocks)
    assert "marks" in all_text.lower() or "mark" in all_text.lower()


def test_extracts_subpart_labels():
    """Sub-part labels (a), (b), (c) should appear."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    all_text = " ".join(b.text for b in blocks)
    assert "(a)" in all_text or "a)" in all_text


# ---------------------------------------------------------------------------
# Multi-page support
# ---------------------------------------------------------------------------

def test_multipage_pdf_has_blocks_from_multiple_pages():
    """Multipart fixture spans 2 pages — blocks from both pages present."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = MULTIPART_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    page_numbers = {b.page_number for b in blocks}
    assert len(page_numbers) >= 2, f"Expected blocks from >=2 pages, got: {page_numbers}"


# ---------------------------------------------------------------------------
# Column detection
# ---------------------------------------------------------------------------

def test_column_detection_returns_bool_or_int():
    """detect_columns utility must return a valid column count."""
    from app.services.extraction.text_extractor import detect_columns
    pdf_bytes = SIMPLE_PDF.read_bytes()
    cols = detect_columns(pdf_bytes, page_number=1)
    assert isinstance(cols, int)
    assert cols >= 1


def test_single_column_pdf_detected_as_one():
    """Simple AQA fixture is single-column."""
    from app.services.extraction.text_extractor import detect_columns
    pdf_bytes = SIMPLE_PDF.read_bytes()
    cols = detect_columns(pdf_bytes, page_number=1)
    assert cols == 1


# ---------------------------------------------------------------------------
# Page filter
# ---------------------------------------------------------------------------

def test_extract_specific_page_only():
    """extract_text_blocks with page_numbers arg returns only those pages."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = MULTIPART_PDF.read_bytes()
    blocks_p1 = extract_text_blocks(pdf_bytes, page_numbers=[1])
    assert all(b.page_number == 1 for b in blocks_p1)


def test_extract_page_out_of_range_returns_empty():
    """Requesting a page that doesn't exist returns empty list."""
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes, page_numbers=[999])
    assert blocks == []
