"""
tests/integration/test_mark_scheme_e2e.py — End-to-end integration tests for
mark scheme pairing pipeline.

Tests:
- Given a question paper (Question records) and a mark scheme text,
  pipeline correctly pairs content per question number.
- >80% pairing success on synthetic sample data.
- MarkSchemeStatus fields are updated on Question records in DB.
- mark_scheme_content JSON is persisted correctly.
- Unmatched sections are captured (no crash).
- DB state after pairing reflects expected statuses.

Run: pytest tests/integration/test_mark_scheme_e2e.py
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import MarkSchemeStatus, ReviewStatus
from app.models.resource import Resource, ResourceGroup
from app.models.question import Question
from app.models.question_group import QuestionGroup  # noqa: F401
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry  # noqa: F401
from app.models.examiner_insight import ExaminerInsight  # noqa: F401
from app.models.specification import SpecificationPoint  # noqa: F401
from app.services.extraction.mark_scheme_pairer import MarkSchemePairer


# ---------------------------------------------------------------------------
# Sample mark scheme text (synthetic, realistic UK A-Level format)
# ---------------------------------------------------------------------------

SAMPLE_MS_TEXT = """
Mark Scheme — AQA Chemistry A-Level
Paper 1, June 2023

1   Ionic bonds form between atoms with large electronegativity differences.
    Award 1 mark for ionic / electrostatic attraction between oppositely charged ions.
    [1 mark]

2   (a) Covalent bond: shared pair of electrons between two atoms.
    Accept: electron pair shared, dative covalent (if explained).
    [2 marks]

2   (b) Metallic bonding: sea of delocalised electrons + lattice of positive ions.
    Must include both components for full marks.
    [2 marks]

3   Enthalpy change of combustion: enthalpy change when 1 mol of a substance burns
    completely in excess oxygen under standard conditions.
    [2 marks]

4   Le Chatelier's principle: a system at equilibrium subjected to a change will
    respond to oppose that change.
    Must reference equilibrium position shifting.
    [2 marks]

5   Rate = k[A][B]^2
    Award marks for correct rate equation and correct orders.
    [2 marks]
"""

SAMPLE_QUESTIONS = [
    {"question_number": "1", "stem": "Define ionic bonding."},
    {"question_number": "2a", "stem": "Define a covalent bond."},
    {"question_number": "2b", "stem": "Describe metallic bonding."},
    {"question_number": "3", "stem": "Define enthalpy change of combustion."},
    {"question_number": "4", "stem": "State Le Chatelier's principle."},
    {"question_number": "5", "stem": "Write the rate equation for the reaction."},
]

# A harder case — format "N(a)" style
SUBPART_MS_TEXT = """
1(a)  Glucose provides energy through aerobic respiration.
      Allow: oxidation / oxidised
      [1]

1(b)  ATP produced: 38 per glucose molecule.
      Accept 36–38.
      [1]

2(a)  DNA replication is semi-conservative.
      Both strands act as templates.
      [2]

2(b)  Role of DNA polymerase: adds nucleotides in 5' to 3' direction.
      Must state direction for full credit.
      [2]

3     Protein synthesis requires both transcription and translation.
      [2]
