"""
Unit tests for all domain enums defined in app/models/__init__.py

Tests validate:
  - All expected enum members are present
  - String values match the documented values in the spec
  - Enums are usable as str (StrEnum behaviour via (str, enum.Enum))
  - No accidental duplicates or missing members
"""

import pytest

from app.models import (
    AvailabilityStatus,
    DocumentType,
    EquationDisplayType,
    EquationFormat,
    ExamBoard,
    ExtractionStatus,
    GroupType,
    ImageType,
    InsightType,
    MarkSchemeStatus,
    PaperStatus,
    QualificationLevel,
    QuestionType,
    Region,
    ReviewStatus,
    Segment,
    Session,
    SpecVersion,
    Tier,
    UserRole,
)


# ---------------------------------------------------------------------------
# ExamBoard
# ---------------------------------------------------------------------------

class TestExamBoard:
    def test_all_members_present(self):
        expected = {"AQA", "OCR", "EDEXCEL", "WJEC", "CCEA", "CAIE"}
        actual = {e.value for e in ExamBoard}
        assert actual == expected

    def test_string_behaviour(self):
        assert ExamBoard.AQA == "AQA"
        assert ExamBoard.OCR == "OCR"

    def test_no_duplicates(self):
        values = [e.value for e in ExamBoard]
        assert len(values) == len(set(values))

    def test_count(self):
        assert len(ExamBoard) == 6


# ---------------------------------------------------------------------------
# QualificationLevel
# ---------------------------------------------------------------------------

class TestQualificationLevel:
    def test_all_members_present(self):
        expected = {"GCSE", "AS_LEVEL", "A_LEVEL", "IGCSE"}
        actual = {e.value for e in QualificationLevel}
        assert actual == expected

    def test_count(self):
        assert len(QualificationLevel) == 4


# ---------------------------------------------------------------------------
# DocumentType
# ---------------------------------------------------------------------------

class TestDocumentType:
    def test_all_members_present(self):
        expected = {
            "PastPaper", "MarkScheme", "ExaminerReport",
            "SpecimenPaper", "GradeBoundaries", "ReferenceSupplement",
        }
        actual = {e.value for e in DocumentType}
        assert actual == expected

    def test_count(self):
        assert len(DocumentType) == 6

    def test_past_paper_value(self):
        assert DocumentType.PAST_PAPER == "PastPaper"

    def test_mark_scheme_value(self):
        assert DocumentType.MARK_SCHEME == "MarkScheme"


# ---------------------------------------------------------------------------
# QuestionType
# ---------------------------------------------------------------------------

class TestQuestionType:
    def test_all_members_present(self):
        expected = {
            "MCQ", "Structured", "ExtendedWriting",
            "DiagramBased", "Calculation", "DataResponse",
        }
        actual = {e.value for e in QuestionType}
        assert actual == expected

    def test_count(self):
        assert len(QuestionType) == 6


# ---------------------------------------------------------------------------
# Tier
# ---------------------------------------------------------------------------

class TestTier:
    def test_all_members_present(self):
        expected = {"Foundation", "Higher", "Core", "Extended"}
        actual = {e.value for e in Tier}
        assert actual == expected

    def test_count(self):
        assert len(Tier) == 4


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

class TestSession:
    def test_all_members_present(self):
        expected = {"January", "MayJune", "OctoberNovember", "Specimen"}
        actual = {e.value for e in Session}
        assert actual == expected

    def test_count(self):
        assert len(Session) == 4


# ---------------------------------------------------------------------------
# AvailabilityStatus
# ---------------------------------------------------------------------------

class TestAvailabilityStatus:
    def test_all_members_present(self):
        expected = {"Available", "LoginRequired", "Unavailable", "Moved"}
        actual = {e.value for e in AvailabilityStatus}
        assert actual == expected

    def test_count(self):
        assert len(AvailabilityStatus) == 4


# ---------------------------------------------------------------------------
# ExtractionStatus
# ---------------------------------------------------------------------------

class TestExtractionStatus:
    def test_all_members_present(self):
        expected = {
            "Pending", "InProgress", "Completed",
            "Failed", "FlaggedForReview",
        }
        actual = {e.value for e in ExtractionStatus}
        assert actual == expected

    def test_count(self):
        assert len(ExtractionStatus) == 5


# ---------------------------------------------------------------------------
# Region
# ---------------------------------------------------------------------------

class TestRegion:
    def test_all_members_present(self):
        expected = {"England", "Wales", "NorthernIreland", "International"}
        actual = {e.value for e in Region}
        assert actual == expected

    def test_count(self):
        assert len(Region) == 4


# ---------------------------------------------------------------------------
# Segment
# ---------------------------------------------------------------------------

class TestSegment:
    def test_all_members_present(self):
        expected = {"Public", "Private"}
        actual = {e.value for e in Segment}
        assert actual == expected

    def test_count(self):
        assert len(Segment) == 2


# ---------------------------------------------------------------------------
# GroupType
# ---------------------------------------------------------------------------

class TestGroupType:
    def test_all_members_present(self):
        expected = {"MultiPart", "SharedStimulus"}
        actual = {e.value for e in GroupType}
        assert actual == expected

    def test_count(self):
        assert len(GroupType) == 2


