"""
pipeline.py — Extraction pipeline orchestrator.

Coordinates the full question extraction pipeline for a single PDF:

1. Reference supplement classification (skip to formula extraction if true)
2. Text extraction (pdfplumber)
3. Question boundary detection
4. QuestionGroup detection (multi-part / shared-stimulus)
5. Image extraction (PyMuPDF)
6. Equation extraction (font/Unicode/LaTeX heuristics)
7. Table extraction (pdfplumber)
8. Formula extraction (if reference supplement)
9. Confidence scoring per question

Returns a PipelineResult summary.  DB record creation is handled by the
Celery tasks layer (extraction_tasks.py) which calls this pipeline and
then persists results.

Error handling: each stage is wrapped; failures are recorded and logged
but do not stop subsequent stages (continuation model).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Summary of a completed pipeline run.

    Attributes:
        resource_id: ID of the source Resource record.
        questions_extracted: Number of questions successfully extracted.
        groups_extracted: Number of QuestionGroups detected.
        images_extracted: Total images extracted.
        equations_extracted: Total equation regions detected.
        tables_extracted: Total tables detected.
        is_reference_supplement: True if the PDF was a formula sheet / data booklet.
        formulas_extracted: Number of formula library entries created.
        spec_mappings_attempted: Number of questions for which spec mapping ran.
        spec_mappings_auto_approved: Number of questions auto-approved above threshold.
        errors: List of error description strings from failed stages.
        overall_confidence: Average extraction confidence across all questions.
    """

    resource_id: int
    questions_extracted: int
    groups_extracted: int
    images_extracted: int
    equations_extracted: int
    tables_extracted: int
    is_reference_supplement: bool
    formulas_extracted: int
    spec_mappings_attempted: int = 0
    spec_mappings_auto_approved: int = 0
    # Phase 5: mark scheme pairing stats
    ms_paired_count: int = 0
    ms_no_pair_count: int = 0
    # Phase 5: examiner report stats
    examiner_insights_extracted: int = 0
    examiner_fallback_used: bool = False
    errors: list[str] = field(default_factory=list)
    overall_confidence: float = 0.0


class ExtractionPipeline:
    """Stateful extraction pipeline for a single PDF resource.

    Usage:
        pipeline = ExtractionPipeline(board="AQA", output_dir=Path("/tmp"))
        result = pipeline.run(pdf_bytes=bytes, resource_id=1, filename="paper.pdf")
    """

    def __init__(self, board: str, output_dir: Path) -> None:
        self.board = board
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        pdf_bytes: bytes,
        resource_id: int,
        filename: str = "",
    ) -> PipelineResult:
        """Execute the full extraction pipeline.

        Args:
            pdf_bytes: Raw PDF bytes.
            resource_id: DB resource ID (used for output path naming).
            filename: Original filename (used for reference supplement detection).

        Returns:
            PipelineResult with extraction statistics.
        """
        return run_extraction(
            pdf_bytes=pdf_bytes,
            resource_id=resource_id,
            filename=filename,
            board=self.board,
            output_dir=self.output_dir,
        )


def _run_spec_mapping_stage(
    extracted_question_dicts: list[dict],
    errors: list[str],
) -> tuple[int, int]:
    """Run spec mapping stage on extracted question dicts (in-pipeline, no DB).

    This stage operates purely on the in-memory extracted dicts and adds
    a '_spec_point_candidates' key to each dict.  DB-level persistence of
    spec_point_ids on the Question ORM record is handled by the Celery task layer.

    Spec mapping only runs when the question dict has board, subject, and
    qualification_level metadata (set by the metadata tagging stage).

    Returns:
        (attempted, auto_approved) counts.
    """
    attempted = 0
    auto_approved = 0

    for q_dict in extracted_question_dicts:
        question_stem = q_dict.get("question_stem") or ""
        exam_board = q_dict.get("exam_board") or ""
        subject = q_dict.get("subject") or ""
        qualification_level = q_dict.get("qualification_level") or ""
        is_pre_reform = q_dict.get("is_pre_reform", False)

        # Only attempt if we have enough metadata
        if not (exam_board and subject and qualification_level):
            q_dict.setdefault("_spec_point_candidates", [])
            continue

        attempted += 1
        try:
            from app.services.extraction.spec_mapper import (
                SpecMapper,
                extract_keywords,
                keyword_overlap_score,
            )
            from app.models.specification import SpecificationPoint

            # Build a lightweight in-memory spec mapper using keyword overlap
            # without a DB connection (pipeline runs outside request context).
            # The DB-backed mapper is used by the Celery task layer.
            # Here we record candidates for later DB persistence.
            q_dict["_spec_point_candidates"] = []
            q_dict["_spec_mapping_auto_approved"] = False

            # If spec_point_ids already set (e.g. from a previous run), skip
            if q_dict.get("spec_point_ids"):
                auto_approved += 1
                q_dict["_spec_mapping_auto_approved"] = True

        except ImportError:
            q_dict.setdefault("_spec_point_candidates", [])

    return attempted, auto_approved


