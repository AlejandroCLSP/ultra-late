"""
tests/unit/test_reference_document.py — Unit tests for ReferenceDocument CRUD and
FormulaLibraryEntry creation.

Tests cover:
- ReferenceDocument CRUD operations (create, read, update, delete)
- FormulaLibraryEntry creation from formula sheet processing
- Admin verification workflow (is_verified flag)
- fallback_used and full_text fields on ReferenceDocument
- FormulaLibraryEntry filtering by subject/board
- is_verified toggle on FormulaLibraryEntry
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry
from app.models.resource import Resource


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    """In-memory SQLite session for unit tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()

    # Create a minimal Resource record to satisfy FK constraint
    res = Resource(
        exam_board="AQA",
        document_type="ReferenceSupplement",
        source_url="https://aqa.org.uk/formula-sheet.pdf",
    )
    session.add(res)
    session.commit()
    session.refresh(res)
    session.resource_id = res.id

    yield session
    session.close()


# ---------------------------------------------------------------------------
# Tests: ReferenceDocument CRUD
# ---------------------------------------------------------------------------

class TestReferenceDocumentCRUD:
    """Basic CRUD operations on ReferenceDocument."""

    def test_create_reference_document(self, db):
        rd = ReferenceDocument(
            resource_id=db.resource_id,
            document_subtype="FormulaSheet",
            subject="Mathematics",
            board="AQA",
        )
        db.add(rd)
        db.commit()
        db.refresh(rd)
        assert rd.id is not None
        assert rd.document_subtype == "FormulaSheet"
        assert rd.subject == "Mathematics"
        assert rd.board == "AQA"

    def test_defaults_are_set(self, db):
        rd = ReferenceDocument(
            resource_id=db.resource_id,
        )
        db.add(rd)
        db.commit()
        db.refresh(rd)
        assert rd.is_verified is False
        assert rd.fallback_used is False
        assert rd.full_text is None

    def test_read_by_id(self, db):
        rd = ReferenceDocument(
            resource_id=db.resource_id,
            document_subtype="DataBooklet",
        )
        db.add(rd)
        db.commit()
        fetched = db.get(ReferenceDocument, rd.id)
        assert fetched is not None
        assert fetched.document_subtype == "DataBooklet"

    def test_update_subject(self, db):
        rd = ReferenceDocument(
            resource_id=db.resource_id,
            subject="Biology",
        )
        db.add(rd)
        db.commit()
        rd.subject = "Chemistry"
        db.commit()
        fetched = db.get(ReferenceDocument, rd.id)
        assert fetched.subject == "Chemistry"

    def test_delete_reference_document(self, db):
        rd = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd)
        db.commit()
        rd_id = rd.id
        db.delete(rd)
        db.commit()
        assert db.get(ReferenceDocument, rd_id) is None

    def test_created_at_set_automatically(self, db):
        rd = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd)
        db.commit()
        db.refresh(rd)
        assert rd.created_at is not None

    def test_fallback_used_flag(self, db):
        rd = ReferenceDocument(
            resource_id=db.resource_id,
            fallback_used=True,
            full_text="This is the full examiner report text.",
            document_subtype="ExaminerReport",
        )
        db.add(rd)
        db.commit()
        db.refresh(rd)
        assert rd.fallback_used is True
        assert rd.full_text == "This is the full examiner report text."

    def test_unique_resource_id_constraint(self, db):
        """Two ReferenceDocuments cannot share the same resource_id."""
        rd1 = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd1)
        db.commit()

        rd2 = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd2)
        with pytest.raises(Exception):
            db.commit()
        db.rollback()


# ---------------------------------------------------------------------------
# Tests: Admin verification workflow
# ---------------------------------------------------------------------------