# ---------------------------------------------------------------------------
# InsightType
# ---------------------------------------------------------------------------

class TestInsightType:
    def test_all_members_present(self):
        expected = {
            "CommonError", "Misconception", "ExaminerAdvice",
            "HighPerformance", "Other",
        }
        actual = {e.value for e in InsightType}
        assert actual == expected

    def test_count(self):
        assert len(InsightType) == 5


# ---------------------------------------------------------------------------
# ReviewStatus
# ---------------------------------------------------------------------------

class TestReviewStatus:
    def test_all_members_present(self):
        expected = {"PendingReview", "AdminApproved", "AdminRejected"}
        actual = {e.value for e in ReviewStatus}
        assert actual == expected

    def test_count(self):
        assert len(ReviewStatus) == 3


# ---------------------------------------------------------------------------
# PaperStatus
# ---------------------------------------------------------------------------

class TestPaperStatus:
    def test_all_members_present(self):
        expected = {"Draft", "Final", "Archived"}
        actual = {e.value for e in PaperStatus}
        assert actual == expected

    def test_count(self):
        assert len(PaperStatus) == 3


# ---------------------------------------------------------------------------
# SpecVersion
# ---------------------------------------------------------------------------

class TestSpecVersion:
    def test_all_members_present(self):
        expected = {"PreReform2017", "PostReform2017", "Current"}
        actual = {e.value for e in SpecVersion}
        assert actual == expected

    def test_count(self):
        assert len(SpecVersion) == 3


# ---------------------------------------------------------------------------
# MarkSchemeStatus
# ---------------------------------------------------------------------------

class TestMarkSchemeStatus:
    def test_all_members_present(self):
        expected = {"Paired", "NoPairFound", "PairingFailed"}
        actual = {e.value for e in MarkSchemeStatus}
        assert actual == expected

    def test_count(self):
        assert len(MarkSchemeStatus) == 3


# ---------------------------------------------------------------------------
# ImageType
# ---------------------------------------------------------------------------

class TestImageType:
    def test_all_members_present(self):
        expected = {
            "LineGraph", "BarChart", "PieChart", "ScatterPlot",
            "GeographicMap", "BiologicalDiagram", "CircuitDiagram",
            "GeometricFigure", "DataTableImage", "SourceDocument",
            "Photograph", "Other",
        }
        actual = {e.value for e in ImageType}
        assert actual == expected

    def test_count(self):
        assert len(ImageType) == 12


# ---------------------------------------------------------------------------
# EquationFormat
# ---------------------------------------------------------------------------

class TestEquationFormat:
    def test_all_members_present(self):
        expected = {"LaTeX", "MathML", "FallbackImage"}
        actual = {e.value for e in EquationFormat}
        assert actual == expected

    def test_count(self):
        assert len(EquationFormat) == 3

    def test_latex_value(self):
        assert EquationFormat.LATEX == "LaTeX"

    def test_fallback_image_value(self):
        assert EquationFormat.FALLBACK_IMAGE == "FallbackImage"


# ---------------------------------------------------------------------------
# EquationDisplayType
# ---------------------------------------------------------------------------

class TestEquationDisplayType:
    def test_all_members_present(self):
        expected = {"Inline", "Display"}
        actual = {e.value for e in EquationDisplayType}
        assert actual == expected

    def test_count(self):
        assert len(EquationDisplayType) == 2


# ---------------------------------------------------------------------------
# UserRole
# ---------------------------------------------------------------------------

class TestUserRole:
    def test_all_members_present(self):
        expected = {"Student", "Teacher", "ElevatedTeacher", "Administrator"}
        actual = {e.value for e in UserRole}
        assert actual == expected

    def test_count(self):
        assert len(UserRole) == 4

    def test_string_comparison(self):
        assert UserRole.ADMINISTRATOR == "Administrator"
        assert UserRole.STUDENT == "Student"

    def test_role_ordering_by_value(self):
        """Roles exist and are distinct."""
        roles = list(UserRole)
        assert len(roles) == 4
        assert UserRole.STUDENT != UserRole.ADMINISTRATOR


# ---------------------------------------------------------------------------
# Cross-enum: no enum class has duplicate values
# ---------------------------------------------------------------------------

ALL_ENUMS = [
    ExamBoard, QualificationLevel, DocumentType, QuestionType, Tier, Session,
    AvailabilityStatus, ExtractionStatus, Region, Segment, GroupType,
    InsightType, ReviewStatus, PaperStatus, SpecVersion, MarkSchemeStatus,
    ImageType, EquationFormat, EquationDisplayType, UserRole,
]


@pytest.mark.parametrize("enum_class", ALL_ENUMS, ids=lambda e: e.__name__)
def test_no_duplicate_values_within_enum(enum_class):
    values = [e.value for e in enum_class]
    assert len(values) == len(set(values)), (
        f"{enum_class.__name__} has duplicate values: {values}"
    )


@pytest.mark.parametrize("enum_class", ALL_ENUMS, ids=lambda e: e.__name__)
def test_all_values_are_strings(enum_class):
    for member in enum_class:
        assert isinstance(member.value, str), (
            f"{enum_class.__name__}.{member.name} value is not a string"
        )
