"""
extraction_tasks.py — Celery tasks for the question extraction pipeline.

Tasks:
- run_extraction_pipeline(resource_id): Full pipeline for one resource.
- extract_text(resource_id): Stage-level text extraction.
- detect_boundaries(resource_id): Stage-level boundary detection.
- extract_images(resource_id): Stage-level image extraction.
- extract_equations(resource_id): Stage-level equation extraction.
- extract_tables(resource_id): Stage-level table extraction.

Each task loads the PDF from local storage, runs its stage, and persists
results to the database.  Stage-level tasks enable granular retry on failure.

The tasks are event-driven: run_extraction_pipeline is triggered automatically
when a PDF is stored by the crawler (AD-6 in the architecture doc).
"""

from __future__ import annotations

import logging
from pathlib import Path

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="extraction.run_pipeline",
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
)
def run_extraction_pipeline(self, resource_id: int) -> dict:
    """Full extraction pipeline for a single resource.

    Triggered when a PDF is stored by the crawler.  Loads the PDF from
    local storage, runs the full pipeline, and persists results.

    Args:
        resource_id: Database ID of the Resource record to process.

    Returns:
        dict summary of extraction results.
    """
    try:
        from app.database import SessionLocal
        from app.models.resource import Resource
        from app.services.storage_service import get_pdf_path
        from app.services.extraction.pipeline import run_extraction
        from app.config import get_settings

        settings = get_settings()
        db = SessionLocal()
        try:
            resource = db.query(Resource).filter(Resource.id == resource_id).first()
            if not resource:
                logger.error("Resource %d not found", resource_id)
                return {"error": f"Resource {resource_id} not found"}

            pdf_path = get_pdf_path(resource)
            if not pdf_path or not Path(pdf_path).exists():
                logger.error("PDF not found on disk for resource %d: %s", resource_id, pdf_path)
                return {"error": f"PDF file not found: {pdf_path}"}

            pdf_bytes = Path(pdf_path).read_bytes()
            output_dir = Path(settings.DATA_ROOT) / "questions"

            result = run_extraction(
                pdf_bytes=pdf_bytes,
                resource_id=resource_id,
                filename=resource.original_filename or "",
                board=resource.exam_board,
                output_dir=output_dir,
            )

            # Update resource extraction_status in DB
            from app.models import ExtractionStatus
            if result.errors and result.questions_extracted == 0:
                resource.extraction_status = ExtractionStatus.FAILED.value
            else:
                resource.extraction_status = ExtractionStatus.COMPLETED.value
            db.commit()

            logger.info(
                "Extraction complete for resource %d: %d questions, %d groups, confidence=%.2f",
                resource_id,
                result.questions_extracted,
                result.groups_extracted,
                result.overall_confidence,
            )

            return {
                "resource_id": resource_id,
                "questions_extracted": result.questions_extracted,
                "groups_extracted": result.groups_extracted,
                "images_extracted": result.images_extracted,
                "equations_extracted": result.equations_extracted,
                "tables_extracted": result.tables_extracted,
                "is_reference_supplement": result.is_reference_supplement,
                "formulas_extracted": result.formulas_extracted,
                "overall_confidence": result.overall_confidence,
                "errors": result.errors,
            }

        finally:
            db.close()

    except Exception as exc:
        logger.exception("Extraction pipeline failed for resource %d: %s", resource_id, exc)
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="extraction.extract_text",
    max_retries=3,
    default_retry_delay=30,
)
def extract_text(self, resource_id: int) -> dict:
    """Stage task: extract text blocks from a resource PDF.

    Used for granular retry when the full pipeline's text stage fails.
    """
    try:
        pdf_bytes = _load_pdf_bytes(resource_id)
        if pdf_bytes is None:
            return {"error": f"PDF not found for resource {resource_id}"}

        from app.services.extraction.text_extractor import extract_text_blocks
        blocks = extract_text_blocks(pdf_bytes)
        return {"resource_id": resource_id, "blocks_extracted": len(blocks)}

    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="extraction.detect_boundaries",
    max_retries=3,
    default_retry_delay=30,
)
def detect_boundaries(self, resource_id: int) -> dict:
    """Stage task: detect question boundaries."""
    try:
        pdf_bytes = _load_pdf_bytes(resource_id)
        if pdf_bytes is None:
            return {"error": f"PDF not found for resource {resource_id}"}

        from app.services.extraction.text_extractor import extract_text_blocks
        from app.services.extraction.structure_detector import detect_question_boundaries

        blocks = extract_text_blocks(pdf_bytes)
        boundaries = detect_question_boundaries(blocks)
        return {"resource_id": resource_id, "boundaries_detected": len(boundaries)}

    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="extraction.extract_images",
    max_retries=3,
    default_retry_delay=30,
)
def extract_images_task(self, resource_id: int) -> dict:
    """Stage task: extract images from resource PDF."""
    try:
        import tempfile
        pdf_bytes = _load_pdf_bytes(resource_id)
        if pdf_bytes is None:
            return {"error": f"PDF not found for resource {resource_id}"}

        from app.services.extraction.image_extractor import extract_images
        from app.config import get_settings
        settings = get_settings()
        output_dir = Path(settings.DATA_ROOT) / "questions" / f"resource_{resource_id}" / "images"

        images = extract_images(pdf_bytes, output_dir=output_dir)
        return {"resource_id": resource_id, "images_extracted": len(images)}

    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="extraction.extract_equations",
    max_retries=3,
    default_retry_delay=30,
)
def extract_equations_task(self, resource_id: int) -> dict:
    """Stage task: extract equations from resource PDF."""
    try:
        pdf_bytes = _load_pdf_bytes(resource_id)
        if pdf_bytes is None:
            return {"error": f"PDF not found for resource {resource_id}"}

        from app.services.extraction.equation_extractor import extract_equations
        from app.config import get_settings
        settings = get_settings()
        output_dir = Path(settings.DATA_ROOT) / "questions" / f"resource_{resource_id}" / "equations"

        equations = extract_equations(pdf_bytes, output_dir=output_dir)
        return {"resource_id": resource_id, "equations_extracted": len(equations)}

    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="extraction.extract_tables",
    max_retries=3,
    default_retry_delay=30,
)
def extract_tables_task(self, resource_id: int) -> dict:
    """Stage task: extract tables from resource PDF."""
    try:
        pdf_bytes = _load_pdf_bytes(resource_id)
        if pdf_bytes is None:
            return {"error": f"PDF not found for resource {resource_id}"}

        from app.services.extraction.table_extractor import extract_tables
        tables = extract_tables(pdf_bytes)
        return {"resource_id": resource_id, "tables_extracted": len(tables)}

    except Exception as exc:
        raise self.retry(exc=exc)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_pdf_bytes(resource_id: int) -> bytes | None:
    """Load PDF bytes from local storage for a given resource_id."""
    try:
        from app.database import SessionLocal
        from app.models.resource import Resource
        from app.services.storage_service import get_pdf_path

        db = SessionLocal()
        try:
            resource = db.query(Resource).filter(Resource.id == resource_id).first()
            if not resource:
                return None
            pdf_path = get_pdf_path(resource)
            if not pdf_path or not Path(pdf_path).exists():
                return None
            return Path(pdf_path).read_bytes()
        finally:
            db.close()

    except Exception as exc:
        logger.error("Failed to load PDF for resource %d: %s", resource_id, exc)
        return None
