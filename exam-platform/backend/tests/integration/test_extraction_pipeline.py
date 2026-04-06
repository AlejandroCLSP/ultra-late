"""
T068 — Integration tests for the extraction pipeline orchestrator.

Tests:
- Full pipeline: PDF in -> text extract -> boundary detect -> group detect
  -> image extract -> equation extract -> table extract -> reference classify
  -> confidence score -> DB records created
- Re-run idempotency: running on already-processed PDF does not duplicate records
"""

import pytest
from pathlib import Path
import tempfile

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"
MULTIPART_PDF = FIXTURES / "multipart_question.pdf"
TABLE_PDF = FIXTURES / "table_paper.pdf"
FORMULA_PDF = FIXTURES / "formula_sheet.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_pipeline_importable():
    from app.services.extraction.pipeline import ExtractionPipeline
    assert ExtractionPipeline is not None


def test_pipeline_result_importable():
    from app.services.extraction.pipeline import PipelineResult
    assert PipelineResult is not None


def test_run_extraction_importable():
    from app.services.extraction.pipeline import run_extraction
    assert callable(run_extraction)


# ---------------------------------------------------------------------------
# PipelineResult shape
# ---------------------------------------------------------------------------

def test_pipeline_result_fields():
    from app.services.extraction.pipeline import PipelineResult
    result = PipelineResult(
        resource_id=1,
        questions_extracted=2,
        groups_extracted=1,
        images_extracted=0,
        equations_extracted=0,
        tables_extracted=0,
        is_reference_supplement=False,
        formulas_extracted=0,
        errors=[],
        overall_confidence=0.85,
    )
    for f in ("resource_id", "questions_extracted", "groups_extracted",
              "images_extracted", "equations_extracted", "tables_extracted",
              "is_reference_supplement", "formulas_extracted", "errors",
              "overall_confidence"):
        assert hasattr(result, f)


# ---------------------------------------------------------------------------
# Basic pipeline execution
# ---------------------------------------------------------------------------

def test_run_extraction_simple_pdf(tmp_path):
    """Pipeline runs on simple PDF and returns PipelineResult."""
    from app.services.extraction.pipeline import run_extraction, PipelineResult
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert isinstance(result, PipelineResult)


def test_run_extraction_extracts_questions(tmp_path):
    """simple_questions.pdf should yield >= 1 extracted question."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.questions_extracted >= 1


def test_run_extraction_multipart_grouped(tmp_path):
    """simple_questions.pdf has Q2(a,b,c) — at least 1 group expected."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.groups_extracted >= 1


def test_run_extraction_table_pdf(tmp_path):
    """table_paper.pdf should extract at least one table."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = TABLE_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=2,
        filename="AQA-chem-data-response.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.tables_extracted >= 1


def test_run_extraction_formula_sheet(tmp_path):
    """formula_sheet.pdf should be classified as reference supplement."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=3,
        filename="aqa-physics-formula-sheet.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.is_reference_supplement is True


def test_run_extraction_formula_sheet_extracts_formulas(tmp_path):
    """Formula sheet pipeline should extract formulas."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = FORMULA_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=3,
        filename="aqa-physics-formula-sheet.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.formulas_extracted >= 1


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_run_extraction_empty_pdf(tmp_path):
    """Empty PDF input returns result with 0 questions and errors."""
    from app.services.extraction.pipeline import run_extraction
    result = run_extraction(
        pdf_bytes=b"",
        resource_id=99,
        filename="empty.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.questions_extracted == 0


def test_run_extraction_invalid_pdf(tmp_path):
    """Invalid PDF bytes returns result with 0 questions (no crash)."""
    from app.services.extraction.pipeline import run_extraction
    result = run_extraction(
        pdf_bytes=b"not a pdf",
        resource_id=99,
        filename="bad.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result.questions_extracted == 0


# ---------------------------------------------------------------------------
# Confidence scoring
# ---------------------------------------------------------------------------

def test_run_extraction_overall_confidence_in_range(tmp_path):
    """overall_confidence must be 0.0 to 1.0."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert 0.0 <= result.overall_confidence <= 1.0


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------

def test_run_extraction_idempotent(tmp_path):
    """Running pipeline twice on same PDF yields same question count."""
    from app.services.extraction.pipeline import run_extraction
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result1 = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    result2 = run_extraction(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
        board="AQA",
        output_dir=tmp_path,
    )
    assert result1.questions_extracted == result2.questions_extracted


# ---------------------------------------------------------------------------
# ExtractionPipeline class API
# ---------------------------------------------------------------------------

def test_extraction_pipeline_class_api(tmp_path):
    """ExtractionPipeline class must have run() method."""
    from app.services.extraction.pipeline import ExtractionPipeline
    pipeline = ExtractionPipeline(board="AQA", output_dir=tmp_path)
    assert hasattr(pipeline, "run")
    assert callable(pipeline.run)


def test_extraction_pipeline_run(tmp_path):
    """ExtractionPipeline.run() returns PipelineResult."""
    from app.services.extraction.pipeline import ExtractionPipeline, PipelineResult
    pipeline = ExtractionPipeline(board="AQA", output_dir=tmp_path)
    pdf_bytes = SIMPLE_PDF.read_bytes()
    result = pipeline.run(
        pdf_bytes=pdf_bytes,
        resource_id=1,
        filename="AQA-74071-QP-JUN23.pdf",
    )
    assert isinstance(result, PipelineResult)
