"""
tests/unit/test_metadata_assignment.py — Tests for metadata inheritance from Resource.

Verifies that assign_metadata() correctly copies structured metadata from a parent
Resource object onto a Question object, including board, subject, year, session,
component, tier, region, is_pre_reform, and subject_code.
"""

import pytest


# ---------------------------------------------------------------------------
# Minimal stub objects for testing without DB
# ---------------------------------------------------------------------------

class _Resource:
    """Minimal Resource-like object for testing."""
    def __init__(self, **kwargs):
        self.exam_board = kwargs.get("exam_board", "AQA")
        self.subject = kwargs.get("subject", "Mathematics")
        self.subject_code = kwargs.get("subject_code", "7357")
        self.qualification_level = kwargs.get("qualification_level", "A_LEVEL")
        self.year = kwargs.get("year", 2023)
        self.session = kwargs.get("session", "MayJune")
        self.component = kwargs.get("component", "Paper 1")
        self.region = kwargs.get("region", "England")
        self.is_pre_reform = kwargs.get("is_pre_reform", False)
        self.tier = kwargs.get("tier", None)


class _Question:
    """Minimal Question-like object for testing."""
    def __init__(self, **kwargs):
        self.exam_board = kwargs.get("exam_board", None)
        self.subject = kwargs.get("subject", None)
        self.subject_code = kwargs.get("subject_code", None)
        self.qualification_level = kwargs.get("qualification_level", None)
        self.year = kwargs.get("year", None)
        self.session = kwargs.get("session", None)
        self.component = kwargs.get("component", None)
        self.region = kwargs.get("region", None)
        self.is_pre_reform = kwargs.get("is_pre_reform", None)
        self.tier = kwargs.get("tier", None)
        self.question_number = kwargs.get("question_number", None)
        self.marks = kwargs.get("marks", None)


# ---------------------------------------------------------------------------
# Import helper
# ---------------------------------------------------------------------------

def _import_assign():
    from app.services.extraction.metadata_tagger import assign_metadata
    return assign_metadata


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestMetadataInheritance:
    """assign_metadata copies all required fields from Resource to Question."""

    def test_board_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(exam_board="OCR")
        assign(q, r)
        assert q.exam_board == "OCR"

    def test_subject_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(subject="Computer Science")
        assign(q, r)
        assert q.subject == "Computer Science"

    def test_subject_code_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(subject_code="H446")
        assign(q, r)
        assert q.subject_code == "H446"

    def test_qualification_level_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(qualification_level="GCSE")
        assign(q, r)
        assert q.qualification_level == "GCSE"

    def test_year_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(year=2021)
        assign(q, r)
        assert q.year == 2021

    def test_session_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(session="OctoberNovember")
        assign(q, r)
        assert q.session == "OctoberNovember"

    def test_component_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(component="Paper 2: Pure Mathematics 2")
        assign(q, r)
        assert q.component == "Paper 2: Pure Mathematics 2"

    def test_region_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(region="Wales")
        assign(q, r)
        assert q.region == "Wales"

    def test_is_pre_reform_inherited_true(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(is_pre_reform=True)
        assign(q, r)
        assert q.is_pre_reform is True

    def test_is_pre_reform_inherited_false(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(is_pre_reform=False)
        assign(q, r)
        assert q.is_pre_reform is False

    def test_tier_inherited(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(tier="Foundation")
        assign(q, r)
        assert q.tier == "Foundation"

    def test_all_fields_inherited_together(self):
        """All metadata fields are set in a single call."""
        assign = _import_assign()
        q = _Question()
        r = _Resource(
            exam_board="AQA",
            subject="Physics",
            subject_code="7408",
            qualification_level="A_LEVEL",
            year=2022,
            session="MayJune",
            component="Paper 1",
            region="England",
            is_pre_reform=False,
            tier=None,
        )
        assign(q, r)
        assert q.exam_board == "AQA"
        assert q.subject == "Physics"
        assert q.subject_code == "7408"
        assert q.qualification_level == "A_LEVEL"
        assert q.year == 2022
        assert q.session == "MayJune"
        assert q.component == "Paper 1"
        assert q.region == "England"
        assert q.is_pre_reform is False


class TestMetadataPreservation:
    """Existing question metadata is not overwritten if already set."""

    def test_existing_exam_board_not_overwritten(self):
        """If question already has board set, do not replace it."""
        assign = _import_assign()
        q = _Question(exam_board="AQA")
        r = _Resource(exam_board="OCR")
        assign(q, r)
        # Pre-existing value on question should be preserved
        assert q.exam_board == "AQA"

    def test_none_resource_fields_not_copied(self):
        """None values on resource are not copied onto the question."""
        assign = _import_assign()
        q = _Question()
        r = _Resource()
        r.subject_code = None  # Override to None
        assign(q, r)
        assert q.subject_code is None  # Should remain None, not overwrite with None


class TestPreReformFlag:
    """Pre-reform flag is correctly inherited for old papers."""

    def test_pre_reform_question_flag_from_pre_2017_resource(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(year=2015, is_pre_reform=True)
        assign(q, r)
        assert q.is_pre_reform is True
        assert q.year == 2015

    def test_post_reform_question_flag_from_2017_plus_resource(self):
        assign = _import_assign()
        q = _Question()
        r = _Resource(year=2019, is_pre_reform=False)
        assign(q, r)
        assert q.is_pre_reform is False
        assert q.year == 2019
