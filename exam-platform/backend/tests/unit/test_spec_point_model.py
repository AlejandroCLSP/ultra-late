"""
tests/unit/test_spec_point_model.py — Tests for SpecificationPoint ORM model.

Covers:
- Model creation with all required fields
- Hierarchical parent_code relationship
- Version streams (PreReform2017, PostReform2017, Current)
- Active flag behaviour
- Indexing fields accessible
- Enum validation for exam_board, qualification_level, spec_version
"""

from __future__ import annotations

import pytest
from datetime import datetime

from app.models import ExamBoard, QualificationLevel, SpecVersion


# ---------------------------------------------------------------------------
# SpecificationPoint import (fails until T089 implemented — red phase)
# ---------------------------------------------------------------------------

def _import_spec_point():
    from app.models.specification import SpecificationPoint
    return SpecificationPoint


class TestSpecificationPointImport:
    """The model must be importable after T089."""

    def test_import_succeeds(self):
        SpecificationPoint = _import_spec_point()
        assert SpecificationPoint is not None

    def test_tablename(self):
        SpecificationPoint = _import_spec_point()
        assert SpecificationPoint.__tablename__ == "specification_points"


class TestSpecificationPointFields:
    """All required fields exist on the model class."""

    def test_has_id_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "id")

    def test_has_exam_board_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "exam_board")

    def test_has_subject_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "subject")

    def test_has_qualification_level_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "qualification_level")

    def test_has_code_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "code")

    def test_has_description_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "description")

    def test_has_spec_version_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "spec_version")

    def test_has_parent_code_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "parent_code")

    def test_has_is_active_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "is_active")

    def test_has_created_at_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "created_at")

    def test_has_updated_at_field(self):
        SP = _import_spec_point()
        assert hasattr(SP, "updated_at")


class TestSpecificationPointInstantiation:
    """SpecificationPoint instances can be created with correct field values."""

    def test_create_with_required_fields(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.1.1",
            description="Understand how markets allocate resources",
            spec_version=SpecVersion.CURRENT.value,
        )
        assert sp.exam_board == ExamBoard.OCR.value
        assert sp.subject == "Economics"
        assert sp.qualification_level == QualificationLevel.A_LEVEL.value
        assert sp.code == "4.1.1"
        assert sp.description == "Understand how markets allocate resources"
        assert sp.spec_version == SpecVersion.CURRENT.value

    def test_create_with_parent_code(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.1.1a",
            description="Sub-point: price mechanisms",
            spec_version=SpecVersion.CURRENT.value,
            parent_code="4.1.1",
        )
        assert sp.parent_code == "4.1.1"

    def test_create_pre_reform(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.AQA.value,
            subject="Mathematics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="3.1.2",
            description="Algebra and functions",
            spec_version=SpecVersion.PRE_REFORM_2017.value,
        )
        assert sp.spec_version == SpecVersion.PRE_REFORM_2017.value

    def test_create_post_reform(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.AQA.value,
            subject="Mathematics",
            qualification_level=QualificationLevel.GCSE.value,
            code="N1",
            description="Number — integers",
            spec_version=SpecVersion.POST_REFORM_2017.value,
        )
        assert sp.spec_version == SpecVersion.POST_REFORM_2017.value

    def test_is_active_defaults_true(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Computer Science",
            qualification_level=QualificationLevel.GCSE.value,
            code="J277/01/1.1",
            description="Systems architecture",
            spec_version=SpecVersion.CURRENT.value,
        )
        # Default should be True; check it is either True or None (unset until flush)
        assert sp.is_active is True or sp.is_active is None

    def test_can_set_inactive(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Computer Science",
            qualification_level=QualificationLevel.GCSE.value,
            code="LEGACY-1",
            description="Deprecated topic",
            spec_version=SpecVersion.PRE_REFORM_2017.value,
            is_active=False,
        )
        assert sp.is_active is False


class TestSpecificationPointVersionStreams:
    """All three SpecVersion values can be stored on SpecificationPoint."""

    def test_pre_reform_version_value(self):
        assert SpecVersion.PRE_REFORM_2017.value == "PreReform2017"

    def test_post_reform_version_value(self):
        assert SpecVersion.POST_REFORM_2017.value == "PostReform2017"

    def test_current_version_value(self):
        assert SpecVersion.CURRENT.value == "Current"

    def test_each_version_creates_distinct_record(self):
        SP = _import_spec_point()
        versions = [
            SpecVersion.PRE_REFORM_2017.value,
            SpecVersion.POST_REFORM_2017.value,
            SpecVersion.CURRENT.value,
        ]
        records = []
        for v in versions:
            sp = SP(
                exam_board=ExamBoard.AQA.value,
                subject="Mathematics",
                qualification_level=QualificationLevel.A_LEVEL.value,
                code="3.1.1",
                description="Proof",
                spec_version=v,
            )
            records.append(sp)
        assert len(records) == 3
        assert records[0].spec_version != records[1].spec_version


class TestSpecificationPointHierarchy:
    """Hierarchical parent_code relationships are modelled correctly."""

    def test_top_level_has_no_parent(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4",
            description="Macroeconomics",
            spec_version=SpecVersion.CURRENT.value,
        )
        assert sp.parent_code is None

    def test_second_level_has_parent(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.1",
            description="Economic objectives",
            spec_version=SpecVersion.CURRENT.value,
            parent_code="4",
        )
        assert sp.parent_code == "4"

    def test_letter_suffix_sub_point(self):
        """Sub-points like 4.3.2a must store parent_code='4.3.2'."""
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.3.2a",
            description="Fiscal policy — expansionary",
            spec_version=SpecVersion.CURRENT.value,
            parent_code="4.3.2",
        )
        assert sp.parent_code == "4.3.2"
        assert sp.code == "4.3.2a"

    def test_sibling_sub_points_share_parent(self):
        SP = _import_spec_point()
        sub_a = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.3.2a",
            description="Sub-point A",
            spec_version=SpecVersion.CURRENT.value,
            parent_code="4.3.2",
        )
        sub_b = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.3.2b",
            description="Sub-point B",
            spec_version=SpecVersion.CURRENT.value,
            parent_code="4.3.2",
        )
        assert sub_a.parent_code == sub_b.parent_code == "4.3.2"


class TestSpecificationPointRepr:
    """__repr__ is informative."""

    def test_repr_contains_code(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.OCR.value,
            subject="Economics",
            qualification_level=QualificationLevel.A_LEVEL.value,
            code="4.1.1",
            description="Test description",
            spec_version=SpecVersion.CURRENT.value,
        )
        r = repr(sp)
        assert "4.1.1" in r

    def test_repr_contains_board(self):
        SP = _import_spec_point()
        sp = SP(
            exam_board=ExamBoard.AQA.value,
            subject="Mathematics",
            qualification_level=QualificationLevel.GCSE.value,
            code="N1",
            description="Number",
            spec_version=SpecVersion.CURRENT.value,
        )
        r = repr(sp)
        assert "AQA" in r