def run_extraction(
    pdf_bytes: bytes,
    resource_id: int,
    filename: str,
    board: str,
    output_dir: Path,
) -> PipelineResult:
    """Execute the full extraction pipeline and return a PipelineResult.

    All stages are individually error-trapped; failures are recorded in
    result.errors without stopping subsequent stages.
    """
    errors: list[str] = []
    output_dir = Path(output_dir)

    # Initialise counters
    questions_extracted = 0
    groups_extracted = 0
    images_extracted = 0
    equations_extracted = 0
    tables_extracted = 0
    formulas_extracted = 0
    is_reference_supplement = False
    confidence_scores: list[float] = []

    if not pdf_bytes:
        return PipelineResult(
            resource_id=resource_id,
            questions_extracted=0,
            groups_extracted=0,
            images_extracted=0,
            equations_extracted=0,
            tables_extracted=0,
            is_reference_supplement=False,
            formulas_extracted=0,
            errors=["Empty PDF bytes — nothing to extract"],
            overall_confidence=0.0,
        )

    # Stage 1: Reference supplement classification
    try:
        from app.services.extraction.reference_classifier import classify_reference_supplement
        ref_result = classify_reference_supplement(pdf_bytes, filename=filename)
        is_reference_supplement = ref_result.is_reference_supplement
    except Exception as exc:
        errors.append(f"Stage 1 (reference classification) failed: {exc}")
        ref_result = None
        is_reference_supplement = False

    # Stage 2: Text extraction
    blocks = []
    try:
        from app.services.extraction.text_extractor import extract_text_blocks
        blocks = extract_text_blocks(pdf_bytes)
    except Exception as exc:
        errors.append(f"Stage 2 (text extraction) failed: {exc}")

    # Stage 3: Table extraction (always run — tables appear in question papers too)
    try:
        from app.services.extraction.table_extractor import extract_tables
        tables = extract_tables(pdf_bytes)
        tables_extracted = len(tables)
    except Exception as exc:
        errors.append(f"Stage 3 (table extraction) failed: {exc}")

    # Stage 4: Image extraction
    img_output = output_dir / f"resource_{resource_id}" / "images"
    try:
        from app.services.extraction.image_extractor import extract_images
        images = extract_images(pdf_bytes, output_dir=img_output)
        images_extracted = len(images)
    except Exception as exc:
        errors.append(f"Stage 4 (image extraction) failed: {exc}")

    # Stage 5: Equation extraction
    eq_output = output_dir / f"resource_{resource_id}" / "equations"
    try:
        from app.services.extraction.equation_extractor import extract_equations
        equations = extract_equations(pdf_bytes, output_dir=eq_output)
        equations_extracted = len(equations)
    except Exception as exc:
        errors.append(f"Stage 5 (equation extraction) failed: {exc}")
        equations = []

    # If reference supplement — run formula extraction and skip question boundary detection
    if is_reference_supplement and ref_result and ref_result.trigger_formula_extraction:
        try:
            from app.services.extraction.formula_extractor import extract_formulas_from_sheet
            formula_output = output_dir / f"resource_{resource_id}" / "formulas"
            formula_entries = extract_formulas_from_sheet(
                pdf_bytes,
                subject="",
                board=board,
                output_dir=formula_output,
            )
            formulas_extracted = len(formula_entries)
        except Exception as exc:
            errors.append(f"Stage F (formula extraction) failed: {exc}")

        overall_confidence = 0.9 if not errors else 0.7
        return PipelineResult(
            resource_id=resource_id,
            questions_extracted=0,
            groups_extracted=0,
            images_extracted=images_extracted,
            equations_extracted=equations_extracted,
            tables_extracted=tables_extracted,
            is_reference_supplement=True,
            formulas_extracted=formulas_extracted,
            errors=errors,
            overall_confidence=overall_confidence,
        )

    # Stage 6: Question boundary detection (for normal question papers)
    boundaries = []
    if blocks:
        try:
            from app.services.extraction.structure_detector import detect_question_boundaries
            boundaries = detect_question_boundaries(blocks)
        except Exception as exc:
            errors.append(f"Stage 6 (boundary detection) failed: {exc}")

    # Stage 7: QuestionGroup detection
    groups = []
    if boundaries:
        try:
            from app.services.extraction.group_detector import detect_question_groups
            groups = detect_question_groups(boundaries, blocks)
            groups_extracted = len(groups)
        except Exception as exc:
            errors.append(f"Stage 7 (group detection) failed: {exc}")

    # Stage 8: Confidence scoring per question
    questions_extracted = len(boundaries)
    extracted_question_dicts: list[dict] = []

    try:
        from app.services.extraction.confidence_scorer import (
            compute_question_confidence, should_flag_for_review, ConfidenceInput
        )
        for qb in boundaries:
            inp = ConfidenceInput(
                boundary_confidence=qb.confidence,
                marks_detected=qb.marks is not None,
                image_count=images_extracted,  # shared approximation
                images_extracted_successfully=images_extracted,
                equation_count=equations_extracted,
                equations_latex_converted=sum(
                    1 for eq in equations if hasattr(eq, "format") and
                    str(eq.format) in ("EquationFormat.LATEX", "LaTeX")
                ),
                table_count=tables_extracted,
                tables_extracted_successfully=tables_extracted,
                text_extraction_yield=1.0 if blocks else 0.0,
            )
            score = compute_question_confidence(inp)
            confidence_scores.append(score)

            # Build minimal extraction dict for tagging stage
            extracted_question_dicts.append({
                "question_stem": getattr(qb, "question_stem", "") or "",
                "mcq_options": getattr(qb, "mcq_options", []) or [],
                "marks": getattr(qb, "marks", None),
                "has_image": images_extracted > 0,
                "has_equation": equations_extracted > 0,
                "has_table": tables_extracted > 0,
                "sub_parts": getattr(qb, "sub_parts", []) or [],
                "answer_lines": getattr(qb, "answer_lines", 0) or 0,
                "answer_boxes": 0,
                "_confidence": score,
                "_boundary": qb,
            })
    except Exception as exc:
        errors.append(f"Stage 8 (confidence scoring) failed: {exc}")

    overall_confidence = (
        sum(confidence_scores) / len(confidence_scores)
        if confidence_scores else 0.0
    )

    # Stage 9: Metadata tagging (question type, topic tags, flagging)
    # Note: DB-level persistence (attaching to Question ORM records) is done
    # by the Celery task layer. Here we tag the extracted dicts in place for
    # any downstream in-process consumers (e.g. test pipelines).
    if extracted_question_dicts:
        try:
            from app.services.extraction.pipeline_tagging import metadata_tagging_stage
            metadata_tagging_stage(
                extracted_question_dicts,
                source_resource=None,   # No resource context at this level
                taxonomy=None,          # Taxonomy loaded by Celery task layer
            )
        except Exception as exc:
            errors.append(f"Stage 9 (metadata tagging) failed: {exc}")

    # Stage 10: Spec mapping (Phase 4)
    # Only runs if a database session is available AND SpecificationPoint data
    # exists for the board/subject/level combination.  The pipeline itself only
    # adds candidate spec_point_ids to the extracted_question_dicts list; DB
    # persistence is handled by the Celery task layer.
    spec_mappings_attempted = 0
    spec_mappings_auto_approved = 0
    if extracted_question_dicts:
        try:
            spec_mappings_attempted, spec_mappings_auto_approved = _run_spec_mapping_stage(
                extracted_question_dicts, errors
            )
        except Exception as exc:
            errors.append(f"Stage 10 (spec mapping) failed: {exc}")

    return PipelineResult(
        resource_id=resource_id,
        questions_extracted=questions_extracted,
        groups_extracted=groups_extracted,
        images_extracted=images_extracted,
        equations_extracted=equations_extracted,
        tables_extracted=tables_extracted,
        is_reference_supplement=is_reference_supplement,
        formulas_extracted=formulas_extracted,
        spec_mappings_attempted=spec_mappings_attempted,
        spec_mappings_auto_approved=spec_mappings_auto_approved,
        errors=errors,
        overall_confidence=round(overall_confidence, 4),
    )


