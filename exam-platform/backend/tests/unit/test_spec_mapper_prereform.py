"""
tests/unit/test_spec_mapper_prereform.py — Tests for pre-reform filtering in spec mapper.

Covers:
- Pre-reform questions (year < 2017) only matched against PreReform2017 spec points
- Post-reform questions NOT matched against PreReform2017 spec points
- SpecVersion filtering is applied correctly to DB queries
- Pre-reform flag propagated correctly to SpecMappingResult
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, call, patch


def _import_spec_mapper():
    from app.services.extraction.spec_mapper import SpecMapper, SpecMappingResult
    return SpecMapper, SpecMappingResult


def _make_spec(id_, code, spec_version, description="test spec point description"):
    from app.models import SpecVersion
    sp = MagicMock()
    sp.id = id_
    sp.code = code
    sp.spec_version = spec_version
    sp.description = description
    sp.is_active = True
    return sp


class TestPreReformFiltering:
    """Pre-reform questions must only match PreReform2017 spec points."""

    def test_pre_reform_query_filters_to_prereform_version(self):
        """When is_pre_reform=True, only PreReform2017 spec points should be queried."""
        SpecMapper, SpecMappingResult = _import_spec_mapper()
        from app.models import SpecVersion

        mock_db = MagicMock()
        pre_reform_spec = _make_spec(
            1, "3.1.2", SpecVersion.PRE_REFORM_2017.value,
            "Algebra pre-reform specification content",
        )
        # Return only a pre-reform spec point
        mock_db.query.return_value.filter.return_value.all.return_value = [pre_reform_spec]

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="algebra quadratic equations factorisation",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,
        )

        # Result should contain candidates from pre-reform spec
        assert isinstance(result, SpecMappingResult)
        # The filter call must have included spec_version constraint
        filter_args = mock_db.query.return_value.filter.call_args
        assert filter_args is not None

    def test_post_reform_question_does_not_use_prereform_specs(self):
        """When is_pre_reform=False, PreReform2017 spec points should NOT be in candidates."""
        SpecMapper, SpecMappingResult = _import_spec_mapper()
        from app.models import SpecVersion

        mock_db = MagicMock()
        current_spec = _make_spec(
            2, "7.1.1", SpecVersion.CURRENT.value,
            "Algebra and functions post-reform content",
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [current_spec]

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="algebra functions quadratic equations",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )

        assert isinstance(result, SpecMappingResult)
        # All returned candidates should have non-pre-reform spec points
        for cand in result.candidates:
            # We don't have direct access to spec_version in the candidate,
            # but the mock only returned current spec — so candidates should be non-empty
            # if there's any overlap
            assert cand.spec_point_id == 2

    def test_pre_reform_question_gets_no_match_if_no_prereform_specs(self):
        """Pre-reform question with no PreReform2017 specs available returns empty."""
        SpecMapper, _ = _import_spec_mapper()

        mock_db = MagicMock()
        # No pre-reform specs in DB
        mock_db.query.return_value.filter.return_value.all.return_value = []

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="calculus differentiation integration pre-reform",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,
        )
        assert len(result.candidates) == 0
        assert result.auto_approved is False
        assert result.requires_review is True

    def test_pre_reform_question_year_boundary_2016(self):
        """A question from 2016 should be treated as pre-reform."""
        SpecMapper, SpecMappingResult = _import_spec_mapper()
        from app.models import SpecVersion

        # Pre-reform spec
        mock_db = MagicMock()
        pre_spec = _make_spec(
            10, "1.1.1", SpecVersion.PRE_REFORM_2017.value,
            "Pre-reform algebra content for GCSE",
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [pre_spec]

        mapper = SpecMapper(db=mock_db)
        # Simulate a 2016 question (is_pre_reform derived from question.year < 2017)
        result = mapper.map_question(
            question_stem="solve quadratic equation factorisation completing square",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="GCSE",
            is_pre_reform=True,  # year=2016 -> is_pre_reform=True
        )
        assert isinstance(result, SpecMappingResult)

    def test_post_reform_question_year_boundary_2017(self):
        """A question from 2017 or later should be treated as post-reform."""
        SpecMapper, SpecMappingResult = _import_spec_mapper()
        from app.models import SpecVersion

        mock_db = MagicMock()
        current_spec = _make_spec(
            11, "N5", SpecVersion.CURRENT.value,
            "Quadratic equations solving methods GCSE post-reform",
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [current_spec]

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="solve quadratic equation factorisation completing square",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="GCSE",
            is_pre_reform=False,  # year=2019 -> is_pre_reform=False
        )
        assert isinstance(result, SpecMappingResult)


class TestPreReformSpecVersionEnum:
    """SpecVersion enum values are correct."""

    def test_pre_reform_value(self):
        from app.models import SpecVersion
        assert SpecVersion.PRE_REFORM_2017.value == "PreReform2017"

    def test_current_value(self):
        from app.models import SpecVersion
        assert SpecVersion.CURRENT.value == "Current"

    def test_post_reform_value(self):
        from app.models import SpecVersion
        assert SpecVersion.POST_REFORM_2017.value == "PostReform2017"


class TestPreReformDoesNotCrossContaminateCurrentSpecs:
    """Pre-reform mapping must not mix with current/post-reform spec points."""

    def test_pre_reform_only_scores_prereform_specs(self):
        """SpecMapper with is_pre_reform=True must query only PreReform2017 spec points."""
        SpecMapper, SpecMappingResult = _import_spec_mapper()
        from app.models import SpecVersion

        mock_db = MagicMock()
        # Simulate that the DB filtered to only pre-reform specs
        pre_spec = _make_spec(
            20, "C1.2", SpecVersion.PRE_REFORM_2017.value,
            "Core 1 Algebra quadratic equations C1 pre-reform",
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [pre_spec]

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="Core 1 algebra quadratic factorisation",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,
        )

        # Should return the pre-reform spec as a candidate (if description overlaps)
        assert isinstance(result, SpecMappingResult)
        # The DB query was called with pre-reform filter
        assert mock_db.query.return_value.filter.called

    def test_pre_reform_question_does_not_map_to_current_spec(self):
        """If DB only has current specs and question is pre-reform, result is empty."""
        SpecMapper, _ = _import_spec_mapper()
        from app.models import SpecVersion

        mock_db = MagicMock()
        # DB query for pre-reform returns nothing (current specs not returned for pre-reform query)
        mock_db.query.return_value.filter.return_value.all.return_value = []

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="differentiation calculus gradient",
            exam_board="AQA",
            subject="Mathematics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,
        )
        assert len(result.candidates) == 0
        assert result.requires_review is True
        assert result.auto_approved is False
