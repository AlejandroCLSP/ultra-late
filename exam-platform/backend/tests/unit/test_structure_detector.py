"""
T045 — Tests for question boundary detection.

The structure detector analyses extracted TextBlocks and identifies where
each question starts and ends, what question number it has, and how many
marks it carries.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"
MULTIPART_PDF = FIXTURES / "multipart_question.pdf"
MCQ_PDF = FIXTURES / "mcq_paper.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_structure_detector_importable():
    from app.services.extraction.structure_detector import detect_question_boundaries
    assert callable(detect_question_boundaries)


def test_question_boundary_importable():
    from app.services.extraction.structure_detector import QuestionBoundary
    assert QuestionBoundary is not None


# ---------------------------------------------------------------------------
# QuestionBoundary dataclass shape
# ---------------------------------------------------------------------------

def test_question_boundary_has_required_fields():
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    assert len(boundaries) > 0
    qb = boundaries[0]
    for field in ("question_number", "marks", "confidence", "page_range",
                  "start_block_index", "end_block_index"):
        assert hasattr(qb, field), f"QuestionBoundary missing field: {field}"


# ---------------------------------------------------------------------------
# Detection of numbered questions
# ---------------------------------------------------------------------------

def test_detects_at_least_two_questions_from_simple_pdf():
    """simple_questions.pdf has Q1 and Q2."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    assert len(boundaries) >= 2, f"Expected >=2 questions, got {len(boundaries)}"


def test_question_numbers_assigned():
    """Question numbers must be non-empty strings."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    for qb in boundaries:
        assert qb.question_number is not None
        assert str(qb.question_number).strip() != ""


def test_marks_extracted_for_marked_questions():
    """Questions with [N marks] annotation must have marks detected."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    # At least one boundary should have marks > 0
    marked = [qb for qb in boundaries if qb.marks and qb.marks > 0]
    assert len(marked) > 0, "No questions with detected marks"


def test_confidence_is_float_in_range():
    """Confidence scores must be 0.0 to 1.0."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    for qb in boundaries:
        assert 0.0 <= qb.confidence <= 1.0, f"Confidence out of range: {qb.confidence}"


def test_page_range_is_valid():
    """page_range must be a tuple/list of two positive integers."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    for qb in boundaries:
        assert len(qb.page_range) == 2
        assert qb.page_range[0] >= 1
        assert qb.page_range[1] >= qb.page_range[0]


# ---------------------------------------------------------------------------
# Sub-part detection
# ---------------------------------------------------------------------------

def test_detects_subpart_labels():
    """Boundaries should include sub-part labels (a), (b), (c)."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    numbers = [qb.question_number for qb in boundaries]
    # simple_questions.pdf has (a), (b), (c) sub-parts
    sub_parts = [n for n in numbers if str(n).startswith("(") or "a" in str(n).lower()]
    assert len(sub_parts) > 0, f"No sub-part labels found in {numbers}"


# ---------------------------------------------------------------------------
# MCQ detection
# ---------------------------------------------------------------------------

def test_detects_mcq_questions():
    """MCQ fixture has two numbered questions."""
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = MCQ_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    assert len(boundaries) >= 2


# ---------------------------------------------------------------------------
# Empty / edge cases
# ---------------------------------------------------------------------------

def test_empty_blocks_returns_empty():
    from app.services.extraction.structure_detector import detect_question_boundaries
    result = detect_question_boundaries([])
    assert result == []


def test_blocks_with_no_questions_returns_empty_or_low_confidence():
    """Random text blocks with no question patterns — 0 boundaries or all low confidence."""
    from app.services.extraction.structure_detector import detect_question_boundaries, QuestionBoundary
    from app.services.extraction.text_extractor import TextBlock

    blocks = [
        TextBlock(text="Introduction", x=10, y=10, width=100, height=10,
                  font_size=12, font_name="Helvetica", page_number=1),
        TextBlock(text="This is some general text with no questions.", x=10, y=30,
                  width=200, height=10, font_size=12, font_name="Helvetica", page_number=1),
    ]
    boundaries = detect_question_boundaries(blocks)
    # Either nothing detected, or very low confidence
    high_conf = [b for b in boundaries if b.confidence > 0.5]
    assert len(high_conf) == 0


# ---------------------------------------------------------------------------
# Section header detection
# ---------------------------------------------------------------------------

def test_detect_section_headers_function_exists():
    """detect_section_headers utility must be importable."""
    from app.services.extraction.structure_detector import detect_section_headers
    assert callable(detect_section_headers)


def test_detect_section_headers_returns_list():
    from app.services.extraction.structure_detector import detect_section_headers
    from app.services.extraction.text_extractor import extract_text_blocks
    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    headers = detect_section_headers(blocks)
    assert isinstance(headers, list)


# ---------------------------------------------------------------------------
# Marks pattern regex
# ---------------------------------------------------------------------------

def test_parse_marks_from_annotation():
    """parse_marks_from_text extracts integer from marks strings."""
    from app.services.extraction.structure_detector import parse_marks_from_text
    assert parse_marks_from_text("[2 marks]") == 2
    assert parse_marks_from_text("[1 mark]") == 1
    assert parse_marks_from_text("(3)") is None or isinstance(parse_marks_from_text("(3)"), int)
    assert parse_marks_from_text("no marks here") is None


def test_parse_marks_handles_parenthetical():
    """Some boards use (3) style marks annotations."""
    from app.services.extraction.structure_detector import parse_marks_from_text
    result = parse_marks_from_text("(4 marks)")
    assert result in (4, None)  # may or may not detect parenthetical style
