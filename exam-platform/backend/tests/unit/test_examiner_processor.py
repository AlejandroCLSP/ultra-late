"""
tests/unit/test_examiner_processor.py — Unit tests for examiner report processor.

Tests cover:
- Per-question commentary extraction
- InsightType classification (CommonError, Misconception, ExaminerAdvice,
  HighPerformance, Other)
- ExaminerInsight record creation linked to questions
- All insights enter PendingReview status
- Fallback: if per-question confidence < 0.4, store entire report as
  ReferenceSupplement with fallback_used=True
- Confidence scoring of structured vs unstructured reports
"""

from __future__ import annotations

import pytest

from app.models import InsightType, ReviewStatus


# ---------------------------------------------------------------------------
# Fixtures: synthetic examiner report text
# ---------------------------------------------------------------------------

STRUCTURED_REPORT = """
Examiner Report — AQA Biology A-Level

Question 1
Most candidates performed well on this question. Common errors included
forgetting to include units in their answer.

Question 2
Many candidates confused mitosis with meiosis. This is a common misconception
that appears frequently. Examiners were looking for explicit comparison.

Question 3
High performing candidates gave detailed mechanistic explanations of
enzyme inhibition. Weaker candidates described symptoms rather than mechanisms.

Question 4
The majority of candidates answered this correctly. Advice to teachers:
emphasise the importance of precise terminology in biochemistry.
"""

COMMON_ERROR_REPORT = """
Question 1
A common error was to confuse the terms 'correlation' and 'causation'.
Many students lost marks by failing to state the direction of the correlation.

Question 2
A frequent mistake was writing the formula without correct subscripts.
Examiners noted that many students confused H2O with HO2.
"""

MISCONCEPTION_REPORT = """
Question 3
Widespread misconception: students believed osmosis requires energy.
This misconception led to incorrect answers about ATP requirements.
"""

EXAMINER_ADVICE_REPORT = """
Question 5
Advice to future candidates: always state your assumptions explicitly.
Teachers should encourage students to practise multi-step calculations.
"""

HIGH_PERFORMANCE_REPORT = """
Question 6
High performing candidates were able to integrate multiple concepts.
The best answers showed sophisticated understanding of homeostasis.
"""

UNSTRUCTURED_REPORT = """
This report covers the performance of candidates in the June examination.
Overall, candidates performed at the expected level. There were areas of
strength particularly in recall of basic facts. However, analytical and
evaluative skills require development. Teachers should focus on exam technique
including reading questions carefully and time management. The quality of
written communication was generally adequate although some candidates produced
poorly structured responses. Further guidance will be provided in the
forthcoming professional development materials.
"""

MIXED_STRUCTURE_REPORT = """
Section A Commentary

Question 1
Common error: not balancing equations. Award 1 mark for correct reactants.

Question 2
Many candidates failed to identify the catalyst. Misconception about
reaction rates was evident.

General advice: teachers should emphasise experimental design skills.
"""


# ---------------------------------------------------------------------------
# Import helper
# ---------------------------------------------------------------------------

def _import_processor():
    from app.services.extraction.examiner_processor import (
        ExaminerProcessor,
        classify_insight_type,
        extract_question_commentary,
        compute_extraction_confidence,
        ExaminerInsightData,
    )
    return (
        ExaminerProcessor,
        classify_insight_type,
        extract_question_commentary,
        compute_extraction_confidence,
        ExaminerInsightData,
    )


# ---------------------------------------------------------------------------
# Tests: classify_insight_type
# ---------------------------------------------------------------------------

class TestClassifyInsightType:
    """Keyword-based insight type classification."""

    def test_common_error_keywords(self):
        _, classify, *_ = _import_processor()
        text = "A common error was to confuse the terms"
        assert classify(text) == InsightType.COMMON_ERROR

    def test_frequent_mistake(self):
        _, classify, *_ = _import_processor()
        text = "A frequent mistake among candidates was..."
        assert classify(text) == InsightType.COMMON_ERROR

    def test_misconception_keyword(self):
        _, classify, *_ = _import_processor()
        text = "Widespread misconception: students believed osmosis requires energy"
        assert classify(text) == InsightType.MISCONCEPTION

    def test_examiner_advice_keyword(self):
        _, classify, *_ = _import_processor()
        text = "Advice to future candidates: always state assumptions explicitly"
        assert classify(text) == InsightType.EXAMINER_ADVICE

    def test_teachers_should_keyword(self):
        _, classify, *_ = _import_processor()
        text = "Teachers should encourage students to practise multi-step calculations"
        assert classify(text) == InsightType.EXAMINER_ADVICE

    def test_high_performance_keyword(self):
        _, classify, *_ = _import_processor()
        text = "High performing candidates were able to integrate multiple concepts"
        assert classify(text) == InsightType.HIGH_PERFORMANCE

    def test_best_answers_keyword(self):
        _, classify, *_ = _import_processor()
        text = "The best answers showed sophisticated understanding of homeostasis"
        assert classify(text) == InsightType.HIGH_PERFORMANCE

    def test_fallback_to_other(self):
        _, classify, *_ = _import_processor()
        text = "Candidates generally performed at the expected level this year"
        assert classify(text) == InsightType.OTHER

    def test_empty_string(self):
        _, classify, *_ = _import_processor()
        assert classify("") == InsightType.OTHER

    def test_case_insensitive(self):
        _, classify, *_ = _import_processor()
        assert classify("COMMON ERROR found in many scripts") == InsightType.COMMON_ERROR


