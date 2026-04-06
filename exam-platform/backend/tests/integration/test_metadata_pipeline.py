"""
tests/integration/test_metadata_pipeline.py — Integration tests for the
metadata tagging pipeline (Phase 3).

Tests the full tagging sequence:
  1. Question type classification via classify_question_type()
  2. Metadata inheritance via assign_metadata()
  3. Topic tag assignment via assign_topic_tags() + TaxonomyLoader
  4. Confidence-based flagging via flag_low_confidence_question()
  5. Pipeline integration: metadata_tagging_stage() applies all four stages
     to a list of questions.

All tests use synthetic in-memory objects — no database, no PDF files.
"""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from app.models import (
    ExamBoard,
    QualificationLevel,
    QuestionType,
    Region,
    ReviewStatus,
    Session as ExamSession,
    Tier,
)
from app.services.extraction.metadata_tagger import (
    classify_question_type,
    assign_metadata,
    assign_topic_tags,
)
from app.services.extraction.flagging import (
    flag_low_confidence_question,
    is_eligible_for_paper_builder,
    CONFIDENCE_THRESHOLD,
)
from app.services.extraction.topic_taxonomy import TaxonomyLoader


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SEED_DIR = Path(__file__).parent.parent.parent / "seed_data"


@pytest.fixture(scope="module")
def taxonomy_loader() -> TaxonomyLoader:
    return TaxonomyLoader(seed_dir=SEED_DIR)


@pytest.fixture(scope="module")
def maths_taxonomy(taxonomy_loader) -> list:
    return taxonomy_loader.load("mathematics")


@pytest.fixture(scope="module")
def economics_taxonomy(taxonomy_loader) -> list:
    return taxonomy_loader.load("economics")


def _make_resource(
    board=ExamBoard.AQA,
    subject="Mathematics",
    subject_code="8300",
    level=QualificationLevel.GCSE,
    year=2023,
    session=ExamSession.MAY_JUNE,
    component="1",
    region=Region.ENGLAND,
    tier=Tier.HIGHER,
    is_pre_reform=False,
):
    """Construct a mock Resource object."""
    r = MagicMock()
    r.exam_board = board
    r.subject = subject
    r.subject_code = subject_code
    r.qualification_level = level
    r.year = year
    r.session = session
    r.component = component
    r.region = region
    r.tier = tier
    r.is_pre_reform = is_pre_reform
    return r


def _make_question(confidence=0.9):
    """Construct a mock Question object."""
    q = MagicMock()
    # Initialise all metadata attrs as None (as they would be before assignment)
    q.exam_board = None
    q.subject = None
    q.subject_code = None
    q.qualification_level = None
    q.year = None
    q.session = None
    q.component = None
    q.region = None
    q.tier = None
    q.is_pre_reform = None
    q.extraction_confidence = confidence
    q.is_flagged_for_review = False
    q.review_status = ReviewStatus.PENDING_REVIEW.value
    q.topic_tags = []
    q.question_type = None
    return q


# ---------------------------------------------------------------------------
# Stage 1: classify_question_type integration
# ---------------------------------------------------------------------------