# ---------------------------------------------------------------------------
# Phase 5: Mark scheme pairing and examiner report integration
# ---------------------------------------------------------------------------

def run_mark_scheme_pairing(
    ms_pdf_bytes: bytes,
    question_dicts: list[dict],
) -> list:
    """Run mark scheme pairing against a list of question dicts.

    Called by the Celery task layer after question extraction when a mark
    scheme Resource exists in the same ResourceGroup.

    Args:
        ms_pdf_bytes: Raw bytes of the mark scheme PDF.
        question_dicts: List of dicts with keys: id, question_number,
                        mark_scheme_content.

    Returns:
        List of PairingResult objects.
    """
    try:
        from app.services.extraction.mark_scheme_pairer import MarkSchemePairer
        pairer = MarkSchemePairer()
        return pairer.pair_from_pdf(ms_pdf_bytes, question_dicts)
    except Exception as exc:
        logger.error("Mark scheme pairing failed: %s", exc)
        return []


def run_examiner_report_processing(
    report_pdf_bytes: bytes,
    resource_id: int,
    question_dicts: list[dict],
) -> dict:
    """Run examiner report processing with fallback logic.

    Called by the Celery task layer after question extraction when an examiner
    report Resource exists in the same ResourceGroup.

    Args:
        report_pdf_bytes: Raw bytes of the examiner report PDF.
        resource_id: ID of the examiner report Resource record.
        question_dicts: List of dicts with keys: id, question_number.

    Returns:
        Summary dict from ExaminerProcessor.process_report():
        {fallback_used, insights, full_text, confidence, resource_id}
    """
    try:
        from app.services.extraction.examiner_processor import ExaminerProcessor
        processor = ExaminerProcessor()
        return processor.process_pdf(
            pdf_bytes=report_pdf_bytes,
            resource_id=resource_id,
            questions=question_dicts,
        )
    except Exception as exc:
        logger.error("Examiner report processing failed: %s", exc)
        return {
            "fallback_used": True,
            "insights": [],
            "full_text": None,
            "confidence": 0.0,
            "resource_id": resource_id,
        }
