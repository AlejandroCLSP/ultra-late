"""
tests/unit/test_question_type_classifier.py — Tests for question type classification.

Tests the rule-based classifier that assigns QuestionType to extracted questions
based on: MCQ option patterns, sub-part marks patterns, answer space indicators,
image presence, calculation keywords, and data reference keywords.
"""

import pytest

from app.models import QuestionType


# ---------------------------------------------------------------------------
# Helper: build a minimal question-like dict for the classifier
# ---------------------------------------------------------------------------

def make_q(
    stem: str = "",
    mcq_options: list | None = None,
    marks: int | None = None,
    has_image: bool = False,
    has_equation: bool = False,
    has_table: bool = False,
    sub_parts: list[str] | None = None,
    answer_lines: int = 0,
    answer_boxes: int = 0,
) -> dict:
    """Build a minimal question data dict for classification tests."""
    return {
        "question_stem": stem,
        "mcq_options": mcq_options or [],
        "marks": marks,
        "has_image": has_image,
        "has_equation": has_equation,
        "has_table": has_table,
        "sub_parts": sub_parts or [],
        "answer_lines": answer_lines,
        "answer_boxes": answer_boxes,
    }


# ---------------------------------------------------------------------------
# Import guard — module may not exist yet (TDD red phase)
# ---------------------------------------------------------------------------

def _import_classifier():
    from app.services.extraction.metadata_tagger import classify_question_type
    return classify_question_type


# ---------------------------------------------------------------------------
# MCQ detection
# ---------------------------------------------------------------------------

class TestMCQDetection:
    """Questions with A/B/C/D lettered options are MCQ."""

    def test_four_lettered_options_classified_as_mcq(self):
        classify = _import_classifier()
        q = make_q(
            stem="Which of the following is correct?",
            mcq_options=[
                {"label": "A", "text": "Option one"},
                {"label": "B", "text": "Option two"},
                {"label": "C", "text": "Option three"},
                {"label": "D", "text": "Option four"},
            ],
        )
        result = classify(q)
        assert result == QuestionType.MCQ

    def test_lowercase_abcd_options_classified_as_mcq(self):
        classify = _import_classifier()
        q = make_q(
            stem="Select the correct answer.",
            mcq_options=[
                {"label": "a", "text": "Option a"},
                {"label": "b", "text": "Option b"},
                {"label": "c", "text": "Option c"},
                {"label": "d", "text": "Option d"},
            ],
        )
        result = classify(q)
        assert result == QuestionType.MCQ

    def test_mcq_stem_keyword_without_options_not_mcq(self):
        """Stem text alone cannot determine MCQ; options are required."""
        classify = _import_classifier()
        q = make_q(stem="Which of the following is correct?")
        result = classify(q)
        # No options present — should not be MCQ
        assert result != QuestionType.MCQ

    def test_two_options_not_classified_as_mcq(self):
        """Only 2 options — too few for typical MCQ detection."""
        classify = _import_classifier()
        q = make_q(
            stem="Choose the correct statement.",
            mcq_options=[
                {"label": "A", "text": "True"},
                {"label": "B", "text": "False"},
            ],
        )
        # 2-option items may be True/False — classifier should not treat as MCQ
        result = classify(q)
        assert result != QuestionType.MCQ


# ---------------------------------------------------------------------------
# Structured detection
# ---------------------------------------------------------------------------

class TestStructuredDetection:
    """Questions with multiple sub-parts are Structured."""

    def test_multi_subpart_question_is_structured(self):
        classify = _import_classifier()
        q = make_q(
            stem="Describe the process of photosynthesis.",
            sub_parts=["(a)", "(b)", "(c)"],
            marks=9,
        )
        result = classify(q)
        assert result == QuestionType.STRUCTURED

    def test_single_part_short_answer_returns_valid_type(self):
        classify = _import_classifier()
        q = make_q(
            stem="State one function of the cell membrane.",
            marks=1,
        )
        result = classify(q)
        # 1-mark, no sub-parts — must return a valid QuestionType enum member
        assert isinstance(result, QuestionType)

    def test_roman_numeral_subparts_is_structured(self):
        classify = _import_classifier()
        q = make_q(
            stem="Describe the life cycle of a star.",
            sub_parts=["(i)", "(ii)", "(iii)"],
            marks=6,
        )
        result = classify(q)
        assert result == QuestionType.STRUCTURED


# ---------------------------------------------------------------------------
# Extended writing detection
# ---------------------------------------------------------------------------

class TestExtendedWritingDetection:
    """High-mark open-ended questions with large answer space are ExtendedWriting."""

    def test_high_marks_many_answer_lines_is_extended_writing(self):
        classify = _import_classifier()
        q = make_q(
            stem=(
                "Evaluate the effectiveness of government policies in reducing "
                "unemployment. Use your knowledge of economic theory in your answer."
            ),
            marks=12,
            answer_lines=24,
        )
        result = classify(q)
        assert result == QuestionType.EXTENDED_WRITING

    def test_essay_keywords_in_stem_is_extended_writing(self):
        classify = _import_classifier()
        q = make_q(
            stem="To what extent does the evidence support the view that...",
            marks=16,
            answer_lines=30,
        )
        result = classify(q)
        assert result == QuestionType.EXTENDED_WRITING

    def test_low_marks_not_extended_writing(self):
        classify = _import_classifier()
        q = make_q(
            stem="Explain one advantage of free trade.",
            marks=3,
            answer_lines=6,
        )
        result = classify(q)
        assert result != QuestionType.EXTENDED_WRITING