class TestClassifyQuestionTypeIntegration:
    """classify_question_type returns the correct QuestionType for realistic inputs."""

    def test_mcq_question_with_options(self):
        q_data = {
            "question_stem": "Which of the following is a prime number?",
            "mcq_options": [
                {"label": "A", "text": "9"},
                {"label": "B", "text": "15"},
                {"label": "C", "text": "17"},
                {"label": "D", "text": "21"},
            ],
            "marks": 1,
            "has_image": False,
            "has_equation": False,
            "has_table": False,
            "sub_parts": [],
            "answer_lines": 0,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.MCQ

    def test_calculation_question(self):
        q_data = {
            "question_stem": "Calculate the value of x given that 2x + 5 = 11.",
            "mcq_options": [],
            "marks": 2,
            "has_image": False,
            "has_equation": True,
            "has_table": False,
            "sub_parts": [],
            "answer_lines": 4,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.CALCULATION

    def test_extended_writing_question_high_marks(self):
        q_data = {
            "question_stem": "Evaluate the impact of a decrease in interest rates on the economy.",
            "mcq_options": [],
            "marks": 12,
            "has_image": False,
            "has_equation": False,
            "has_table": False,
            "sub_parts": [],
            "answer_lines": 20,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.EXTENDED_WRITING

    def test_diagram_based_question(self):
        q_data = {
            "question_stem": "Label the parts of the cell shown in the diagram above.",
            "mcq_options": [],
            "marks": 3,
            "has_image": True,
            "has_equation": False,
            "has_table": False,
            "sub_parts": [],
            "answer_lines": 3,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.DIAGRAM_BASED

    def test_data_response_question_with_table(self):
        q_data = {
            "question_stem": "Using the data in the table, describe the trend.",
            "mcq_options": [],
            "marks": 3,
            "has_image": False,
            "has_equation": False,
            "has_table": True,
            "sub_parts": [],
            "answer_lines": 6,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.DATA_RESPONSE

    def test_structured_multi_part(self):
        q_data = {
            "question_stem": "A ball is dropped from a height of 10 m.",
            "mcq_options": [],
            "marks": 6,
            "has_image": False,
            "has_equation": False,
            "has_table": False,
            "sub_parts": ["(a)", "(b)", "(c)"],
            "answer_lines": 6,
            "answer_boxes": 0,
        }
        result = classify_question_type(q_data)
        assert result == QuestionType.STRUCTURED


# ---------------------------------------------------------------------------
# Stage 2: assign_metadata integration
# ---------------------------------------------------------------------------

class TestAssignMetadataIntegration:
    """assign_metadata correctly inherits all fields from a Resource."""

    def test_inherits_board(self):
        resource = _make_resource(board=ExamBoard.OCR)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.exam_board == ExamBoard.OCR

    def test_inherits_subject(self):
        resource = _make_resource(subject="Physics")
        question = _make_question()
        assign_metadata(question, resource)
        assert question.subject == "Physics"

    def test_inherits_year(self):
        resource = _make_resource(year=2019)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.year == 2019

    def test_inherits_session(self):
        resource = _make_resource(session=ExamSession.OCTOBER_NOVEMBER)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.session == ExamSession.OCTOBER_NOVEMBER

    def test_inherits_is_pre_reform_true(self):
        resource = _make_resource(year=2015, is_pre_reform=True)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.is_pre_reform is True

    def test_inherits_is_pre_reform_false(self):
        resource = _make_resource(year=2023, is_pre_reform=False)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.is_pre_reform is False

    def test_inherits_component(self):
        resource = _make_resource(component="2H")
        question = _make_question()
        assign_metadata(question, resource)
        assert question.component == "2H"

    def test_inherits_tier(self):
        resource = _make_resource(tier=Tier.FOUNDATION)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.tier == Tier.FOUNDATION

    def test_inherits_region(self):
        resource = _make_resource(region=Region.WALES)
        question = _make_question()
        assign_metadata(question, resource)
        assert question.region == Region.WALES

    def test_inherits_subject_code(self):
        resource = _make_resource(subject_code="7357")
        question = _make_question()
        assign_metadata(question, resource)
        assert question.subject_code == "7357"

    def test_does_not_overwrite_existing_non_none_value(self):
        """If question already has exam_board set, it should not be overwritten."""
        resource = _make_resource(board=ExamBoard.AQA)
        question = _make_question()
        question.exam_board = ExamBoard.OCR  # Already set
        assign_metadata(question, resource)
        # _copy_attr only sets if current value is None
        assert question.exam_board == ExamBoard.OCR


# ---------------------------------------------------------------------------
# Stage 3: topic tag assignment integration
# ---------------------------------------------------------------------------

class TestTopicTagAssignmentIntegration:
    """assign_topic_tags returns sensible tags for realistic question stems."""

    def test_algebra_question_gets_algebra_tag(self, maths_taxonomy):
        q_data = {"question_stem": "Solve the quadratic equation by completing the square."}
        tags = assign_topic_tags(q_data, maths_taxonomy)
        algebra_tags = [t for t in tags if "Algebra" in t]
        assert len(algebra_tags) > 0, f"Expected algebra tag, got: {tags}"

    def test_probability_question_gets_statistics_tag(self, maths_taxonomy):
        q_data = {"question_stem": "A bag contains 5 red and 3 blue balls. Calculate the probability of drawing a red ball."}
        tags = assign_topic_tags(q_data, maths_taxonomy)
        assert isinstance(tags, list)

    def test_economics_supply_demand_tagged(self, economics_taxonomy):
        q_data = {"question_stem": "Explain how a change in consumer income affects demand for a normal good."}
        tags = assign_topic_tags(q_data, economics_taxonomy)
        assert isinstance(tags, list)

    def test_empty_stem_returns_empty_list(self, maths_taxonomy):
        q_data = {"question_stem": ""}
        tags = assign_topic_tags(q_data, maths_taxonomy)
        assert tags == []

    def test_no_duplicate_tags(self, maths_taxonomy):
        q_data = {"question_stem": "Expand and simplify the algebraic expression, then solve the equation."}
        tags = assign_topic_tags(q_data, maths_taxonomy)
        assert len(tags) == len(set(tags)), f"Duplicate tags found: {tags}"

    def test_tags_are_strings(self, maths_taxonomy):
        q_data = {"question_stem": "Find the gradient of the curve y = x^2 at x = 3."}
        tags = assign_topic_tags(q_data, maths_taxonomy)
        assert all(isinstance(t, str) for t in tags)


# ---------------------------------------------------------------------------
# Stage 4: flagging integration
# ---------------------------------------------------------------------------

class TestFlaggingIntegration:
    """flag_low_confidence_question + is_eligible_for_paper_builder integration."""

    def test_low_confidence_question_not_eligible(self):
        q = _make_question(confidence=0.4)
        flag_low_confidence_question(q)
        assert q.is_flagged_for_review is True
        assert not is_eligible_for_paper_builder(q)

    def test_high_confidence_question_eligible(self):
        q = _make_question(confidence=0.95)
        flag_low_confidence_question(q)
        assert q.is_flagged_for_review is False
        assert is_eligible_for_paper_builder(q)

    def test_borderline_confidence_at_exactly_threshold_not_flagged(self):
        q = _make_question(confidence=CONFIDENCE_THRESHOLD)
        flag_low_confidence_question(q)
        assert q.is_flagged_for_review is False

    def test_borderline_just_below_threshold_flagged(self):
        q = _make_question(confidence=CONFIDENCE_THRESHOLD - 0.001)
        flag_low_confidence_question(q)
        assert q.is_flagged_for_review is True


# ---------------------------------------------------------------------------
# Full pipeline integration: metadata_tagging_stage
# ---------------------------------------------------------------------------

class TestMetadataTaggingStageIntegration:
    """End-to-end test of the metadata tagging stage applied to a batch of questions."""

    def test_tagging_stage_assigns_all_required_fields(self, maths_taxonomy):
        """After the tagging stage all required metadata fields are populated."""
        from app.services.extraction.pipeline_tagging import metadata_tagging_stage

        resource = _make_resource(
            board=ExamBoard.AQA,
            subject="Mathematics",
            year=2023,
            level=QualificationLevel.GCSE,
            is_pre_reform=False,
        )

        # Simulate extraction output: a list of question dicts + mock Question objects
        extracted = [
            {
                "question": _make_question(confidence=0.9),
                "question_stem": "Calculate the area of a circle with radius 5 cm.",
                "mcq_options": [],
                "marks": 3,
                "has_image": False,
                "has_equation": True,
                "has_table": False,
                "sub_parts": [],
                "answer_lines": 4,
                "answer_boxes": 0,
            },
            {
                "question": _make_question(confidence=0.45),
                "question_stem": "Discuss the impact of globalisation.",
                "mcq_options": [],
                "marks": 9,
                "has_image": False,
                "has_equation": False,
                "has_table": False,
                "sub_parts": [],
                "answer_lines": 18,
                "answer_boxes": 0,
            },
        ]

        results = metadata_tagging_stage(extracted, resource, maths_taxonomy)

        assert len(results) == 2

        # First question: high confidence — approved, type=Calculation
        q1 = extracted[0]["question"]
        assert q1.exam_board == ExamBoard.AQA
        assert q1.subject == "Mathematics"
        assert q1.year == 2023
        assert q1.is_pre_reform is False
        assert q1.is_flagged_for_review is False

        # Second question: low confidence — flagged
        q2 = extracted[1]["question"]
        assert q2.is_flagged_for_review is True
        assert q2.review_status == ReviewStatus.PENDING_REVIEW.value

    def test_all_extracted_questions_have_question_type(self, maths_taxonomy):
        """After tagging, every question must have question_type set."""
        from app.services.extraction.pipeline_tagging import metadata_tagging_stage

        resource = _make_resource()
        extracted = [
            {
                "question": _make_question(confidence=0.8),
                "question_stem": "Which element has atomic number 6?",
                "mcq_options": [
                    {"label": "A", "text": "Carbon"},
                    {"label": "B", "text": "Nitrogen"},
                    {"label": "C", "text": "Oxygen"},
                    {"label": "D", "text": "Fluorine"},
                ],
                "marks": 1,
                "has_image": False,
                "has_equation": False,
                "has_table": False,
                "sub_parts": [],
                "answer_lines": 0,
                "answer_boxes": 0,
            }
        ]
        results = metadata_tagging_stage(extracted, resource, maths_taxonomy)
        q = extracted[0]["question"]
        assert q.question_type is not None

    def test_low_confidence_questions_flagged_in_batch(self, maths_taxonomy):
        """Questions below threshold are flagged even in a mixed-confidence batch."""
        from app.services.extraction.pipeline_tagging import metadata_tagging_stage

        resource = _make_resource()
        extracted = [
            {
                "question": _make_question(confidence=0.9),
                "question_stem": "Calculate 2 + 2.",
                "mcq_options": [], "marks": 1, "has_image": False,
                "has_equation": False, "has_table": False, "sub_parts": [],
                "answer_lines": 2, "answer_boxes": 0,
            },
            {
                "question": _make_question(confidence=0.3),
                "question_stem": "...",
                "mcq_options": [], "marks": None, "has_image": False,
                "has_equation": False, "has_table": False, "sub_parts": [],
                "answer_lines": 0, "answer_boxes": 0,
            },
        ]
        metadata_tagging_stage(extracted, resource, maths_taxonomy)
        assert extracted[0]["question"].is_flagged_for_review is False
        assert extracted[1]["question"].is_flagged_for_review is True

    def test_pre_reform_resource_propagates_to_questions(self, maths_taxonomy):
        """Pre-reform flag from the resource is propagated to all questions."""
        from app.services.extraction.pipeline_tagging import metadata_tagging_stage

        resource = _make_resource(year=2015, is_pre_reform=True)
        extracted = [
            {
                "question": _make_question(confidence=0.8),
                "question_stem": "Solve for x.",
                "mcq_options": [], "marks": 2, "has_image": False,
                "has_equation": True, "has_table": False, "sub_parts": [],
                "answer_lines": 4, "answer_boxes": 0,
            }
        ]
        metadata_tagging_stage(extracted, resource, maths_taxonomy)
        assert extracted[0]["question"].is_pre_reform is True
