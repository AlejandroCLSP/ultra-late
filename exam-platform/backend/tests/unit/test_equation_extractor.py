"""
T051 — Tests for equation detection and extraction.

The equation extractor must:
- Detect mathematical content regions using font analysis and Unicode ranges
- Attempt rule-based LaTeX conversion
- Fall back to image crop when LaTeX conversion confidence is low
- Handle inline vs display equations
- Handle fractions (stacked blocks), exponents (y-offset), Greek letters
"""

import pytest
from pathlib import Path
import tempfile

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
EQUATION_PDF = FIXTURES / "equation_paper.pdf"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_equation_extractor_importable():
    from app.services.extraction.equation_extractor import extract_equations
    assert callable(extract_equations)


def test_equation_result_importable():
    from app.services.extraction.equation_extractor import EquationResult
    assert EquationResult is not None


def test_detect_math_content_importable():
    from app.services.extraction.equation_extractor import detect_math_content
    assert callable(detect_math_content)


# ---------------------------------------------------------------------------
# EquationResult shape
# ---------------------------------------------------------------------------

def test_equation_result_fields():
    """EquationResult must expose all required fields."""
    from app.services.extraction.equation_extractor import EquationResult
    from app.models import EquationFormat, EquationDisplayType
    result = EquationResult(
        format=EquationFormat.LATEX,
        content="x^2 + 1",
        raw_extracted_text="x^2 + 1",
        display_type=EquationDisplayType.INLINE,
        position_index=0,
        fallback_image_path=None,
        confidence=0.8,
    )
    for field_name in ("format", "content", "raw_extracted_text", "display_type",
                       "position_index", "fallback_image_path", "confidence"):
        assert hasattr(result, field_name)


# ---------------------------------------------------------------------------
# detect_math_content on text blocks
# ---------------------------------------------------------------------------

def test_detect_math_content_returns_list():
    from app.services.extraction.equation_extractor import detect_math_content
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="2x^2 - 5x + 3 = 0", x=20, y=100, width=150, height=12,
                  font_size=12, font_name="Helvetica", page_number=1),
        TextBlock(text="Normal text", x=20, y=120, width=80, height=12,
                  font_size=12, font_name="Helvetica", page_number=1),
    ]
    result = detect_math_content(blocks)
    assert isinstance(result, list)


def test_detect_math_content_flags_equation_block():
    """Block with 'x^2' should be flagged as containing math."""
    from app.services.extraction.equation_extractor import detect_math_content, MathRegion
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="2x^2 - 5x + 3 = 0", x=20, y=100, width=150, height=12,
                  font_size=12, font_name="Helvetica", page_number=1),
    ]
    regions = detect_math_content(blocks)
    assert len(regions) >= 1
    assert all(isinstance(r, MathRegion) for r in regions)


def test_detect_math_content_ignores_plain_text():
    """Plain English sentences should not be flagged as math regions."""
    from app.services.extraction.equation_extractor import detect_math_content
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="State the meaning of relative atomic mass.", x=20, y=100,
                  width=200, height=12, font_size=12, font_name="Helvetica", page_number=1),
        TextBlock(text="Describe the role of the palisade mesophyll.", x=20, y=120,
                  width=200, height=12, font_size=12, font_name="Helvetica", page_number=1),
    ]
    regions = detect_math_content(blocks)
    assert len(regions) == 0


def test_detect_math_content_flags_greek_unicode():
    """Blocks containing Greek letters should be flagged."""
    from app.services.extraction.equation_extractor import detect_math_content
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="\u03b1 + \u03b2 = \u03b3", x=20, y=100, width=80, height=12,
                  font_size=12, font_name="Helvetica", page_number=1),
    ]
    regions = detect_math_content(blocks)
    assert len(regions) >= 1