class TestAdminVerificationWorkflow:
    """is_verified flag for admin approval of reference documents."""

    def test_not_verified_by_default(self, db):
        rd = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd)
        db.commit()
        assert rd.is_verified is False

    def test_set_verified(self, db):
        rd = ReferenceDocument(resource_id=db.resource_id)
        db.add(rd)
        db.commit()
        rd.is_verified = True
        db.commit()
        db.refresh(rd)
        assert rd.is_verified is True

    def test_query_only_verified(self, db):
        for _ in range(3):
            # Create new resource for each
            res = Resource(
                exam_board="OCR",
                document_type="ReferenceSupplement",
                source_url=f"https://ocr.org.uk/sheet-{_}.pdf",
            )
            db.add(res)
            db.commit()
            rd = ReferenceDocument(resource_id=res.id, is_verified=(_ == 0))
            db.add(rd)
        db.commit()
        verified = db.query(ReferenceDocument).filter(ReferenceDocument.is_verified.is_(True)).all()
        assert len(verified) >= 1


# ---------------------------------------------------------------------------
# Tests: FormulaLibraryEntry
# ---------------------------------------------------------------------------

class TestFormulaLibraryEntry:
    """FormulaLibraryEntry creation and management."""

    def _create_ref_doc(self, db) -> ReferenceDocument:
        rd = ReferenceDocument(
            resource_id=db.resource_id,
            document_subtype="FormulaSheet",
            subject="Mathematics",
            board="AQA",
        )
        db.add(rd)
        db.commit()
        db.refresh(rd)
        return rd

    def test_create_formula_entry(self, db):
        rd = self._create_ref_doc(db)
        entry = FormulaLibraryEntry(
            reference_document_id=rd.id,
            formula_latex=r"E = mc^2",
            formula_description="Mass-energy equivalence",
            subject="Physics",
            topic="Relativity",
            board="AQA",
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        assert entry.id is not None
        assert entry.formula_latex == r"E = mc^2"
        assert entry.board == "AQA"

    def test_formula_not_verified_by_default(self, db):
        rd = self._create_ref_doc(db)
        entry = FormulaLibraryEntry(
            reference_document_id=rd.id,
            formula_latex=r"F = ma",
        )
        db.add(entry)
        db.commit()
        assert entry.is_verified is False

    def test_verify_formula_entry(self, db):
        rd = self._create_ref_doc(db)
        entry = FormulaLibraryEntry(
            reference_document_id=rd.id,
            formula_latex=r"\int x dx = \frac{x^2}{2} + C",
        )
        db.add(entry)
        db.commit()
        entry.is_verified = True
        db.commit()
        db.refresh(entry)
        assert entry.is_verified is True

    def test_filter_by_subject(self, db):
        rd = self._create_ref_doc(db)
        for subj in ["Mathematics", "Physics", "Mathematics"]:
            e = FormulaLibraryEntry(
                reference_document_id=rd.id,
                formula_latex=r"x^2",
                subject=subj,
            )
            db.add(e)
        db.commit()
        maths = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.subject == "Mathematics")
            .all()
        )
        assert len(maths) >= 2

    def test_filter_by_board(self, db):
        rd = self._create_ref_doc(db)
        for board in ["AQA", "OCR", "AQA"]:
            e = FormulaLibraryEntry(
                reference_document_id=rd.id,
                formula_latex=r"v = u + at",
                board=board,
            )
            db.add(e)
        db.commit()
        aqa_entries = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.board == "AQA")
            .all()
        )
        assert len(aqa_entries) >= 2

    def test_cascade_delete_removes_entries(self, db):
        """Deleting a ReferenceDocument cascades to FormulaLibraryEntry."""
        rd = self._create_ref_doc(db)
        for i in range(3):
            e = FormulaLibraryEntry(
                reference_document_id=rd.id,
                formula_latex=f"formula_{i}",
            )
            db.add(e)
        db.commit()
        rd_id = rd.id
        db.delete(rd)
        db.commit()
        remaining = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.reference_document_id == rd_id)
            .all()
        )
        assert len(remaining) == 0

    def test_relationship_access(self, db):
        """formula_entries relationship returns the correct entries."""
        rd = self._create_ref_doc(db)
        for i in range(2):
            e = FormulaLibraryEntry(
                reference_document_id=rd.id,
                formula_latex=f"E_{i}",
            )
            db.add(e)
        db.commit()
        db.refresh(rd)
        assert len(rd.formula_entries) == 2
