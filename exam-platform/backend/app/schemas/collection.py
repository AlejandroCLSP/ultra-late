"""
app/schemas/collection.py — Pydantic schemas for Collection API.

CollectionCreate        — request body for POST /api/collections
CollectionUpdate        — request body for PUT /api/collections/{id}
CollectionResponse      — response for a single collection
CollectionListItem      — lightweight response for list views (question_count, updated_at)
AddQuestionsRequest     — request body for POST /api/collections/{id}/questions
RemoveQuestionRequest   — used internally (question_id in path, not body)

Sharing note:
  is_shared and shared_with are NOT included in any response schema.
  They are DEFERRED fields — present on the ORM model for future use,
  but must not be exposed via the API until sharing is implemented.
  # DEFERRED: sharing — do not add is_shared/shared_with to public schemas
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class CollectionCreate(BaseModel):
    """Request body for creating a new collection."""
    name: str = Field(..., min_length=1, max_length=300, description="Collection name")
    description: Optional[str] = Field(default=None, description="Optional description")


class CollectionUpdate(BaseModel):
    """Request body for updating a collection's name or description."""
    name: Optional[str] = Field(default=None, min_length=1, max_length=300)
    description: Optional[str] = Field(default=None)


class AddQuestionsRequest(BaseModel):
    """Request body for adding questions to a collection."""
    question_ids: list[int] = Field(..., min_length=1, description="IDs of questions to add")


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class CollectionResponse(BaseModel):
    """Full collection response including question ID list."""
    id: int
    name: str
    description: Optional[str] = None
    question_ids: list[int] = Field(default_factory=list)
    question_count: int
    created_at: datetime
    updated_at: datetime

    # DEFERRED: sharing — is_shared and shared_with intentionally omitted here.
    # The ORM model has these fields; they are not exposed until sharing is implemented.

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_collection(cls, collection) -> "CollectionResponse":
        """Build response from a Collection ORM object."""
        ids = collection.question_ids or []
        return cls(
            id=collection.id,
            name=collection.name,
            description=collection.description,
            question_ids=ids,
            question_count=len(ids),
            created_at=collection.created_at,
            updated_at=collection.updated_at,
        )


class CollectionListItem(BaseModel):
    """Lightweight collection response for list views."""
    id: int
    name: str
    description: Optional[str] = None
    question_count: int
    updated_at: datetime

    # DEFERRED: sharing — is_shared/shared_with not in public response

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_collection(cls, collection) -> "CollectionListItem":
        """Build list item from a Collection ORM object."""
        ids = collection.question_ids or []
        return cls(
            id=collection.id,
            name=collection.name,
            description=collection.description,
            question_count=len(ids),
            updated_at=collection.updated_at,
        )
