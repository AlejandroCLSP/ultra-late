"""
confidence_scorer.py — Per-question extraction confidence scoring.

Computes a composite confidence score (0.0–1.0) for each extracted question
based on multiple independent signals:

1. Boundary confidence (0.0–1.0): how clearly was the question number detected?
   - Weight: 50% — dominant factor.
2. Marks detection (bool): were marks explicitly annotated?
   - Weight: 20%.
3. Image extraction completeness: images_extracted / image_count.
   - Weight: 15%.
4. Equation conversion success: equations_latex_converted / equation_count.
   - Weight: 10%.
5. Text extraction yield: overall text extracted vs expected.
   - Weight: 5%.

Questions with composite score < CONFIDENCE_THRESHOLD are flagged for review.
"""

from __future__ import annotations

from dataclasses import dataclass

# Threshold below which a question is flagged for manual review
CONFIDENCE_THRESHOLD: float = 0.7


@dataclass
class ConfidenceInput:
    """All signals required to compute extraction confidence.

    Attributes:
        boundary_confidence: Float 0.0–1.0 from structure detector.
        marks_detected: True if explicit marks annotation found.
        image_count: Number of images expected in this question.
        images_extracted_successfully: Number successfully saved.
        equation_count: Number of math regions detected.
        equations_latex_converted: Number successfully converted to LaTeX.
        table_count: Number of table regions detected.
        tables_extracted_successfully: Number successfully extracted.
        text_extraction_yield: Fraction of expected text that was extracted
                               (0.0 = nothing extracted, 1.0 = fully extracted).
    """

    boundary_confidence: float
    marks_detected: bool
    image_count: int
    images_extracted_successfully: int
    equation_count: int
    equations_latex_converted: int
    table_count: int
    tables_extracted_successfully: int
    text_extraction_yield: float


def compute_question_confidence(inp: ConfidenceInput) -> float:
    """Compute a composite confidence score for an extracted question.

    Args:
        inp: ConfidenceInput with all extraction signals.

    Returns:
        Float in [0.0, 1.0].
    """
    # Weight 1: boundary confidence (50%)
    boundary_score = max(0.0, min(1.0, inp.boundary_confidence))
    weighted_boundary = boundary_score * 0.50

    # Weight 2: marks detection (20%)
    marks_score = 1.0 if inp.marks_detected else 0.0
    weighted_marks = marks_score * 0.20

    # Weight 3: image extraction completeness (15%)
    if inp.image_count > 0:
        image_score = inp.images_extracted_successfully / inp.image_count
    else:
        image_score = 1.0  # no images expected → full score
    weighted_images = max(0.0, min(1.0, image_score)) * 0.15

    # Weight 4: equation LaTeX conversion success (10%)
    if inp.equation_count > 0:
        eq_score = inp.equations_latex_converted / inp.equation_count
    else:
        eq_score = 1.0  # no equations expected → full score
    weighted_equations = max(0.0, min(1.0, eq_score)) * 0.10

    # Weight 5: text extraction yield (5%)
    text_score = max(0.0, min(1.0, inp.text_extraction_yield))
    weighted_text = text_score * 0.05

    composite = (
        weighted_boundary
        + weighted_marks
        + weighted_images
        + weighted_equations
        + weighted_text
    )

    return round(max(0.0, min(1.0, composite)), 4)


def should_flag_for_review(confidence: float) -> bool:
    """Return True if a question with this confidence should be flagged.

    Threshold: questions with confidence < CONFIDENCE_THRESHOLD are flagged.
    Exactly at the threshold is NOT flagged.
    """
    return confidence < CONFIDENCE_THRESHOLD