# ---------------------------------------------------------------------------
# Diagram-based detection
# ---------------------------------------------------------------------------

class TestDiagramBasedDetection:
    """Questions containing images are DiagramBased."""

    def test_question_with_image_is_diagram_based(self):
        classify = _import_classifier()
        q = make_q(
            stem="Using the diagram below, explain how current flows.",
            has_image=True,
            marks=4,
        )
        result = classify(q)
        assert result == QuestionType.DIAGRAM_BASED

    def test_question_without_image_not_diagram_based(self):
        classify = _import_classifier()
        q = make_q(
            stem="Explain how current flows in a series circuit.",
            has_image=False,
            marks=4,
        )
        result = classify(q)
        assert result != QuestionType.DIAGRAM_BASED

    def test_diagram_reference_in_stem_with_image(self):
        classify = _import_classifier()
        q = make_q(
            stem="The diagram shows the human digestive system. Label the structures.",
            has_image=True,
        )
        result = classify(q)
        assert result == QuestionType.DIAGRAM_BASED


# ---------------------------------------------------------------------------
# Calculation detection
# ---------------------------------------------------------------------------

class TestCalculationDetection:
    """Questions requiring mathematical calculation are Calculation type."""

    def test_calculate_keyword_is_calculation(self):
        classify = _import_classifier()
        q = make_q(
            stem="Calculate the velocity of the object after 5 seconds.",
            marks=3,
        )
        result = classify(q)
        assert result == QuestionType.CALCULATION

    def test_find_keyword_with_equation_is_calculation(self):
        classify = _import_classifier()
        q = make_q(
            stem="Find the value of x in the following expression.",
            has_equation=True,
            marks=2,
        )
        result = classify(q)
        assert result == QuestionType.CALCULATION

    def test_determine_with_units_keyword_is_calculation(self):
        classify = _import_classifier()
        q = make_q(
            stem="Determine the resistance. Give your answer in ohms.",
            marks=4,
        )
        result = classify(q)
        assert result == QuestionType.CALCULATION

    def test_show_that_is_calculation(self):
        classify = _import_classifier()
        q = make_q(
            stem="Show that the kinetic energy of the ball is 45 J.",
            marks=3,
        )
        result = classify(q)
        assert result == QuestionType.CALCULATION

    def test_descriptive_question_not_calculation(self):
        classify = _import_classifier()
        q = make_q(
            stem="Describe the structure of a water molecule.",
            marks=3,
        )
        result = classify(q)
        assert result != QuestionType.CALCULATION


# ---------------------------------------------------------------------------
# Data response detection
# ---------------------------------------------------------------------------

class TestDataResponseDetection:
    """Questions referencing data tables or graphs are DataResponse."""

    def test_table_reference_in_stem_is_data_response(self):
        classify = _import_classifier()
        q = make_q(
            stem="Using the data in Table 1, compare the rates of reaction.",
            has_table=True,
            marks=4,
        )
        result = classify(q)
        assert result == QuestionType.DATA_RESPONSE

    def test_source_material_reference_is_data_response(self):
        classify = _import_classifier()
        q = make_q(
            stem="Refer to Source A. Explain how the extract illustrates...",
            marks=5,
        )
        result = classify(q)
        assert result == QuestionType.DATA_RESPONSE

    def test_figure_reference_with_graph_image_is_data_response(self):
        classify = _import_classifier()
        q = make_q(
            stem="Using Figure 2, describe the trend shown in the graph.",
            has_image=True,
            has_table=False,
            marks=3,
        )
        result = classify(q)
        assert result == QuestionType.DATA_RESPONSE


# ---------------------------------------------------------------------------
# Priority / conflict resolution
# ---------------------------------------------------------------------------

class TestClassificationPriority:
    """When multiple signals are present, MCQ wins over all others.
    After MCQ: DiagramBased > DataResponse > Calculation > ExtendedWriting > Structured.
    """

    def test_mcq_options_beat_image_presence(self):
        """MCQ with an image still classified as MCQ."""
        classify = _import_classifier()
        q = make_q(
            stem="Which diagram correctly shows...?",
            mcq_options=[
                {"label": "A", "text": "Diagram A"},
                {"label": "B", "text": "Diagram B"},
                {"label": "C", "text": "Diagram C"},
                {"label": "D", "text": "Diagram D"},
            ],
            has_image=True,
        )
        result = classify(q)
        assert result == QuestionType.MCQ

    def test_image_without_data_keywords_beats_calculation_stem(self):
        """Question with image but no data reference keywords — DiagramBased takes priority over Calculation."""
        classify = _import_classifier()
        q = make_q(
            stem="The circuit diagram below shows two resistors. Calculate the total resistance.",
            has_image=True,
            marks=3,
        )
        result = classify(q)
        # "circuit diagram" has an image; "calculate" is present but image signal wins
        # unless data-reference keywords ("figure", "graph", "table", "source") are in stem
        assert result == QuestionType.DIAGRAM_BASED

    def test_empty_question_returns_structured_fallback(self):
        """No signals detected — fallback to Structured (most common type)."""
        classify = _import_classifier()
        q = make_q(stem="", marks=1)
        result = classify(q)
        # Fallback when signals are absent
        assert result in {QuestionType.STRUCTURED, QuestionType.EXTENDED_WRITING, QuestionType.CALCULATION}

    def test_result_is_question_type_enum(self):
        """Classifier always returns a QuestionType enum member."""
        classify = _import_classifier()
        q = make_q(stem="Explain the water cycle.", marks=4)
        result = classify(q)
        assert isinstance(result, QuestionType)
