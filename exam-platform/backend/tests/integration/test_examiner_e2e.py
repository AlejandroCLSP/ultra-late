"""
tests/integration/test_examiner_e2e.py — End-to-end integration tests for
examiner report processing pipeline.

Tests:
- Given a question paper and examiner report text, insights are extracted and
  linked to correct questions.
- Fallback path: unstructured report → ReferenceSupplement created with
  fallback_used=True.
- ExaminerInsight records created for structured reports.
- All insights enter PendingReview status.
- Pipeline integration function (run_examiner_report_processing) works correctly.

Run: pytest tests/integration/test_examiner_e2e.py
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import InsightType, ReviewStatus
from app.models.resource import Resource
from app.models.question import Question
from app.models.question_group import QuestionGroup  # noqa: F401
from app.models.reference_document import ReferenceDocument, FormulaLibraryEntry  # noqa: F401
from app.models.examiner_insight import ExaminerInsight
from app.models.specification import SpecificationPoint  # noqa: F401
from app.services.extraction.examiner_processor import ExaminerProcessor


# ---------------------------------------------------------------------------
# Sample examiner reports
# ---------------------------------------------------------------------------

STRUCTURED_REPORT = """
AQA Biology A-Level — Examiner Report
June 2023

Question 1
Most candidates correctly identified the process of photosynthesis. Common errors
included failure to specify the role of chlorophyll. Examiners were looking for
explicit mention of light energy conversion.

Question 2
A widespread misconception was that osmosis requires active transport. High
performing candidates distinguished between osmosis and facilitated diffusion.
Teachers should emphasise the passive nature of osmosis.

Question 3
The majority answered this well. Common error: confusing the light-dependent
and light-independent reactions. Best answers specified the locations of each.

