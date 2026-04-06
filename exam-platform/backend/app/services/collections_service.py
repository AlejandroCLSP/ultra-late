"""
app/services/collections_service.py — Collections business logic.

Provides full CRUD for single-user named collections.

Single-user design: this is a private operator tool. Collections belong to
a user (user_id FK) and are never shared between users. Sharing is
a DEFERRED feature — see T300 for the placeholder.

Functions:
    create_collection       — create a new named collection for a user
    list_collections        — return all collections owned by user (ordered by updated_at)
    get_collection          — fetch a single collection by ID (raises 404 if not found / wrong owner)
    update_collection       — update name and/or description
    delete_collection       — delete collection (cascade removes all question entries)
    add_question_to_collection     — add a single question ID to a collection (idempotent)
    add_questions_to_collection    — add multiple question IDs (bulk, idempotent)
    remove_question_from_collection — remove a single question ID (no-op if absent)
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.collection import Collection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# CRUD operations
# ---------------------------------------------------------------------------

def create_collection(
    db: Session,
    user_id: int,
    name: str,
    description: Optional[str] = None,
) -> Collection:
    """Create and persist a new collection for the given user.

    Args:
        db: Database session.
        user_id: ID of the owning user.
        name: Display name (max 300 chars).
        description: Optional description.

    Returns:
        The persisted Collection ORM object.
    """
    collection = Collection(
        user_id=user_id,
        name=name,
        description=description,
        question_ids=[],
    )
    db.add(collection)
    db.commit()
    db.refresh(collection)
    logger.info("Created collection id=%s name=%r user=%s", collection.id, name, user_id)
    return collection


def list_collections(db: Session, user_id: int) -> list[Collection]:
    """Return all collections owned by the given user, ordered by updated_at DESC.

    Args:
        db: Database session.
        user_id: ID of the requesting user.

    Returns:
        List of Collection ORM objects (may be empty).
    """
    return (
        db.query(Collection)
        .filter(Collection.user_id == user_id)
        .order_by(Collection.updated_at.desc())
        .all()
    )


def get_collection(db: Session, collection_id: int, user_id: int) -> Collection:
    """Fetch a collection by ID, verifying ownership.

    Args:
        db: Database session.
        collection_id: Primary key of the collection.
        user_id: Requesting user ID (must be owner).

    Returns:
        Collection ORM object.

    Raises:
        HTTPException 404: If not found or user does not own it.
    """
    collection = db.get(Collection, collection_id)
    if collection is None or collection.user_id != user_id:
        raise HTTPException(
            status_code=404,
            detail=f"Collection {collection_id} not found.",
        )
    return collection


def update_collection(
    db: Session,
    collection_id: int,
    user_id: int,
    name: Optional[str] = None,
    description: Optional[str] = None,
) -> Collection:
    """Update the name and/or description of a collection.

    At least one of name/description must be provided. Fields not provided
    are left unchanged.

    Args:
        db: Database session.
        collection_id: Primary key of the collection.
        user_id: Requesting user ID (must be owner).
        name: New name (optional).
        description: New description (optional).

    Returns:
        Updated Collection ORM object.

    Raises:
        HTTPException 404: If collection not found or wrong owner.
    """
    collection = get_collection(db, collection_id, user_id)
    if name is not None:
        collection.name = name
    if description is not None:
        collection.description = description
    db.commit()
    db.refresh(collection)
    logger.info("Updated collection id=%s user=%s", collection_id, user_id)
    return collection


def delete_collection(db: Session, collection_id: int, user_id: int) -> None:
    """Delete a collection and all its question entries.

    Args:
        db: Database session.
        collection_id: Primary key of the collection.
        user_id: Requesting user ID (must be owner).

    Raises:
        HTTPException 404: If collection not found or wrong owner.
    """
    collection = get_collection(db, collection_id, user_id)
    db.delete(collection)
    db.commit()
    logger.info("Deleted collection id=%s user=%s", collection_id, user_id)


# ---------------------------------------------------------------------------
# Question membership operations
# ---------------------------------------------------------------------------

def add_question_to_collection(
    db: Session,
    collection_id: int,
    question_id: int,
    user_id: int,
) -> Collection:
    """Add a question ID to a collection (idempotent — no duplicate entries).

    Args:
        db: Database session.
        collection_id: Target collection ID.
        question_id: Question to add.
        user_id: Requesting user (must own the collection).

    Returns:
        Updated Collection ORM object.

    Raises:
        HTTPException 404: If collection not found or wrong owner.
    """
    collection = get_collection(db, collection_id, user_id)
    ids: list[int] = list(collection.question_ids or [])
    if question_id not in ids:
        ids.append(question_id)
        collection.question_ids = ids
        db.commit()
        db.refresh(collection)
        logger.info(
            "Added question %s to collection %s (user %s)",
            question_id, collection_id, user_id,
        )
    return collection


def add_questions_to_collection(
    db: Session,
    collection_id: int,
    question_ids: list[int],
    user_id: int,
) -> Collection:
    """Add multiple question IDs to a collection (bulk, idempotent).

    Args:
        db: Database session.
        collection_id: Target collection ID.
        question_ids: List of question IDs to add.
        user_id: Requesting user (must own the collection).

    Returns:
        Updated Collection ORM object.
    """
    collection = get_collection(db, collection_id, user_id)
    existing: list[int] = list(collection.question_ids or [])
    added = 0
    for qid in question_ids:
        if qid not in existing:
            existing.append(qid)
            added += 1
    collection.question_ids = existing
    db.commit()
    db.refresh(collection)
    logger.info(
        "Added %d question(s) to collection %s (user %s)",
        added, collection_id, user_id,
    )
    return collection


def remove_question_from_collection(
    db: Session,
    collection_id: int,
    question_id: int,
    user_id: int,
) -> Collection:
    """Remove a question ID from a collection (no-op if question not in collection).

    Args:
        db: Database session.
        collection_id: Target collection ID.
        question_id: Question to remove.
        user_id: Requesting user (must own the collection).

    Returns:
        Updated Collection ORM object.

    Raises:
        HTTPException 404: If collection not found or wrong owner.
    """
    collection = get_collection(db, collection_id, user_id)
    ids: list[int] = list(collection.question_ids or [])
    if question_id in ids:
        ids.remove(question_id)
        collection.question_ids = ids
        db.commit()
        db.refresh(collection)
        logger.info(
            "Removed question %s from collection %s (user %s)",
            question_id, collection_id, user_id,
        )
    return collection