# ---------------------------------------------------------------------------
# Tests: extract_question_commentary
# ---------------------------------------------------------------------------

class TestExtractQuestionCommentary:
    """Per-question commentary extraction."""

    @pytest.fixture(autouse=True)
    def _import(self):
        _, _, self.extract, _, _ = _import_processor()

    def test_returns_dict(self):
        result = self.extract(STRUCTURED_REPORT)
        assert isinstance(result, dict)

    def test_structured_report_finds_questions(self):
        result = self.extract(STRUCTURED_REPORT)
        assert len(result) >= 3

    def test_question_keys_are_strings(self):
        result = self.extract(STRUCTURED_REPORT)
        for key in result:
            assert isinstance(key, str)

    def test_commentary_not_empty(self):
        result = self.extract(STRUCTURED_REPORT)
        for key, text in result.items():
            assert text.strip(), f"Commentary for {key!r} is empty"

    def test_unstructured_report_low_question_count(self):
        """Unstructured free-text report yields 0 or very few question sections."""
        result = self.extract(UNSTRUCTURED_REPORT)
        assert len(result) <= 1

    def test_common_error_text_preserved(self):
        result = self.extract(COMMON_ERROR_REPORT)
        # Q1 should contain 'correlation' text
        if "1" in result:
            assert "correlation" in result["1"].lower() or "error" in result["1"].lower()

    def test_mixed_structure_partial_extraction(self):
        result = self.extract(MIXED_STRUCTURE_REPORT)
        # Should find at least Q1 and Q2
        assert "1" in result or "2" in result


# ---------------------------------------------------------------------------
# Tests: compute_extraction_confidence
# ---------------------------------------------------------------------------

class TestComputeExtractionConfidence:
    """Confidence scoring for per-question extraction quality."""

    @pytest.fixture(autouse=True)
    def _import(self):
        _, _, extract, self.compute, _ = _import_processor()
        self.extract = extract

    def test_structured_report_high_confidence(self):
        commentary = self.extract(STRUCTURED_REPORT)
        conf = self.compute(STRUCTURED_REPORT, commentary)
        assert conf >= 0.4, f"Expected confidence >= 0.4, got {conf}"

    def test_unstructured_report_low_confidence(self):
        commentary = self.extract(UNSTRUCTURED_REPORT)
        conf = self.compute(UNSTRUCTURED_REPORT, commentary)
        assert conf < 0.4, f"Expected confidence < 0.4 for unstructured, got {conf}"

    def test_confidence_between_0_and_1(self):
        for text in [STRUCTURED_REPORT, UNSTRUCTURED_REPORT, MIXED_STRUCTURE_REPORT, ""]:
            commentary = self.extract(text)
            conf = self.compute(text, commentary)
            assert 0.0 <= conf <= 1.0

    def test_empty_text_zero_confidence(self):
        conf = self.compute("", {})
        assert conf == 0.0


# ---------------------------------------------------------------------------
# Tests: ExaminerInsightData dataclass
# ---------------------------------------------------------------------------

class TestExaminerInsightData:
    """ExaminerInsightData structure tests."""

    def test_instantiation(self):
        _, _, _, _, ExaminerInsightData = _import_processor()
        data = ExaminerInsightData(
            question_number="1",
            insight_text="A common error was...",
            insight_type=InsightType.COMMON_ERROR,
        )
        assert data.question_number == "1"
        assert data.insight_type == InsightType.COMMON_ERROR

    def test_review_status_defaults_to_pending(self):
        _, _, _, _, ExaminerInsightData = _import_processor()
        data = ExaminerInsightData(
            question_number="2",
            insight_text="Some text",
            insight_type=InsightType.OTHER,
        )
        assert data.review_status == ReviewStatus.PENDING_REVIEW

    def test_question_id_defaults_to_none(self):
        _, _, _, _, ExaminerInsightData = _import_processor()
        data = ExaminerInsightData(
            question_number="1",
            insight_text="text",
            insight_type=InsightType.MISCONCEPTION,
        )
        assert data.question_id is None