Question 4
Advice to candidates: always include units for numerical answers. Many lost
marks by omitting mol dm-3. High performing candidates gave full worked solutions.
"""

UNSTRUCTURED_REPORT = """
This year's performance across all questions reflected a broad range of ability.
Candidates showed generally good recall of factual content but struggled with
application-based questions. There were widespread difficulties with mathematical
aspects of the examination. Teachers should continue to develop exam technique.
Written communication was generally satisfactory. Some candidates lost marks due
to incomplete labelling of diagrams. The use of technical vocabulary showed
improvement compared with previous series. Overall the standard was consistent
with expectations for this level.
"""


# ---------------------------------------------------------------------------
# DB fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///file:examiner_e2e?cache=shared&mode=memory&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def _seed_paper(db, num_questions: int = 4) -> tuple[Resource, Resource, list[Question]]:
    """Seed question paper resource and examiner report resource with questions."""
    paper = Resource(
        exam_board="AQA",
        document_type="PastPaper",
        source_url="https://aqa.org.uk/biology-paper.pdf",
    )
    report = Resource(
        exam_board="AQA",
        document_type="ExaminerReport",
        source_url="https://aqa.org.uk/biology-report.pdf",
    )
    db.add(paper)
    db.add(report)
    db.commit()
    db.refresh(paper)
    db.refresh(report)

    questions = []
    for i in range(1, num_questions + 1):
        q = Question(
            source_resource_id=paper.id,
            question_number=str(i),
            question_stem=f"Question {i} stem text",
        )
        db.add(q)
        questions.append(q)

    db.commit()
    for q in questions:
        db.refresh(q)

    return paper, report, questions


# ---------------------------------------------------------------------------
# Tests: Per-question extraction e2e
# ---------------------------------------------------------------------------

class TestExaminerReportE2E:
    """End-to-end tests for structured examiner report processing."""

    def test_process_report_returns_insights(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[{"id": i, "question_number": str(i)} for i in range(1, 5)],
        )
        assert outcome["fallback_used"] is False
        assert len(outcome["insights"]) >= 2

    def test_insights_linked_to_questions(self):
        processor = ExaminerProcessor()
        questions = [{"id": i, "question_number": str(i)} for i in range(1, 5)]
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=questions,
        )
        # At least some insights should have question_ids
        linked = [i for i in outcome["insights"] if i.question_id is not None]
        assert len(linked) >= 1

    def test_all_insights_pending_review(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[{"id": i, "question_number": str(i)} for i in range(1, 5)],
        )
        for insight in outcome["insights"]:
            assert insight.review_status == ReviewStatus.PENDING_REVIEW

    def test_common_error_insight_type_detected(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[{"id": i, "question_number": str(i)} for i in range(1, 5)],
        )
        types = {i.insight_type for i in outcome["insights"]}
        assert InsightType.COMMON_ERROR in types

    def test_misconception_insight_type_detected(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[{"id": i, "question_number": str(i)} for i in range(1, 5)],
        )
        types = {i.insight_type for i in outcome["insights"]}
        assert InsightType.MISCONCEPTION in types

    def test_persist_creates_db_records(self, db):
        paper, report_res, questions = _seed_paper(db)
        q_dicts = [{"id": q.id, "question_number": q.question_number} for q in questions]

        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=report_res.id,
            questions=q_dicts,
        )

        created = processor.persist_insights(outcome["insights"], db)
        assert created >= 1

        # Verify DB records exist
        db_insights = db.query(ExaminerInsight).all()
        assert len(db_insights) >= 1

    def test_persist_sets_pending_review_status_in_db(self, db):
        paper, report_res, questions = _seed_paper(db)
        q_dicts = [{"id": q.id, "question_number": q.question_number} for q in questions]

        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=report_res.id,
            questions=q_dicts,
        )
        processor.persist_insights(outcome["insights"], db)

        db_insights = db.query(ExaminerInsight).all()
        for insight in db_insights:
            assert insight.review_status == ReviewStatus.PENDING_REVIEW.value


# ---------------------------------------------------------------------------
# Tests: Fallback path
# ---------------------------------------------------------------------------

class TestExaminerFallbackE2E:
    """Tests for the unstructured-report fallback path."""

    def test_unstructured_triggers_fallback(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert outcome["fallback_used"] is True

    def test_fallback_no_per_question_insights(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert len(outcome["insights"]) == 0

    def test_fallback_full_text_stored(self):
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert outcome["full_text"] is not None
        assert len(outcome["full_text"]) > 100

    def test_fallback_creates_reference_document(self, db):
        paper, report_res, questions = _seed_paper(db)

        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=report_res.id,
            questions=[],
        )

        assert outcome["fallback_used"] is True

        ref_doc = processor.persist_fallback(
            resource_id=report_res.id,
            full_text=outcome["full_text"],
            db=db,
        )

        assert ref_doc is not None
        assert ref_doc.fallback_used is True
        assert ref_doc.full_text == outcome["full_text"]
        assert ref_doc.resource_id == report_res.id

    def test_fallback_reference_document_persisted_in_db(self, db):
        paper, report_res, _ = _seed_paper(db)

        processor = ExaminerProcessor()
        processor.persist_fallback(
            resource_id=report_res.id,
            full_text=UNSTRUCTURED_REPORT,
            db=db,
        )

        rd = (
            db.query(ReferenceDocument)
            .filter(ReferenceDocument.resource_id == report_res.id)
            .first()
        )
        assert rd is not None
        assert rd.fallback_used is True
        assert rd.document_subtype == "ExaminerReport"

    def test_fallback_idempotent(self, db):
        """Calling persist_fallback twice for same resource updates, not duplicates."""
        paper, report_res, _ = _seed_paper(db)

        processor = ExaminerProcessor()
        processor.persist_fallback(
            resource_id=report_res.id,
            full_text=UNSTRUCTURED_REPORT,
            db=db,
        )
        processor.persist_fallback(
            resource_id=report_res.id,
            full_text=UNSTRUCTURED_REPORT + " Updated.",
            db=db,
        )

        count = (
            db.query(ReferenceDocument)
            .filter(ReferenceDocument.resource_id == report_res.id)
            .count()
        )
        assert count == 1


# ---------------------------------------------------------------------------
# Tests: Pipeline integration
# ---------------------------------------------------------------------------

class TestExaminerPipelineIntegration:
    """Tests for the run_examiner_report_processing pipeline function."""

    def test_pipeline_function_exists(self):
        from app.services.extraction.pipeline import run_examiner_report_processing
        assert callable(run_examiner_report_processing)

    def test_pipeline_empty_bytes_returns_fallback(self):
        from app.services.extraction.pipeline import run_examiner_report_processing
        result = run_examiner_report_processing(
            report_pdf_bytes=b"",
            resource_id=1,
            question_dicts=[],
        )
        assert isinstance(result, dict)
        assert "fallback_used" in result
        assert "insights" in result
        assert "confidence" in result

    def test_pipeline_structured_text_via_process_report(self):
        """Process structured report text directly via ExaminerProcessor."""
        processor = ExaminerProcessor()
        outcome = processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=42,
            questions=[{"id": i, "question_number": str(i)} for i in range(1, 5)],
        )
        assert outcome["resource_id"] == 42
        assert outcome["fallback_used"] is False
        assert outcome["confidence"] >= 0.4
