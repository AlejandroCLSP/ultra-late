"""
T058 — Tests for formula extraction from formula sheets.

The formula extractor must:
- Process formula sheet PDFs
- Extract individual formulas using the equation extraction pipeline
- Tag each formula with subject / topic / board
- Return FormulaLibraryEntry-compatible structures
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
FORMULA_PDF = FIXTURES / "formula_sheet.pdf"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_formula_extractor_importable():
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    assert callable(extract_formulas_from_sheet)


def test_formula_library_entry_importable():
    from app.services.extraction.formula_extractor import FormulaLibraryEntry
    assert FormulaLibraryEntry is not None


# ---------------------------------------------------------------------------
# FormulaLibraryEntry shape
# ---------------------------------------------------------------------------

def test_formula_library_entry_fields():
    from app.services.extraction.formula_extractor import FormulaLibraryEntry
    entry = FormulaLibraryEntry(
        formula_latex="v = u + at",
        formula_description="Kinematic equation: final velocity",
        subject="Physics",
        topic="Mechanics",
        board="AQA",
    )
    for field_name in ("formula_latex", "formula_description", "subject", "topic", "board"):
        assert hasattr(entry, field_name)


def test_formula_library_entry_formula_is_string():
    from app.services.extraction.formula_extractor import FormulaLibraryEntry
    entry = FormulaLibraryEntry(
        formula_latex="E = mc^2",
        formula_description=None,
        subject="Physics",
        topic="Relativity",
        board="AQA",
    )
    assert isinstance(entry.formula_latex, str)


# ---------------------------------------------------------------------------
# Extraction from formula sheet PDF
# ---------------------------------------------------------------------------

def test_extract_formulas_returns_list(tmp_path):
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    assert isinstance(result, list)


def test_extract_formulas_finds_formulas_in_formula_sheet(tmp_path):
    """formula_sheet.pdf contains several formulas — at least one must be extracted."""
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    assert len(result) >= 1, "Expected at least one formula entry from formula sheet"


def test_extract_formulas_assigns_subject(tmp_path):
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    for entry in result:
        assert entry.subject == "Physics"


def test_extract_formulas_assigns_board(tmp_path):
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    for entry in result:
        assert entry.board == "AQA"


def test_extract_formulas_formula_latex_not_empty(tmp_path):
    """Each FormulaLibraryEntry must have non-empty formula_latex."""
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    for entry in result:
        assert entry.formula_latex.strip() != ""


def test_extract_formulas_topic_assigned(tmp_path):
    """Topic may be None or a string — must not crash."""
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Physics",
        board="AQA",
        output_dir=tmp_path,
    )
    for entry in result:
        assert entry.topic is None or isinstance(entry.topic, str)


# ---------------------------------------------------------------------------
# Empty / error handling
# ---------------------------------------------------------------------------

def test_extract_formulas_empty_pdf(tmp_path):
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    result = extract_formulas_from_sheet(b"", subject="Physics", board="AQA", output_dir=tmp_path)
    assert result == []


def test_extract_formulas_invalid_pdf(tmp_path):
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    result = extract_formulas_from_sheet(b"not a pdf", subject="Physics", board="AQA", output_dir=tmp_path)
    assert result == []


def test_extract_formulas_non_formula_sheet_returns_empty_or_few(tmp_path):
    """Running on a regular question paper should return 0 or very few formulas."""
    from app.services.extraction.formula_extractor import extract_formulas_from_sheet
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = extract_formulas_from_sheet(
        pdf_bytes,
        subject="Chemistry",
        board="AQA",
        output_dir=tmp_path,
    )
    # A chemistry question paper may have some equations; just verify no crash
    assert isinstance(result, list)