# ---------------------------------------------------------------------------
# Tests: ExaminerProcessor class
# ---------------------------------------------------------------------------

class TestExaminerProcessor:
    """End-to-end examiner processor tests."""

    @pytest.fixture(autouse=True)
    def _import(self):
        ExaminerProcessor, *_ = _import_processor()
        self.processor = ExaminerProcessor()

    def test_instantiation(self):
        assert self.processor is not None

    def test_process_returns_insight_list(self):
        results = self.processor.process_text(STRUCTURED_REPORT, questions=[])
        assert isinstance(results, list)

    def test_structured_report_produces_insights(self):
        results = self.processor.process_text(STRUCTURED_REPORT, questions=[])
        assert len(results) >= 2

    def test_all_insights_pending_review(self):
        results = self.processor.process_text(STRUCTURED_REPORT, questions=[])
        for r in results:
            assert r.review_status == ReviewStatus.PENDING_REVIEW

    def test_insight_types_assigned(self):
        results = self.processor.process_text(STRUCTURED_REPORT, questions=[])
        types = {r.insight_type for r in results}
        assert len(types) >= 1
        # All types should be valid InsightType values
        valid = set(InsightType)
        for t in types:
            assert t in valid

    def test_insight_text_not_empty(self):
        results = self.processor.process_text(STRUCTURED_REPORT, questions=[])
        for r in results:
            assert r.insight_text.strip()

    def test_questions_linked_by_number(self):
        """When question dicts provided, insights are linked to matching question IDs."""
        questions = [
            {"id": 10, "question_number": "1"},
            {"id": 20, "question_number": "2"},
            {"id": 30, "question_number": "3"},
        ]
        results = self.processor.process_text(STRUCTURED_REPORT, questions=questions)
        linked = [r for r in results if r.question_id is not None]
        assert len(linked) >= 1

    def test_common_error_classification_in_report(self):
        results = self.processor.process_text(COMMON_ERROR_REPORT, questions=[])
        types = {r.insight_type for r in results}
        assert InsightType.COMMON_ERROR in types

    def test_misconception_classification(self):
        results = self.processor.process_text(MISCONCEPTION_REPORT, questions=[])
        types = {r.insight_type for r in results}
        assert InsightType.MISCONCEPTION in types

    def test_high_performance_classification(self):
        results = self.processor.process_text(HIGH_PERFORMANCE_REPORT, questions=[])
        types = {r.insight_type for r in results}
        assert InsightType.HIGH_PERFORMANCE in types


# ---------------------------------------------------------------------------
# Tests: Fallback behaviour
# ---------------------------------------------------------------------------

class TestExaminerProcessorFallback:
    """Fallback: unstructured reports trigger ReferenceSupplement storage."""

    @pytest.fixture(autouse=True)
    def _import(self):
        ExaminerProcessor, *_ = _import_processor()
        self.processor = ExaminerProcessor()

    def test_fallback_used_flag_false_for_structured(self):
        outcome = self.processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert outcome["fallback_used"] is False

    def test_fallback_used_flag_true_for_unstructured(self):
        outcome = self.processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert outcome["fallback_used"] is True

    def test_fallback_stores_full_text(self):
        outcome = self.processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        if outcome["fallback_used"]:
            assert "full_text" in outcome
            assert len(outcome["full_text"]) > 10

    def test_structured_report_extracts_insights(self):
        outcome = self.processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert len(outcome["insights"]) >= 2

    def test_unstructured_report_no_per_question_insights(self):
        outcome = self.processor.process_report(
            text=UNSTRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        if outcome["fallback_used"]:
            assert len(outcome["insights"]) == 0

    def test_confidence_score_in_outcome(self):
        outcome = self.processor.process_report(
            text=STRUCTURED_REPORT,
            resource_id=1,
            questions=[],
        )
        assert "confidence" in outcome
        assert 0.0 <= outcome["confidence"] <= 1.0

    def test_fallback_threshold_is_0_4(self):
        """Verify that the threshold attribute is set to 0.4 per specification."""
        ExaminerProcessor, *_ = _import_processor()
        p = ExaminerProcessor()
        assert hasattr(p, "fallback_threshold")
        assert p.fallback_threshold == 0.4