def test_detect_math_content_flags_math_operators():
    """Blocks with mathematical operators (summation, integral) should be flagged."""
    from app.services.extraction.equation_extractor import detect_math_content
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="\u2211 n = n(n+1)/2", x=20, y=100, width=100, height=12,
                  font_size=12, font_name="Helvetica", page_number=1),
    ]
    regions = detect_math_content(blocks)
    assert len(regions) >= 1


def test_detect_math_font_name_detection():
    """Blocks with math font names should be flagged."""
    from app.services.extraction.equation_extractor import detect_math_content
    from app.services.extraction.text_extractor import TextBlock
    blocks = [
        TextBlock(text="x", x=20, y=100, width=10, height=12,
                  font_size=12, font_name="CambriaMath", page_number=1),
    ]
    regions = detect_math_content(blocks)
    assert len(regions) >= 1


# ---------------------------------------------------------------------------
# extract_equations from PDF
# ---------------------------------------------------------------------------

def test_extract_equations_returns_list(tmp_path):
    from app.services.extraction.equation_extractor import extract_equations
    pdf_bytes = EQUATION_PDF.read_bytes()
    results = extract_equations(pdf_bytes, output_dir=tmp_path)
    assert isinstance(results, list)


def test_extract_equations_empty_returns_empty(tmp_path):
    from app.services.extraction.equation_extractor import extract_equations
    assert extract_equations(b"", output_dir=tmp_path) == []


def test_extract_equations_invalid_returns_empty(tmp_path):
    from app.services.extraction.equation_extractor import extract_equations
    assert extract_equations(b"not a pdf", output_dir=tmp_path) == []


def test_extract_equations_format_is_valid_enum(tmp_path):
    """All returned EquationResult.format values must be EquationFormat enum members."""
    from app.services.extraction.equation_extractor import extract_equations
    from app.models import EquationFormat
    pdf_bytes = EQUATION_PDF.read_bytes()
    results = extract_equations(pdf_bytes, output_dir=tmp_path)
    for r in results:
        assert isinstance(r.format, EquationFormat)


def test_extract_equations_confidence_in_range(tmp_path):
    """All EquationResult.confidence values must be 0.0 to 1.0."""
    from app.services.extraction.equation_extractor import extract_equations
    pdf_bytes = EQUATION_PDF.read_bytes()
    results = extract_equations(pdf_bytes, output_dir=tmp_path)
    for r in results:
        assert 0.0 <= r.confidence <= 1.0


def test_extract_equations_display_type_valid(tmp_path):
    """All display_type values must be EquationDisplayType enum members."""
    from app.services.extraction.equation_extractor import extract_equations
    from app.models import EquationDisplayType
    pdf_bytes = EQUATION_PDF.read_bytes()
    results = extract_equations(pdf_bytes, output_dir=tmp_path)
    for r in results:
        assert isinstance(r.display_type, EquationDisplayType)


# ---------------------------------------------------------------------------
# LaTeX conversion helpers
# ---------------------------------------------------------------------------

def test_text_to_latex_importable():
    from app.services.extraction.equation_extractor import text_to_latex
    assert callable(text_to_latex)


def test_text_to_latex_basic_power():
    from app.services.extraction.equation_extractor import text_to_latex
    result = text_to_latex("x^2 + 1")
    assert isinstance(result, str)
    # Should contain ^2 or ^{2} in LaTeX
    assert "^" in result or "2" in result


def test_text_to_latex_returns_string_always():
    from app.services.extraction.equation_extractor import text_to_latex
    for text in ["", "x = 1", "complex/expression", "\u03b1+\u03b2"]:
        result = text_to_latex(text)
        assert isinstance(result, str)


def test_is_math_font_importable():
    from app.services.extraction.equation_extractor import is_math_font
    assert callable(is_math_font)


def test_is_math_font_detects_known_math_fonts():
    from app.services.extraction.equation_extractor import is_math_font
    assert is_math_font("CambriaMath") is True
    assert is_math_font("Symbol") is True
    assert is_math_font("MTExtra") is True
    assert is_math_font("Helvetica") is False
    assert is_math_font(None) is False
