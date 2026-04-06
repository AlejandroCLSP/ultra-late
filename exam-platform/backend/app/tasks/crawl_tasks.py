"""
app/tasks/crawl_tasks.py — Celery tasks for the crawl pipeline.

Pipeline for run_board_crawl:
  1. Create CrawlLog record (status=running)
  2. Instantiate the correct board adapter
  3. discover_resources() — get list of PDF URLs with initial metadata
  4. For each resource:
     a. Check if URL already known (skip if known and not due for re-check)
     b. download_resource(url) — fetch bytes + headers
     c. compute_hash(bytes) — SHA-256
     d. check_duplicate(hash, db) — skip if identical duplicate
     e. merge_duplicate or detect_content_change if needed
     f. extract_metadata_from_filename + extract_from_content
     g. store_pdf(bytes, metadata) — write to local disk
     h. Create/update Resource DB record
  5. Run anomaly detection vs previous crawl
  6. Update CrawlLog (status=completed, counts, anomalies)

Error handling:
  - Per-resource errors are caught, logged, and counted (do not abort the crawl)
  - CrawlLog.errors records failed URLs with error messages
  - On task failure, CrawlLog is marked failed with error detail
  - Celery retry with exponential backoff on broker errors
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def _get_adapter(board: str) -> Any:
    """Instantiate the correct board adapter by name.

    Args:
        board: Board identifier ("aqa" or "ocr").

    Returns:
        Concrete board adapter instance.

    Raises:
        ValueError: If board is not supported.
    """
    from app.config import get_settings
    from app.services.crawler.aqa_adapter import AQABoardAdapter
    from app.services.crawler.ocr_adapter import OCRBoardAdapter

    settings = get_settings()
    board_lower = board.lower()

    if board_lower == "aqa":
        return AQABoardAdapter(
            base_urls=list(settings.AQA_LANDING_URLS),
            rate_limit=settings.CRAWL_RATE_LIMIT_PER_SECOND,
        )
    elif board_lower == "ocr":
        return OCRBoardAdapter(
            base_urls=list(settings.OCR_LANDING_URLS),
            rate_limit=settings.CRAWL_RATE_LIMIT_PER_SECOND,
        )
    else:
        raise ValueError(f"Unsupported board: {board!r}. Supported: aqa, ocr")


def run_board_crawl_sync(board: str, crawl_type: str, db_session: Any) -> dict[str, Any]:
    """Execute a full crawl pipeline for a single board (synchronous, testable).

    This is the core logic separated from Celery so it can be tested without
    a running broker.

    Args:
        board: Board identifier ("aqa" or "ocr").
        crawl_type: "full" or "incremental".
        db_session: Active SQLAlchemy session.

    Returns:
        Summary dict: {resources_discovered, resources_updated, resources_failed,
                       errors, anomalies}
    """
    from app.models.crawl_log import CrawlLog
    from app.models.resource import Resource, ResourceGroup
    from app.models import (
        AvailabilityStatus,
        DocumentType,
        ExamBoard,
        ExtractionStatus,
        Segment,
    )
    from app.services.crawler.deduplication import (
        compute_hash,
        check_duplicate,
        merge_duplicate,
        detect_content_change,
    )
    from app.services.crawler.anomaly_detector import AnomalyDetector
    from app.services.storage_service import store_pdf
    from app.config import get_settings

    settings = get_settings()

    # 1. Create CrawlLog
    crawl_log = CrawlLog(
        board=board.upper(),
        crawl_type=crawl_type,
        started_at=datetime.now(tz=timezone.utc),
        status="running",
        resources_discovered=0,
        resources_updated=0,
        resources_failed=0,
        errors={},
        anomalies_detected={},
    )
    db_session.add(crawl_log)
    db_session.commit()

    resources_discovered = 0
    resources_updated = 0
    resources_failed = 0
    errors: dict[str, str] = {}

    try:
        # 2. Get adapter
        adapter = _get_adapter(board)

        # 3. Discover resources
        logger.info("Starting %s crawl for board=%s", crawl_type, board)
        discovered = adapter.discover_resources()
        resources_discovered = len(discovered)
        logger.info("Discovered %d resources for board=%s", resources_discovered, board)

        # Track URLs for anomaly detection
        current_urls: set[str] = set()

        # 4. Process each discovered resource
        for resource_meta in discovered:
            url = resource_meta.get("url", "")
            filename = resource_meta.get("filename", "")
            current_urls.add(url)

            try:
                # 4a. Download
                pdf_bytes, response_headers = adapter.download_resource(url)
                if not pdf_bytes:
                    logger.warning("Empty download for URL: %s", url)
                    resources_failed += 1
                    errors[url] = "Empty download"
                    continue

                # 4b-4c. Hash and dedup check
                file_hash = compute_hash(pdf_bytes)
                existing = check_duplicate(file_hash, db_session)

                if existing:
                    # Duplicate content — merge URLs
                    merge_duplicate(existing, url, db_session)
                    logger.debug("Duplicate skipped: %s", url)
                    continue

                # 4d-4e. Content change detection for known URLs
                url_existing = (
                    db_session.query(Resource)
                    .filter(Resource.source_url == url)
                    .first()
                )
                if url_existing:
                    detect_content_change(url_existing, file_hash, db_session)
                    resources_updated += 1
                    continue

                # 4f. Extract metadata
                filename_meta = adapter.extract_metadata_from_filename(filename)
                content_meta = adapter.extract_metadata_from_content(pdf_bytes)
                merged_meta = {**filename_meta, **content_meta}
                merged_meta["filename"] = filename

                # Map exam_board string to enum
                board_enum = ExamBoard.AQA if board.lower() == "aqa" else ExamBoard.OCR

                # Map document_type string to enum
                doc_type_str = merged_meta.get("document_type", "PastPaper")
                doc_type_map = {
                    "PastPaper": DocumentType.PAST_PAPER,
                    "MarkScheme": DocumentType.MARK_SCHEME,
                    "ExaminerReport": DocumentType.EXAMINER_REPORT,
                    "SpecimenPaper": DocumentType.SPECIMEN_PAPER,
                    "ReferenceSupplement": DocumentType.REFERENCE_SUPPLEMENT,
                }
                doc_type_enum = doc_type_map.get(doc_type_str, DocumentType.PAST_PAPER)

                # 4g. Store to disk
                merged_meta["segment"] = "public"
                local_path = store_pdf(
                    pdf_bytes, merged_meta, data_root=settings.DATA_ROOT
                )

                # 4h. Create Resource DB record
                resource = Resource(
                    original_filename=filename,
                    exam_board=board_enum,
                    subject=merged_meta.get("subject"),
                    subject_code=merged_meta.get("subject_code"),
                    year=merged_meta.get("year"),
                    document_type=doc_type_enum,
                    source_url=url,
                    segment=Segment.PUBLIC,
                    file_hash=file_hash,
                    file_size_bytes=len(pdf_bytes),
                    local_path=local_path,
                    availability_status=AvailabilityStatus.AVAILABLE,
                    extraction_status=ExtractionStatus.PENDING,
                    metadata_confidence=merged_meta.get("metadata_confidence", 0.0),
                    is_pre_reform=merged_meta.get("is_pre_reform", False),
                )
                db_session.add(resource)
                db_session.commit()
                resources_updated += 1

            except Exception as exc:
                logger.error("Failed to process resource %s: %s", url, exc)
                resources_failed += 1
                errors[url] = str(exc)

        # 5. Anomaly detection vs previous crawl
        prev_crawl = (
            db_session.query(CrawlLog)
            .filter(
                CrawlLog.board == board.upper(),
                CrawlLog.status == "completed",
            )
            .order_by(CrawlLog.started_at.desc())
            .first()
        )

        anomalies: list[dict] = []
        if prev_crawl and prev_crawl.resources_discovered:
            detector = AnomalyDetector(deviation_threshold=0.20)
            reports = detector.check_count_deviation(
                {board: prev_crawl.resources_discovered},
                {board: resources_discovered},
            )
            anomalies = [r.to_dict() for r in reports]

        # 6. Update CrawlLog
        crawl_log.completed_at = datetime.now(tz=timezone.utc)
        crawl_log.status = "completed"
        crawl_log.resources_discovered = resources_discovered
        crawl_log.resources_updated = resources_updated
        crawl_log.resources_failed = resources_failed
        crawl_log.errors = errors
        crawl_log.anomalies_detected = {"anomalies": anomalies}
        db_session.add(crawl_log)
        db_session.commit()

        logger.info(
            "Crawl complete for board=%s: discovered=%d updated=%d failed=%d",
            board,
            resources_discovered,
            resources_updated,
            resources_failed,
        )

    except Exception as exc:
        logger.error("Crawl pipeline failed for board=%s: %s", board, exc)
        crawl_log.completed_at = datetime.now(tz=timezone.utc)
        crawl_log.status = "failed"
        crawl_log.errors = {"pipeline_error": str(exc)}
        db_session.add(crawl_log)
        db_session.commit()
        raise

    return {
        "resources_discovered": resources_discovered,
        "resources_updated": resources_updated,
        "resources_failed": resources_failed,
        "errors": errors,
        "anomalies": anomalies if "anomalies" in dir() else [],
    }


# ---------------------------------------------------------------------------
# Celery task wrapper
# ---------------------------------------------------------------------------

try:
    from app.tasks.celery_app import celery_app

    @celery_app.task(
        bind=True,
        name="app.tasks.crawl_tasks.run_board_crawl",
        max_retries=3,
        default_retry_delay=60,
    )
    def run_board_crawl(self, board: str, crawl_type: str) -> dict[str, Any]:
        """Celery task: orchestrate a full crawl pipeline for one board.

        Args:
            board: Board identifier ("aqa" or "ocr").
            crawl_type: "full" or "incremental".

        Returns:
            Summary dict from run_board_crawl_sync().
        """
        from app.database import SessionLocal

        db_session = SessionLocal()
        try:
            return run_board_crawl_sync(board, crawl_type, db_session)
        except Exception as exc:
            logger.error("Celery crawl task failed: %s", exc)
            try:
                raise self.retry(exc=exc)
            except self.MaxRetriesExceededError:
                logger.error(
                    "Max retries exceeded for board=%s crawl_type=%s", board, crawl_type
                )
                raise
        finally:
            db_session.close()

except ImportError:
    # Celery not available (test environment without Redis)
    # The sync version is still importable and testable
    logger.debug("Celery not available — crawl_tasks running without task decorator")

    def run_board_crawl(board: str, crawl_type: str) -> dict[str, Any]:
        """Fallback (non-Celery) version of run_board_crawl for testing."""
        from app.database import SessionLocal
        db_session = SessionLocal()
        try:
            return run_board_crawl_sync(board, crawl_type, db_session)
        finally:
            db_session.close()
