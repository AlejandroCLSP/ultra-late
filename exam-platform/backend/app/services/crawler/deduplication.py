"""
app/services/crawler/deduplication.py — SHA-256 content deduplication service.

Responsibilities:
  - Compute SHA-256 hash of PDF byte content
  - Check the database for an existing Resource with that hash
  - Merge duplicate resources (add new URL to alternate_urls)
  - Detect when content at the same URL has changed (new hash != stored hash)
  - Archive old hash into file_hash_history on content change

Design notes:
  - Deduplication is purely content-based (hash of bytes), not filename-based
  - A renamed file that has the same content as an existing resource is a
    duplicate: new URL is added to alternate_urls, not a new Resource
  - A file at the same URL whose content has changed is updated in-place:
    old hash moves to file_hash_history, file_hash updated to new hash
  - periodic_rehash() verifies stored files still match DB hashes (integrity)
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from app.models.resource import Resource

logger = logging.getLogger(__name__)


def compute_hash(pdf_bytes: bytes) -> str:
    """Compute the SHA-256 hash of PDF byte content.

    Args:
        pdf_bytes: Raw bytes of the PDF file.

    Returns:
        64-character lowercase hexadecimal SHA-256 digest.
    """
    return hashlib.sha256(pdf_bytes).hexdigest()


def check_duplicate(file_hash: str, db_session: "Session") -> "Resource | None":
    """Check whether a Resource with the given hash already exists.

    Args:
        file_hash: SHA-256 hex digest to look up.
        db_session: Active SQLAlchemy database session.

    Returns:
        Existing Resource if found, None otherwise.
    """
    from app.models.resource import Resource

    existing = (
        db_session.query(Resource)
        .filter(Resource.file_hash == file_hash)
        .first()
    )
    if existing:
        logger.debug(
            "Duplicate detected: hash=%s matches resource.id=%s url=%s",
            file_hash,
            existing.id,
            existing.source_url,
        )
    return existing


def merge_duplicate(
    existing: "Resource",
    new_url: str,
    db_session: "Session",
) -> None:
    """Add new_url to the existing resource's alternate_urls list.

    This is called when a new URL resolves to content identical (by hash)
    to an already-stored resource. The new URL is recorded as an alternate
    location rather than creating a duplicate DB record.

    Args:
        existing: The Resource whose content matches the new download.
        new_url: The new URL where the same content was found.
        db_session: Active SQLAlchemy database session.
    """
    current_alternates = list(existing.alternate_urls or [])

    if new_url in current_alternates or new_url == existing.source_url:
        logger.debug(
            "URL already known for resource.id=%s: %s",
            existing.id,
            new_url,
        )
        return

    current_alternates.append(new_url)
    existing.alternate_urls = current_alternates
    db_session.add(existing)
    db_session.commit()

    logger.info(
        "Merged duplicate: resource.id=%s gained alternate_url=%s",
        existing.id,
        new_url,
    )


def detect_content_change(
    resource: "Resource",
    new_hash: str,
    db_session: "Session",
) -> bool:
    """Detect whether the content at a URL has changed since last download.

    If the hash has changed:
      - Archive the old hash in file_hash_history
      - Update file_hash to the new hash

    Args:
        resource: The existing Resource record.
        new_hash: SHA-256 hash of the newly downloaded content.
        db_session: Active SQLAlchemy database session.

    Returns:
        True if the content has changed, False if unchanged.
    """
    if resource.file_hash == new_hash:
        logger.debug(
            "No content change for resource.id=%s url=%s",
            resource.id,
            resource.source_url,
        )
        return False

    # Content has changed — archive old hash and update current
    old_hash = resource.file_hash
    history = list(resource.file_hash_history or [])

    if old_hash and old_hash not in history:
        history.append(old_hash)

    resource.file_hash_history = history
    resource.file_hash = new_hash
    db_session.add(resource)
    db_session.commit()

    logger.info(
        "Content change detected for resource.id=%s url=%s — old_hash=%s new_hash=%s",
        resource.id,
        resource.source_url,
        old_hash,
        new_hash,
    )
    return True


def periodic_rehash(data_root: str, db_session: "Session") -> list[dict]:
    """Verify that stored PDF files still match their recorded hashes.

    Walks all resources in the DB that have a local_path set, recomputes
    the hash of the file on disk, and reports any mismatches.

    Args:
        data_root: Root directory for the local PDF store.
        db_session: Active SQLAlchemy database session.

    Returns:
        List of dicts describing mismatches:
            [{"resource_id": int, "expected": str, "actual": str, "path": str}]
    """
    from app.models.resource import Resource

    mismatches = []
    resources = (
        db_session.query(Resource)
        .filter(Resource.local_path.isnot(None))
        .all()
    )

    for resource in resources:
        full_path = Path(data_root) / resource.local_path
        if not full_path.exists():
            logger.warning(
                "File missing from disk: resource.id=%s path=%s",
                resource.id,
                full_path,
            )
            continue

        actual_hash = compute_hash(full_path.read_bytes())
        if actual_hash != resource.file_hash:
            logger.error(
                "Hash mismatch for resource.id=%s path=%s expected=%s actual=%s",
                resource.id,
                full_path,
                resource.file_hash,
                actual_hash,
            )
            mismatches.append(
                {
                    "resource_id": resource.id,
                    "expected": resource.file_hash,
                    "actual": actual_hash,
                    "path": str(full_path),
                }
            )

    return mismatches
