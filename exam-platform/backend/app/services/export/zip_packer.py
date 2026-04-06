"""
services/export/zip_packer.py — ZIP packer for multi-format export downloads.

Packs all files from a single export operation into a single ZIP archive
for convenient download by the teacher.

Public API:
  pack_exports(paper_build_id, export_record_id, db) -> bytes (ZIP content)
  pack_files(file_paths) -> bytes (ZIP from explicit file path list)
  pack_bytes_as_zip(named_files) -> bytes (ZIP from {filename: bytes} dict)
"""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def pack_files(file_paths: list[str], archive_name: str = "export") -> bytes:
    """Pack a list of file paths into a ZIP archive.

    Parameters
    ----------
    file_paths:
        List of absolute file paths to include in the ZIP.
        Missing files are logged and skipped (not an error).
    archive_name:
        Name prefix for the archive (not used in the bytes output,
        but available for logging).

    Returns
    -------
    bytes
        ZIP file content as bytes.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path_str in file_paths:
            path = Path(path_str)
            if not path.exists():
                logger.warning("ZIP packer: file not found, skipping: %s", path_str)
                continue
            try:
                zf.write(str(path), arcname=path.name)
                logger.debug("ZIP packer: added %s", path.name)
            except Exception as exc:
                logger.error("ZIP packer: failed to add %s: %s", path_str, exc)

    return buffer.getvalue()


def pack_bytes_as_zip(named_files: dict[str, bytes], archive_name: str = "export") -> bytes:
    """Pack a dict of {filename: bytes} into a ZIP archive.

    Used by the tiered export to pack four PDFs into one ZIP without writing
    them to disk first.

    Parameters
    ----------
    named_files:
        Dict mapping filenames (e.g. ``"foundation_paper.pdf"``) to their
        raw bytes content.
    archive_name:
        Name prefix for logging.

    Returns
    -------
    bytes
        ZIP file content as bytes.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename, data in named_files.items():
            try:
                zf.writestr(filename, data)
                logger.debug("ZIP packer (bytes): added %s (%d bytes)", filename, len(data))
            except Exception as exc:
                logger.error("ZIP packer (bytes): failed to add %s: %s", filename, exc)
    return buffer.getvalue()


def pack_exports(paper_build_id: int, export_record_id: int, db: Any) -> bytes:
    """Pack all export files for a given ExportRecord into a ZIP archive.

    Looks up the ExportRecord from the database, reads the stored file_paths
    dict, and packs all existing files into a ZIP.

    Parameters
    ----------
    paper_build_id:
        ID of the PaperBuild (used for logging and validation).
    export_record_id:
        ID of the ExportRecord to pack.
    db:
        SQLAlchemy Session.

    Returns
    -------
    bytes
        ZIP file content as bytes.

    Raises
    ------
    ValueError
        If the ExportRecord is not found or has no file paths.
    """
    from sqlalchemy import select
    from app.models.export_record import ExportRecord

    stmt = select(ExportRecord).where(ExportRecord.id == export_record_id)
    record = db.scalar(stmt)

    if record is None:
        raise ValueError(f"ExportRecord {export_record_id} not found")

    if record.paper_build_id != paper_build_id:
        raise ValueError(
            f"ExportRecord {export_record_id} does not belong to paper {paper_build_id}"
        )

    file_paths = record.file_paths
    if not file_paths:
        raise ValueError(f"ExportRecord {export_record_id} has no file paths")

    # file_paths is a dict: { "pdf_print": "/path/to/file.pdf", ... }
    paths = list(file_paths.values()) if isinstance(file_paths, dict) else list(file_paths)
    return pack_files(paths, archive_name=f"paper_{paper_build_id}_export_{export_record_id}")
