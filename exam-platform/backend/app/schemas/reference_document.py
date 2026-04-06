"""
schemas/reference_document.py — Pydantic schemas for ReferenceDocument and
FormulaLibraryEntry API.

Schemas:
  ReferenceDocumentCreate   — POST request body
  ReferenceDocumentUpdate   — PUT request body (all optional)
  ReferenceDocumentResponse — Response including formula entries count
  FormulaLibraryEntryResponse — Full formula entry response
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


# ---------------------------------------------------------------------------
# ReferenceDocument schemas
# ---------------------------------------------------------------------------

class ReferenceDocumentCreate(BaseModel):
    """Request body for POST /api/admin/reference-documents."""

    resource_id: int
    document_subtype: Optional[str] = None
    subject: Optional[str] = None
    board: Optional[str] = None
    fallback_used: bool = False
    full_text: Optional[str] = None


class ReferenceDocumentUpdate(BaseModel):
    """Request body for PUT /api/admin/reference-documents/{id}.

    All fields optional — only provided fields are updated.
    """

    document_subtype: Optional[str] = None
    subject: Optional[str] = None
    board: Optional[str] = None
    is_verified: Optional[bool] = None
    fallback_used: Optional[bool] = None
    full_text: Optional[str] = None


class ReferenceDocumentResponse(BaseModel):
    """Full response schema for a ReferenceDocument."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    document_subtype: Optional[str] = None
    subject: Optional[str] = None
    board: Optional[str] = None
    is_verified: bool
    fallback_used: bool
    created_at: datetime
    formula_entry_count: int = 0

    @classmethod
    def from_orm_with_count(cls, rd) -> "ReferenceDocumentResponse":
        """Create response with formula entry count."""
        return cls(
            id=rd.id,
            resource_id=rd.resource_id,
            document_subtype=rd.document_subtype,
            subject=rd.subject,
            board=rd.board,
            is_verified=rd.is_verified,
            fallback_used=rd.fallback_used,
            created_at=rd.created_at,
            formula_entry_count=len(rd.formula_entries) if rd.formula_entries else 0,
        )


# ---------------------------------------------------------------------------
# FormulaLibraryEntry schemas
# ---------------------------------------------------------------------------

class FormulaLibraryEntryResponse(BaseModel):
    """Full response schema for a FormulaLibraryEntry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_document_id: int
    formula_latex: str
    formula_description: Optional[str] = None
    subject: Optional[str] = None
    topic: Optional[str] = None
    board: Optional[str] = None
    is_verified: bool
