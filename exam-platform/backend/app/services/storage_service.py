"""
app/services/storage_service.py — Local disk PDF storage service.

Manages reading and writing PDFs from/to the local disk store.

Directory convention:
  {data_root}/{segment}/{board}/{subject}/{year}/{filename}
  e.g. /exam-platform-data/public/AQA/Physics/2023/AQA-74081-QP-JUN23.PDF

Functions:
  store_pdf(pdf_bytes, resource_metadata) -> local_path
  get_pdf_path(resource, data_root) -> absolute_path
  archive_old_version(resource, old_hash, data_root) -> archive_path
  get_storage_stats(data_root) -> dict
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.resource import Resource

logger = logging.getLogger(__name__)

# Default data root (overridden by config / test arguments)
DEFAULT_DATA_ROOT: str | None = None  # Resolved from settings at call time


def _sanitise_path_component(value: str | None, default: str = "unknown") -> str:
    """Sanitise a value for use as a directory or filename component.

    Replaces path separators, spaces, and special characters with underscores.
    """
    if not value:
        return default
    sanitised = str(value).replace("/", "_").replace("\\", "_").replace(" ", "_")
    return sanitised.strip("._")


def store_pdf(
    pdf_bytes: bytes,
    resource_metadata: dict[str, Any],
    data_root: str | None = None,
) -> str:
    """Write PDF bytes to the local disk store.

    Creates intermediate directories as needed. The local path follows the
    convention: {segment}/{board}/{subject}/{year}/{filename}

    Args:
        pdf_bytes: Raw bytes of the PDF file.
        resource_metadata: Dict containing at minimum:
            - exam_board (or board): str
            - subject: str
            - year: int
            - filename: str
            - segment: str ("public" or "private"), default "public"
        data_root: Root directory for the local store.

    Returns:
        Relative local path string (relative to data_root).
    """
    if data_root is None:
        from app.config import get_settings
        data_root = get_settings().DATA_ROOT

    segment = resource_metadata.get("segment", "public").lower()
    board = _sanitise_path_component(
        resource_metadata.get("exam_board") or resource_metadata.get("board"), "unknown_board"
    )
    subject = _sanitise_path_component(
        resource_metadata.get("subject"), "unknown_subject"
    )
    year = str(resource_metadata.get("year", "unknown_year"))
    filename = resource_metadata.get("filename") or resource_metadata.get("original_filename") or "unknown.pdf"
    filename = _sanitise_path_component(filename, "unknown.pdf")

    # Ensure filename has .pdf extension
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"

    relative_path = Path(segment) / board / subject / year / filename
    absolute_path = Path(data_root) / relative_path

    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    absolute_path.write_bytes(pdf_bytes)

    logger.debug(
        "Stored PDF: %s (%d bytes)",
        absolute_path,
        len(pdf_bytes),
    )

    return str(relative_path)


def get_pdf_path(resource: "Resource", data_root: str | None = None) -> str:
    """Return the absolute path to a resource's stored PDF.

    Args:
        resource: Resource ORM object with local_path set.
        data_root: Root directory for the local store.

    Returns:
        Absolute path string.

    Raises:
        FileNotFoundError: If the file does not exist on disk.
    """
    if data_root is None:
        from app.config import get_settings
        data_root = get_settings().DATA_ROOT

    if not resource.local_path:
        raise ValueError(f"Resource {resource.id} has no local_path set")

    absolute = Path(data_root) / resource.local_path
    if not absolute.exists():
        raise FileNotFoundError(
            f"PDF not found on disk for resource.id={resource.id}: {absolute}"
        )
    return str(absolute)


def archive_old_version(
    resource: "Resource",
    old_hash: str,
    data_root: str | None = None,
) -> str | None:
    """Archive the old version of a PDF when content has changed.

    Creates an archive copy at:
      {data_root}/archive/{board}/{subject}/{year}/{filename}_{old_hash[:8]}.pdf

    Args:
        resource: Resource with updated local_path (new version).
        old_hash: SHA-256 hash of the old version.
        data_root: Root directory for the local store.

    Returns:
        Relative path to the archived file, or None if no original file found.
    """
    if data_root is None:
        from app.config import get_settings
        data_root = get_settings().DATA_ROOT

    if not resource.local_path:
        return None

    source_path = Path(data_root) / resource.local_path
    if not source_path.exists():
        logger.warning(
            "Cannot archive: source file not found at %s", source_path
        )
        return None

    # Construct archive path
    stem = source_path.stem
    suffix = source_path.suffix
    archive_filename = f"{stem}_{old_hash[:8]}{suffix}"
    archive_relative = Path("archive") / Path(resource.local_path).parent / archive_filename
    archive_absolute = Path(data_root) / archive_relative

    archive_absolute.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, archive_absolute)

    logger.info(
        "Archived old version of resource.id=%s to %s",
        resource.id,
        archive_absolute,
    )
    return str(archive_relative)


def get_storage_stats(data_root: str | None = None) -> dict[str, Any]:
    """Return disk usage statistics for the local PDF store.

    Args:
        data_root: Root directory for the local store.

    Returns:
        Dict with:
          - total_size_bytes: int
          - total_files: int
          - by_segment: dict mapping segment name to size_bytes and file_count
          - data_root: str
    """
    if data_root is None:
        from app.config import get_settings
        data_root = get_settings().DATA_ROOT

    root = Path(data_root)
    if not root.exists():
        return {
            "total_size_bytes": 0,
            "total_files": 0,
            "by_segment": {},
            "data_root": data_root,
        }

    total_size = 0
    total_files = 0
    by_segment: dict[str, dict[str, int]] = {}

    for segment_dir in root.iterdir():
        if not segment_dir.is_dir() or segment_dir.name.startswith("."):
            continue

        segment_size = 0
        segment_files = 0

        for pdf_file in segment_dir.rglob("*"):
            if not pdf_file.is_file():
                continue
            if pdf_file.suffix.lower() != ".pdf":
                continue
            size = pdf_file.stat().st_size
            segment_size += size
            segment_files += 1

        by_segment[segment_dir.name] = {
            "size_bytes": segment_size,
            "file_count": segment_files,
        }
        total_size += segment_size
        total_files += segment_files

    return {
        "total_size_bytes": total_size,
        "total_files": total_files,
        "by_segment": by_segment,
        "data_root": data_root,
    }
