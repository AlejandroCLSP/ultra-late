"""
app/api/collections.py — Favourites and collections API endpoints.

Phase 6 endpoints (favourites):
  POST /api/favourites/questions/{id}  — toggle star on a question
  POST /api/favourites/resources/{id}  — toggle star on a resource
  GET  /api/favourites/questions       — list starred questions
  GET  /api/favourites/resources       — list starred resources

Phase 12 — Collections full CRUD (single-user, no sharing):
  POST   /api/collections                          — create collection
  GET    /api/collections                          — list collections (with counts)
  GET    /api/collections/{id}                     — get single collection
  PUT    /api/collections/{id}                     — update name/description
  DELETE /api/collections/{id}                     — delete collection
  POST   /api/collections/{id}/questions           — add questions
  DELETE /api/collections/{id}/questions/{qid}     — remove question

# DEFERRED: sharing — no sharing endpoints in this phase.
# The Collection model has is_shared/shared_with fields for future use.
# See T300 for the sharing placeholder test.

Authentication: all endpoints require a valid Bearer token.
Stored in: UserPreference.favourite_question_ids and favourite_resource_ids (JSON arrays).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ReviewStatus, UserRole
from app.models.question import Question
from app.models.resource import Resource
from app.models.user import User, UserPreference
from app.schemas.collection import (
    AddQuestionsRequest,
    CollectionCreate,
    CollectionListItem,
    CollectionResponse,
    CollectionUpdate,
)
from app.schemas.question import QuestionListItem
from app.schemas.resource import ResourceListItem
from app.services.auth.rbac import get_current_user
from app.services.collections_service import (
    add_questions_to_collection,
    create_collection,
    delete_collection,
    get_collection,
    list_collections,
    remove_question_from_collection,
    update_collection,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/favourites", tags=["favourites"])
collections_router = APIRouter(prefix="/collections", tags=["collections"])


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class FavouriteToggleResponse(BaseModel):
    """Response for toggle operations."""
    is_favourite: bool
    favourite_question_ids: list[int] = []
    favourite_resource_ids: list[int] = []


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_or_create_preference(user: User, db: Session) -> UserPreference:
    """Get or create UserPreference for the current user."""
    pref = db.query(UserPreference).filter_by(user_id=user.id).first()
    if pref is None:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
        db.flush()
    return pref


# ---------------------------------------------------------------------------
# POST /api/favourites/questions/{question_id} — toggle star
# ---------------------------------------------------------------------------


@router.post(
    "/questions/{question_id}",
    response_model=FavouriteToggleResponse,
    summary="Toggle star on a question",
)
def toggle_favourite_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FavouriteToggleResponse:
    """Star or unstar a question. If already starred, removes the star (toggle).

    Args:
        question_id: The ID of the question to star/unstar.

    Returns:
        FavouriteToggleResponse with current star state and updated ID lists.

    Raises:
        404: If the question does not exist.
        401: If not authenticated.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"Question {question_id} not found.")

    pref = _get_or_create_preference(current_user, db)

    current_ids: list[int] = list(pref.favourite_question_ids or [])
    if question_id in current_ids:
        current_ids.remove(question_id)
        is_favourite = False
    else:
        current_ids.append(question_id)
        is_favourite = True

    pref.favourite_question_ids = current_ids
    db.commit()
    db.refresh(pref)

    logger.info(
        "User id=%s %s question id=%s",
        current_user.id,
        "starred" if is_favourite else "unstarred",
        question_id,
    )

    return FavouriteToggleResponse(
        is_favourite=is_favourite,
        favourite_question_ids=pref.favourite_question_ids,
        favourite_resource_ids=list(pref.favourite_resource_ids or []),
    )


# ---------------------------------------------------------------------------
# POST /api/favourites/resources/{resource_id} — toggle star
# ---------------------------------------------------------------------------


@router.post(
    "/resources/{resource_id}",
    response_model=FavouriteToggleResponse,
    summary="Toggle star on a resource",
)
def toggle_favourite_resource(
    resource_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FavouriteToggleResponse:
    """Star or unstar a resource.

    Args:
        resource_id: The ID of the resource to star/unstar.

    Returns:
        FavouriteToggleResponse with current star state and updated ID lists.

    Raises:
        404: If the resource does not exist.
        401: If not authenticated.
    """
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail=f"Resource {resource_id} not found.")

    pref = _get_or_create_preference(current_user, db)

    current_ids: list[int] = list(pref.favourite_resource_ids or [])
    if resource_id in current_ids:
        current_ids.remove(resource_id)
        is_favourite = False
    else:
        current_ids.append(resource_id)
        is_favourite = True

    pref.favourite_resource_ids = current_ids
    db.commit()
    db.refresh(pref)

    logger.info(
        "User id=%s %s resource id=%s",
        current_user.id,
        "starred" if is_favourite else "unstarred",
        resource_id,
    )

    return FavouriteToggleResponse(
        is_favourite=is_favourite,
        favourite_question_ids=list(pref.favourite_question_ids or []),
        favourite_resource_ids=pref.favourite_resource_ids,
    )


# ---------------------------------------------------------------------------
# GET /api/favourites/questions — list starred questions
# ---------------------------------------------------------------------------


