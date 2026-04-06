"""
T056 — Tests for reference supplement classifier.

The classifier must identify PDFs that are formula sheets, data booklets,
periodic tables, etc. and classify them as ReferenceSupplement,
skipping normal question boundary detection for these documents.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
FORMULA_PDF = FIXTURES / "formula_sheet.pdf"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_reference_classifier_importable():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    assert callable(classify_reference_supplement)


def test_reference_classifier_result_importable():
    from app.services.extraction.reference_classifier import ReferenceClassifierResult
    assert ReferenceClassifierResult is not None


# ---------------------------------------------------------------------------
# ReferenceClassifierResult shape
# ---------------------------------------------------------------------------

def test_result_fields():
    from app.services.extraction.reference_classifier import ReferenceClassifierResult
    result = ReferenceClassifierResult(
        is_reference_supplement=True,
        document_subtype="formula_sheet",
        confidence=0.95,
        trigger_formula_extraction=True,
    )
    for field_name in ("is_reference_supplement", "document_subtype", "confidence",
                       "trigger_formula_extraction"):
        assert hasattr(result, field_name)


def test_result_is_reference_supplement_is_bool():
    from app.services.extraction.reference_classifier import ReferenceClassifierResult
    r = ReferenceClassifierResult(
        is_reference_supplement=False, document_subtype=None, confidence=0.0,
        trigger_formula_extraction=False
    )
    assert isinstance(r.is_reference_supplement, bool)


# ---------------------------------------------------------------------------
# Detection of formula sheet
# ---------------------------------------------------------------------------

def test_classify_formula_sheet_pdf():
    """formula_sheet.pdf must be classified as ReferenceSupplement."""
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="aqa_physics_formula_sheet.pdf")
    assert result.is_reference_supplement is True


def test_classify_formula_sheet_triggers_formula_extraction():
    """Formula sheets must trigger formula extraction."""
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="formula_sheet.pdf")
    assert result.trigger_formula_extraction is True


def test_classify_formula_sheet_high_confidence():
    """Formula sheet classification must have confidence > 0.7."""
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="formula_sheet.pdf")
    assert result.confidence > 0.7


# ---------------------------------------------------------------------------
# Detection by filename
# ---------------------------------------------------------------------------

def test_filename_formula_sheet_detected():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    # Content check bypassed — filename alone should flag
    result = classify_reference_supplement(b"", filename="AQA-formula-sheet.pdf")
    assert result.is_reference_supplement is True


def test_filename_data_booklet_detected():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    result = classify_reference_supplement(b"", filename="OCR-data-booklet-chemistry.pdf")
    assert result.is_reference_supplement is True


def test_filename_periodic_table_detected():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    result = classify_reference_supplement(b"", filename="periodic-table-insert.pdf")
    assert result.is_reference_supplement is True


def test_filename_past_paper_not_detected():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    result = classify_reference_supplement(b"", filename="AQA-74071-QP-JUN23.pdf")
    assert result.is_reference_supplement is False


def test_filename_mark_scheme_not_detected():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    result = classify_reference_supplement(b"", filename="AQA-74071-MS-JUN23.pdf")
    assert result.is_reference_supplement is False


# ---------------------------------------------------------------------------
# Detection by PDF content
# ---------------------------------------------------------------------------

def test_regular_question_paper_not_reference():
    """A normal question paper should NOT be classified as reference supplement."""
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="AQA-74071-QP-JUN23.pdf")
    assert result.is_reference_supplement is False


# ---------------------------------------------------------------------------
# Document subtypes
# ---------------------------------------------------------------------------

def test_document_subtype_is_string_or_none():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="formula_sheet.pdf")
    assert result.document_subtype is None or isinstance(result.document_subtype, str)


def test_formula_sheet_subtype_label():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    result = classify_reference_supplement(b"", filename="formula_sheet.pdf")
    if result.document_subtype:
        assert "formula" in result.document_subtype.lower()


# ---------------------------------------------------------------------------
# Confidence range
# ---------------------------------------------------------------------------

def test_confidence_in_range():
    from app.services.extraction.reference_classifier import classify_reference_supplement
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = classify_reference_supplement(pdf_bytes, filename="test.pdf")
    assert 0.0 <= result.confidence <= 1.0