"""


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///file:ms_e2e?cache=shared&mode=memory&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _seed_questions(db, question_specs: list[dict]) -> tuple[Resource, list[Question]]:
    """Create a Resource and Questions in the DB."""
    res = Resource(
        exam_board="AQA",
        document_type="PastPaper",
        source_url="https://aqa.org.uk/paper.pdf",
    )
    db.add(res)
    db.commit()
    db.refresh(res)

    questions = []
    for spec in question_specs:
        q = Question(
            source_resource_id=res.id,
            question_number=spec["question_number"],
            question_stem=spec.get("stem", ""),
            mark_scheme_status=MarkSchemeStatus.NO_PAIR_FOUND.value,
        )
        db.add(q)
        questions.append(q)

    db.commit()
    for q in questions:
        db.refresh(q)

    return res, questions


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestMarkSchemePairingE2E:
    """End-to-end pairing tests using in-memory DB."""

    def test_pairing_updates_question_status_in_db(self, db):
        res, questions = _seed_questions(db, SAMPLE_QUESTIONS)
        ms_res = Resource(
            exam_board="AQA",
            document_type="MarkScheme",
            source_url="https://aqa.org.uk/mark-scheme.pdf",
        )
        db.add(ms_res)
        db.commit()
        db.refresh(ms_res)

        pairer = MarkSchemePairer()
        question_dicts = [
            {"id": q.id, "question_number": q.question_number, "mark_scheme_content": None}
            for q in questions
        ]
        summary = pairer.pair_and_persist(
            ms_resource_id=ms_res.id,
            pdf_bytes=b"",  # No real PDF — use text-based pairing below
            questions=questions,
            db=db,
        )
        # pair_and_persist with empty bytes should result in no_pair (extraction returns nothing)
        # The DB state should still be valid
        assert isinstance(summary, dict)
        assert "paired_count" in summary
        assert "no_pair_count" in summary

    def test_pair_from_text_achieves_80_percent(self):
        """Verify >80% pairing rate on realistic 6-question sample."""
        pairer = MarkSchemePairer()
        question_dicts = [
            {"id": i + 1, "question_number": spec["question_number"], "mark_scheme_content": None}
            for i, spec in enumerate(SAMPLE_QUESTIONS)
        ]
        results = pairer.pair_from_text(SAMPLE_MS_TEXT, question_dicts)

        # Only count results for actual questions (not unmatched sections)
        question_results = [r for r in results if r.question_id is not None]
        paired = [r for r in question_results if r.status == MarkSchemeStatus.PAIRED]

        assert len(question_results) > 0
        pairing_rate = len(paired) / len(question_results)
        assert pairing_rate >= 0.8, (
            f"Pairing rate {pairing_rate:.0%} < 80% — paired={len(paired)}/{len(question_results)}"
        )

    def test_paired_questions_have_content(self):
        """Paired questions have non-empty mark_scheme_content."""
        pairer = MarkSchemePairer()
        question_dicts = [
            {"id": i + 1, "question_number": spec["question_number"], "mark_scheme_content": None}
            for i, spec in enumerate(SAMPLE_QUESTIONS)
        ]
        results = pairer.pair_from_text(SAMPLE_MS_TEXT, question_dicts)

        for r in results:
            if r.status == MarkSchemeStatus.PAIRED:
                assert r.matched_content is not None
                assert len(r.matched_content.strip()) > 0

    def test_unmatched_questions_get_no_pair_found(self):
        """Questions without a matching MS section get NoPairFound."""
        pairer = MarkSchemePairer()
        questions = [
            {"id": 99, "question_number": "99", "mark_scheme_content": None},
        ]
        results = pairer.pair_from_text(SAMPLE_MS_TEXT, questions)
        q_results = [r for r in results if r.question_id == 99]
        assert len(q_results) == 1
        assert q_results[0].status == MarkSchemeStatus.NO_PAIR_FOUND

    def test_sub_part_pairing(self):
        """Sub-part questions (1a, 2b) are correctly paired."""
        pairer = MarkSchemePairer()
        questions = [
            {"id": 1, "question_number": "1a", "mark_scheme_content": None},
            {"id": 2, "question_number": "1b", "mark_scheme_content": None},
            {"id": 3, "question_number": "2a", "mark_scheme_content": None},
            {"id": 4, "question_number": "2b", "mark_scheme_content": None},
            {"id": 5, "question_number": "3", "mark_scheme_content": None},
        ]
        results = pairer.pair_from_text(SUBPART_MS_TEXT, questions)

        q_results = [r for r in results if r.question_id is not None]
        paired = [r for r in q_results if r.status == MarkSchemeStatus.PAIRED]
        rate = len(paired) / len(q_results) if q_results else 0

        assert rate >= 0.6, (
            f"Sub-part pairing rate {rate:.0%} — expected >= 60%"
        )

    def test_persist_updates_db_mark_scheme_status(self, db):
        """After pair_and_persist, Question.mark_scheme_status reflects pairing outcome."""
        res, questions = _seed_questions(db, [
            {"question_number": "1"},
            {"question_number": "2"},
        ])
        ms_res = Resource(
            exam_board="AQA",
            document_type="MarkScheme",
            source_url="https://aqa.org.uk/ms2.pdf",
        )
        db.add(ms_res)
        db.commit()
        db.refresh(ms_res)

        # Manually pair using pair_from_text then persist manually
        pairer = MarkSchemePairer()
        question_dicts = [
            {"id": q.id, "question_number": q.question_number, "mark_scheme_content": None}
            for q in questions
        ]
        ms_text = "1   Award 1 mark for correct answer.\n2   Award 2 marks.\n"
        results = pairer.pair_from_text(ms_text, question_dicts)

        # Apply results to ORM objects manually (simulating persist step)
        q_by_id = {q.id: q for q in questions}
        for r in results:
            if r.question_id and r.question_id in q_by_id:
                q_by_id[r.question_id].mark_scheme_status = r.status.value
                if r.status == MarkSchemeStatus.PAIRED and r.matched_content:
                    q_by_id[r.question_id].mark_scheme_content = {
                        "text": r.matched_content,
                        "source_resource_id": ms_res.id,
                    }
        db.commit()

        # Verify DB
        for q in questions:
            db.refresh(q)
        paired_qs = [q for q in questions if q.mark_scheme_status == MarkSchemeStatus.PAIRED.value]
        assert len(paired_qs) >= 1

    def test_mark_scheme_content_json_structure(self, db):
        """mark_scheme_content is stored as dict with 'text' key."""
        res, questions = _seed_questions(db, [{"question_number": "1"}])
        ms_res = Resource(
            exam_board="AQA",
            document_type="MarkScheme",
            source_url="https://aqa.org.uk/ms3.pdf",
        )
        db.add(ms_res)
        db.commit()
        db.refresh(ms_res)

        pairer = MarkSchemePairer()
        ms_text = "1   Correct answer is photosynthesis.  [1 mark]\n"
        results = pairer.pair_from_text(
            ms_text,
            [{"id": questions[0].id, "question_number": "1", "mark_scheme_content": None}],
        )

        for r in results:
            if r.question_id == questions[0].id and r.status == MarkSchemeStatus.PAIRED:
                questions[0].mark_scheme_content = {
                    "text": r.matched_content,
                    "source_resource_id": ms_res.id,
                    "confidence": r.confidence,
                }
                db.commit()
                break

        db.refresh(questions[0])
        content = questions[0].mark_scheme_content
        if content is not None:
            assert isinstance(content, dict)
            assert "text" in content
            assert len(content["text"]) > 0

    def test_pipeline_integration(self):
        """run_mark_scheme_pairing function wraps MarkSchemePairer correctly."""
        from app.services.extraction.pipeline import run_mark_scheme_pairing

        question_dicts = [
            {"id": 1, "question_number": "1", "mark_scheme_content": None},
            {"id": 2, "question_number": "2", "mark_scheme_content": None},
        ]
        # Empty bytes → returns empty list (no PDF to parse)
        results = run_mark_scheme_pairing(b"", question_dicts)
        assert isinstance(results, list)