@router.get(
    "/questions",
    response_model=list[QuestionListItem],
    summary="List starred/favourite questions",
)
def list_favourite_questions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[QuestionListItem]:
    """Return all questions starred by the current user.

    Questions that have since been deleted or are no longer available
    are silently omitted from the response.

    Raises:
        401: If not authenticated.
    """
    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if pref is None or not pref.favourite_question_ids:
        return []

    questions = (
        db.query(Question)
        .filter(Question.id.in_(pref.favourite_question_ids))
        .all()
    )

    result = []
    for q in questions:
        item = QuestionListItem.model_validate(q)
        item.is_favourite = True
        result.append(item)

    return result


# ---------------------------------------------------------------------------
# GET /api/favourites/resources — list starred resources
# ---------------------------------------------------------------------------


@router.get(
    "/resources",
    response_model=list[ResourceListItem],
    summary="List starred/favourite resources",
)
def list_favourite_resources(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ResourceListItem]:
    """Return all resources starred by the current user.

    Raises:
        401: If not authenticated.
    """
    pref = db.query(UserPreference).filter_by(user_id=current_user.id).first()
    if pref is None or not pref.favourite_resource_ids:
        return []

    resources = (
        db.query(Resource)
        .filter(Resource.id.in_(pref.favourite_resource_ids))
        .all()
    )

    return [ResourceListItem.model_validate(r) for r in resources]


# ===========================================================================
# Phase 12 — Collections full CRUD
# ===========================================================================
# DEFERRED: sharing — no sharing endpoints below. The Collection ORM model
# has is_shared / shared_with fields reserved for a future sharing feature.
# See T300 for the placeholder stub test.
# ===========================================================================


@collections_router.post(
    "",
    response_model=CollectionResponse,
    status_code=201,
    summary="Create a new collection",
)
def create_collection_endpoint(
    body: CollectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Create a named, user-owned collection.

    Collections are private to the operator — no sharing in this phase.

    Args:
        body: Collection name and optional description.

    Returns:
        Created collection with ID and timestamps.

    Raises:
        401: If not authenticated.
    """
    col = create_collection(
        db=db,
        user_id=current_user.id,
        name=body.name,
        description=body.description,
    )
    return CollectionResponse.from_orm_collection(col)


@collections_router.get(
    "",
    response_model=list[CollectionListItem],
    summary="List all collections for the current user",
)
def list_collections_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CollectionListItem]:
    """Return all collections owned by the current user.

    Ordered by most recently modified first. Each item includes
    question_count and updated_at.

    Raises:
        401: If not authenticated.
    """
    collections = list_collections(db=db, user_id=current_user.id)
    return [CollectionListItem.from_orm_collection(c) for c in collections]


@collections_router.get(
    "/{collection_id}",
    response_model=CollectionResponse,
    summary="Get a single collection with full question ID list",
)
def get_collection_endpoint(
    collection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Fetch a collection by ID (owner only).

    Raises:
        404: If collection not found or not owned by current user.
        401: If not authenticated.
    """
    col = get_collection(db=db, collection_id=collection_id, user_id=current_user.id)
    return CollectionResponse.from_orm_collection(col)


@collections_router.put(
    "/{collection_id}",
    response_model=CollectionResponse,
    summary="Update a collection's name or description",
)
def update_collection_endpoint(
    collection_id: int,
    body: CollectionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Update name and/or description of a collection (owner only).

    Raises:
        404: If collection not found or not owned by current user.
        401: If not authenticated.
    """
    col = update_collection(
        db=db,
        collection_id=collection_id,
        user_id=current_user.id,
        name=body.name,
        description=body.description,
    )
    return CollectionResponse.from_orm_collection(col)


@collections_router.delete(
    "/{collection_id}",
    status_code=204,
    summary="Delete a collection",
)
def delete_collection_endpoint(
    collection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a collection and all its question entries (owner only).

    Raises:
        404: If collection not found or not owned by current user.
        401: If not authenticated.
    """
    delete_collection(db=db, collection_id=collection_id, user_id=current_user.id)


@collections_router.post(
    "/{collection_id}/questions",
    response_model=CollectionResponse,
    summary="Add questions to a collection",
)
def add_questions_endpoint(
    collection_id: int,
    body: AddQuestionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Add one or more question IDs to a collection (idempotent).

    Args:
        body: List of question_ids to add.

    Raises:
        404: If collection not found or not owned by current user.
        401: If not authenticated.
    """
    col = add_questions_to_collection(
        db=db,
        collection_id=collection_id,
        question_ids=body.question_ids,
        user_id=current_user.id,
    )
    return CollectionResponse.from_orm_collection(col)


@collections_router.delete(
    "/{collection_id}/questions/{question_id}",
    response_model=CollectionResponse,
    summary="Remove a question from a collection",
)
def remove_question_endpoint(
    collection_id: int,
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Remove a question ID from a collection (no-op if not present).

    Raises:
        404: If collection not found or not owned by current user.
        401: If not authenticated.
    """
    col = remove_question_from_collection(
        db=db,
        collection_id=collection_id,
        question_id=question_id,
        user_id=current_user.id,
    )
    return CollectionResponse.from_orm_collection(col)
