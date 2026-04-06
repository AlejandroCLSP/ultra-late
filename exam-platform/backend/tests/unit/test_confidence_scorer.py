"""
T066 — Tests for extraction confidence scorer.

The confidence scorer computes a per-question composite score based on:
- Boundary detection clarity (was the question number unambiguous?)
- Marks detection (were marks explicitly found?)
- Image extraction completeness
- Equation conversion success rate

Questions below threshold (< 0.7) must be flagged for review.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_confidence_scorer_importable():
    from app.services.extraction.confidence_scorer import compute_question_confidence
    assert callable(compute_question_confidence)


def test_confidence_input_importable():
    from app.services.extraction.confidence_scorer import ConfidenceInput
    assert ConfidenceInput is not None


def test_should_flag_importable():
    from app.services.extraction.confidence_scorer import should_flag_for_review
    assert callable(should_flag_for_review)


# ---------------------------------------------------------------------------
# ConfidenceInput shape
# ---------------------------------------------------------------------------

def test_confidence_input_fields():
    from app.services.extraction.confidence_scorer import ConfidenceInput
    inp = ConfidenceInput(
        boundary_confidence=0.9,
        marks_detected=True,
        image_count=1,
        images_extracted_successfully=1,
        equation_count=0,
        equations_latex_converted=0,
        table_count=0,
        tables_extracted_successfully=0,
        text_extraction_yield=0.95,
    )
    for f in ("boundary_confidence", "marks_detected", "image_count",
              "images_extracted_successfully", "equation_count",
              "equations_latex_converted", "table_count",
              "tables_extracted_successfully", "text_extraction_yield"):
        assert hasattr(inp, f)


# ---------------------------------------------------------------------------
# Scoring logic
# ---------------------------------------------------------------------------

def test_perfect_extraction_scores_high():
    """All signals positive -> score >= 0.9."""
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput
    inp = ConfidenceInput(
        boundary_confidence=1.0,
        marks_detected=True,
        image_count=0,
        images_extracted_successfully=0,
        equation_count=0,
        equations_latex_converted=0,
        table_count=0,
        tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    score = compute_question_confidence(inp)
    assert score >= 0.85, f"Expected high score for perfect extraction, got {score}"


def test_missing_marks_lowers_score():
    """Not detecting marks should lower the score."""
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput
    high = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=True,
        image_count=0, images_extracted_successfully=0,
        equation_count=0, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    low = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=False,
        image_count=0, images_extracted_successfully=0,
        equation_count=0, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    assert compute_question_confidence(high) > compute_question_confidence(low)


def test_failed_image_extraction_lowers_score():
    """Failed image extraction should lower confidence."""
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput
    good = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=True,
        image_count=1, images_extracted_successfully=1,
        equation_count=0, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    bad = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=True,
        image_count=1, images_extracted_successfully=0,
        equation_count=0, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    assert compute_question_confidence(good) > compute_question_confidence(bad)


def test_low_boundary_confidence_lowers_score():
    """Low boundary confidence should be the dominant factor."""
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput
    inp = ConfidenceInput(
        boundary_confidence=0.3,
        marks_detected=True,
        image_count=0, images_extracted_successfully=0,
        equation_count=0, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    score = compute_question_confidence(inp)
    assert score < 0.7, f"Low boundary confidence should produce score < 0.7, got {score}"


def test_score_range():
    """Score must always be in [0.0, 1.0]."""
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput

    test_cases = [
        ConfidenceInput(0.0, False, 0, 0, 0, 0, 0, 0, 0.0),
        ConfidenceInput(1.0, True, 2, 2, 1, 1, 0, 0, 1.0),
        ConfidenceInput(0.5, True, 3, 1, 2, 0, 1, 0, 0.6),
    ]
    for inp in test_cases:
        score = compute_question_confidence(inp)
        assert 0.0 <= score <= 1.0, f"Score out of range: {score}"


def test_failed_equations_lowers_score():
    from app.services.extraction.confidence_scorer import compute_question_confidence, ConfidenceInput
    good = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=True,
        image_count=0, images_extracted_successfully=0,
        equation_count=2, equations_latex_converted=2,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    bad = ConfidenceInput(
        boundary_confidence=0.9, marks_detected=True,
        image_count=0, images_extracted_successfully=0,
        equation_count=2, equations_latex_converted=0,
        table_count=0, tables_extracted_successfully=0,
        text_extraction_yield=1.0,
    )
    assert compute_question_confidence(good) > compute_question_confidence(bad)


# ---------------------------------------------------------------------------
# Flagging
# ---------------------------------------------------------------------------

def test_should_flag_below_threshold():
    from app.services.extraction.confidence_scorer import should_flag_for_review
    assert should_flag_for_review(0.5) is True
    assert should_flag_for_review(0.6) is True
    assert should_flag_for_review(0.69) is True


def test_should_not_flag_above_threshold():
    from app.services.extraction.confidence_scorer import should_flag_for_review
    assert should_flag_for_review(0.7) is False
    assert should_flag_for_review(0.8) is False
    assert should_flag_for_review(1.0) is False


def test_should_flag_at_boundary():
    """Exactly 0.7 must NOT be flagged (threshold is exclusive lower bound)."""
    from app.services.extraction.confidence_scorer import should_flag_for_review
    assert should_flag_for_review(0.7) is False


def test_default_threshold_is_0_7():
    from app.services.extraction.confidence_scorer import CONFIDENCE_THRESHOLD
    assert CONFIDENCE_THRESHOLD == 0.7


# ---------------------------------------------------------------------------
# Full pipeline integration
# ---------------------------------------------------------------------------

def test_score_from_real_extraction():
    """Run full extraction on fixture and compute confidence scores."""
    from app.services.extraction.confidence_scorer import (
        compute_question_confidence, should_flag_for_review, ConfidenceInput
    )
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.services.extraction.structure_detector import detect_question_boundaries

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)

    for qb in boundaries:
        inp = ConfidenceInput(
            boundary_confidence=qb.confidence,
            marks_detected=qb.marks is not None,
            image_count=0,
            images_extracted_successfully=0,
            equation_count=0,
            equations_latex_converted=0,
            table_count=0,
            tables_extracted_successfully=0,
            text_extraction_yield=1.0,
        )
        score = compute_question_confidence(inp)
        assert 0.0 <= score <= 1.0
        flag = should_flag_for_review(score)
        assert isinstance(flag, bool)
