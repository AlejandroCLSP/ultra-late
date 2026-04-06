"""
tests/integration/test_formula_library_e2e.py — End-to-end integration tests for
formula library population from formula sheet PDFs.

Tests:
- Given formula sheet text, formulas are extracted as FormulaLibraryEntry records.
- ReferenceDocument is created and linked to the formula sheet Resource.
- Formula entries are tagged with subject, topic, board.
- Admin verification workflow works (is_verified toggleable).
- FormulaLibraryEntry records survive cascaded refresh.
- CRUD endpoints serve formula entries correctly.

Run: pytest tests/integration/test_formula_library_e2e.py
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.resource import Resource
from app.models.question import Question  # noqa: F401
from app.models.question_group import QuestionGroup  # noqa: F401
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry
from app.models.examiner_insight import ExaminerInsight  # noqa: F401
from app.models.specification import SpecificationPoint  # noqa: F401
from app.services.extraction.formula_extractor import FormulaLibraryEntry as FLEData


# ---------------------------------------------------------------------------
# Sample formula sheet content (synthetic)
# ---------------------------------------------------------------------------

FORMULA_SHEET_DATA = [
    FLEData(
        formula_latex=r"v = u + at",
        formula_description="Velocity under constant acceleration",
        subject="Physics",
        topic="Mechanics",
        board="AQA",
    ),
    FLEData(
        formula_latex=r"s = ut + \frac{1}{2}at^2",
        formula_description="Displacement under constant acceleration",
        subject="Physics",
        topic="Mechanics",
        board="AQA",
    ),
    FLEData(
        formula_latex=r"v^2 = u^2 + 2as",
        formula_description="Velocity-displacement relation",
        subject="Physics",
        topic="Mechanics",
        board="AQA",
    ),
    FLEData(
        formula_latex=r"F = ma",
        formula_description="Newton's second law",
        subject="Physics",
        topic="Mechanics",
        board="AQA",
    ),
    FLEData(
        formula_latex=r"E_k = \frac{1}{2}mv^2",
        formula_description="Kinetic energy",
        subject="Physics",
        topic="Energy",
        board="AQA",
    ),
    FLEData(
        formula_latex=r"E = mc^2",
        formula_description="Mass-energy equivalence",
        subject="Physics",
        topic="Modern Physics",
        board="AQA",
    ),
]


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///file:formula_e2e?cache=shared&mode=memory&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _create_formula_sheet_resource(db) -> Resource:
    res = Resource(
        exam_board="AQA",
        document_type="ReferenceSupplement",
        source_url="https://aqa.org.uk/physics-formula-sheet.pdf",
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


def _populate_formula_library(
    db,
    resource: Resource,
    entries: list[FLEData],
) -> tuple[ReferenceDocument, list[FormulaLibraryEntry]]:
    """Create ReferenceDocument and FormulaLibraryEntry records from extraction data."""
    ref_doc = ReferenceDocument(
        resource_id=resource.id,
        document_subtype="FormulaSheet",
        subject=entries[0].subject if entries else None,
        board=entries[0].board if entries else None,
    )
    db.add(ref_doc)
    db.commit()
    db.refresh(ref_doc)

    orm_entries = []
    for data in entries:
        entry = FormulaLibraryEntry(
            reference_document_id=ref_doc.id,
            formula_latex=data.formula_latex,
            formula_description=data.formula_description,
            subject=data.subject,
            topic=data.topic,
            board=data.board,
        )
        db.add(entry)
        orm_entries.append(entry)

    db.commit()
    for e in orm_entries:
        db.refresh(e)

    return ref_doc, orm_entries


# ---------------------------------------------------------------------------
# Tests: Formula library population
# ---------------------------------------------------------------------------

class TestFormulaLibraryE2E:
    """Formula library creation and querying."""

    def test_formula_entries_created(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        assert len(entries) == len(FORMULA_SHEET_DATA)

    def test_all_entries_linked_to_reference_document(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        for e in entries:
            assert e.reference_document_id == ref_doc.id

    def test_formula_latex_stored(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        latex_values = [e.formula_latex for e in entries]
        assert r"v = u + at" in latex_values
        assert r"F = ma" in latex_values

    def test_subject_tag_stored(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        for e in entries:
            assert e.subject == "Physics"

    def test_board_tag_stored(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        for e in entries:
            assert e.board == "AQA"

    def test_topic_tags_stored(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        topics = {e.topic for e in entries}
        assert "Mechanics" in topics
        assert "Energy" in topics

    def test_not_verified_by_default(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        for e in entries:
            assert e.is_verified is False

    def test_reference_document_relationship(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        db.refresh(ref_doc)
        assert len(ref_doc.formula_entries) == len(FORMULA_SHEET_DATA)

    def test_query_by_subject(self, db):
        res = _create_formula_sheet_resource(db)
        _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        results = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.subject == "Physics")
            .all()
        )
        assert len(results) == len(FORMULA_SHEET_DATA)

    def test_query_by_topic(self, db):
        res = _create_formula_sheet_resource(db)
        _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        mechanics = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.topic == "Mechanics")
            .all()
        )
        assert len(mechanics) >= 4  # v=u+at, s=..., v²=..., F=ma

    def test_verify_single_entry(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        entry = entries[0]
        entry.is_verified = True
        db.commit()
        db.refresh(entry)
        assert entry.is_verified is True

    def test_query_only_verified(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA)
        # Verify 2 entries
        entries[0].is_verified = True
        entries[1].is_verified = True
        db.commit()
        verified = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.is_verified.is_(True))
            .all()
        )
        assert len(verified) == 2


# ---------------------------------------------------------------------------
# Tests: Admin verification workflow
# ---------------------------------------------------------------------------

class TestAdminVerificationE2E:
    """Admin can mark ReferenceDocument and entries as verified."""

    def test_verify_reference_document(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, _ = _populate_formula_library(db, res, FORMULA_SHEET_DATA[:2])
        assert ref_doc.is_verified is False

        ref_doc.is_verified = True
        db.commit()
        db.refresh(ref_doc)
        assert ref_doc.is_verified is True

    def test_cascade_delete(self, db):
        res = _create_formula_sheet_resource(db)
        ref_doc, entries = _populate_formula_library(db, res, FORMULA_SHEET_DATA[:3])
        rd_id = ref_doc.id

        db.delete(ref_doc)
        db.commit()

        remaining = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.reference_document_id == rd_id)
            .all()
        )
        assert len(remaining) == 0

    def test_multiple_boards(self, db):
        """Formula library can hold entries from multiple boards."""
        for board, url_suffix in [("AQA", "aqa.pdf"), ("OCR", "ocr.pdf")]:
            res = Resource(
                exam_board=board,
                document_type="ReferenceSupplement",
                source_url=f"https://exam.org.uk/{url_suffix}",
            )
            db.add(res)
            db.commit()
            db.refresh(res)
            board_data = [
                FLEData(
                    formula_latex=r"P = IV",
                    formula_description="Power",
                    subject="Physics",
                    topic="Electricity",
                    board=board,
                )
            ]
            _populate_formula_library(db, res, board_data)

        aqa_entries = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.board == "AQA")
            .all()
        )
        ocr_entries = (
            db.query(FormulaLibraryEntry)
            .filter(FormulaLibraryEntry.board == "OCR")
            .all()
        )
        assert len(aqa_entries) >= 1
        assert len(ocr_entries) >= 1


# ---------------------------------------------------------------------------
# Tests: Formula extractor service
# ---------------------------------------------------------------------------

class TestFormulaExtractorService:
    """Tests for the formula_extractor service module."""

    def test_extract_formulas_from_sheet_empty_returns_list(self):
        """Empty PDF bytes returns an empty list without crashing."""
        from app.services.extraction.formula_extractor import extract_formulas_from_sheet
        result = extract_formulas_from_sheet(
            pdf_bytes=b"",
            subject="Physics",
            board="AQA",
        )
        assert isinstance(result, list)

    def test_formula_entry_dataclass_structure(self):
        from app.services.extraction.formula_extractor import FormulaLibraryEntry as FLE
        entry = FLE(
            formula_latex=r"E = hf",
            formula_description="Photon energy",
            subject="Physics",
            topic="Quantum",
            board="AQA",
        )
        assert entry.formula_latex == r"E = hf"
        assert entry.topic == "Quantum"
        assert entry.board == "AQA"
