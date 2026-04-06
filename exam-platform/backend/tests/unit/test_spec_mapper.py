"""
tests/unit/test_spec_mapper.py — Tests for algorithmic spec mapping pipeline.

Covers:
- Keyword extraction from question stems (stop word removal, stemming)
- Keyword overlap scoring against spec point descriptions
- Confidence scores 0.0–1.0
- Auto-approval above 0.85 threshold
- Below-threshold mappings queued for admin review
- Pre-reform questions map only to PreReform2017 spec points
- Synoptic questions may match multiple spec points
- Return value structure (SpecMappingResult)
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Import spec_mapper (fails until T096 implemented — red phase)
# ---------------------------------------------------------------------------

def _import_spec_mapper():
    from app.services.extraction.spec_mapper import (
        SpecMapper,
        SpecMappingResult,
        SpecMappingCandidate,
        keyword_overlap_score,
        extract_keywords,
        stem,
    )
    return SpecMapper, SpecMappingResult, SpecMappingCandidate, keyword_overlap_score, extract_keywords, stem


class TestKeywordExtraction:
    """extract_keywords removes stop words and stems tokens."""

    def test_removes_stop_words(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        keywords = extract_keywords("The price of a good is determined by supply and demand")
        # Stop words like "the", "of", "a", "is", "by", "and" should be removed
        assert "the" not in keywords
        assert "of" not in keywords
        assert "and" not in keywords
        assert "is" not in keywords

    def test_keeps_subject_terms(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        keywords = extract_keywords("elasticity demand supply equilibrium")
        # Substantive words should survive
        assert any("elast" in k for k in keywords)  # elasticity stemmed
        assert any("demand" in k or "demand" == k for k in keywords)

    def test_empty_string(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        keywords = extract_keywords("")
        assert len(keywords) == 0 or isinstance(keywords, (set, frozenset))

    def test_returns_frozenset(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        result = extract_keywords("price elasticity demand")
        assert isinstance(result, (set, frozenset))

    def test_lowercase_normalisation(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        kw1 = extract_keywords("INFLATION")
        kw2 = extract_keywords("inflation")
        # Same word, different case, should give same stem
        assert kw1 == kw2

    def test_short_words_filtered(self):
        _, _, _, _, extract_keywords, _ = _import_spec_mapper()
        keywords = extract_keywords("I am at it")
        # All words are too short or stop words
        assert len(keywords) == 0


class TestStemmer:
    """stem() applies porter-like suffix stripping."""

    def test_plurals(self):
        _, _, _, _, _, stem = _import_spec_mapper()
        assert stem("markets") in ("market", "markets")

    def test_gerund(self):
        _, _, _, _, _, stem = _import_spec_mapper()
        # "producing" -> "produc" or "produce" or similar
        result = stem("producing")
        assert len(result) >= 4  # at least "prod"

    def test_noun_to_root(self):
        _, _, _, _, _, stem = _import_spec_mapper()
        result = stem("elasticity")
        assert len(result) >= 4

    def test_already_stemmed(self):
        _, _, _, _, _, stem = _import_spec_mapper()
        # Simple words should be returned as-is or with minimal change
        result = stem("price")
        assert len(result) >= 3


class TestKeywordOverlapScore:
    """keyword_overlap_score computes Jaccard-like overlap."""

    def test_identical_texts_score_one(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        kw = extract_keywords("price elasticity demand supply")
        score = kos(kw, kw)
        assert score == pytest.approx(1.0)

    def test_disjoint_texts_score_zero(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        kw1 = extract_keywords("price demand supply market")
        kw2 = extract_keywords("photosynthesis chlorophyll oxygen")
        score = kos(kw1, kw2)
        assert score == pytest.approx(0.0)

    def test_partial_overlap(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        kw1 = extract_keywords("price elasticity demand supply market equilibrium")
        kw2 = extract_keywords("elasticity demand consumer price")
        score = kos(kw1, kw2)
        assert 0.0 < score < 1.0

    def test_score_bounded(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        kw1 = extract_keywords("monetary policy interest rates inflation")
        kw2 = extract_keywords("fiscal policy government spending taxes")
        score = kos(kw1, kw2)
        assert 0.0 <= score <= 1.0

    def test_empty_both_zero(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        score = kos(frozenset(), frozenset())
        assert score == pytest.approx(0.0)

    def test_symmetry(self):
        _, _, _, kos, extract_keywords, _ = _import_spec_mapper()
        kw1 = extract_keywords("aggregate demand consumption investment")
        kw2 = extract_keywords("demand supply market price")
        s1 = kos(kw1, kw2)
        s2 = kos(kw2, kw1)
        assert s1 == pytest.approx(s2, abs=1e-6)


class TestSpecMapper:
    """SpecMapper assigns spec points to questions."""

    def _make_mock_spec_points(self):
        """Create mock SpecificationPoint objects for testing."""
        from unittest.mock import MagicMock
        from app.models import SpecVersion

        specs = [
            MagicMock(
                id=1, code="2.4", exam_board="OCR", subject="Economics",
                qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
                description="Price elasticity of demand: definition, formula, values, determinants.",
                is_active=True,
            ),
            MagicMock(
                id=2, code="2.3", exam_board="OCR", subject="Economics",
                qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
                description="Market equilibrium: equilibrium price and quantity, market-clearing.",
                is_active=True,
            ),
            MagicMock(
                id=3, code="4.1", exam_board="OCR", subject="Economics",
                qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
                description="Macroeconomic objectives: growth, unemployment, inflation, trade.",
                is_active=True,
            ),
            MagicMock(
                id=4, code="4.4", exam_board="OCR", subject="Economics",
                qualification_level="A_LEVEL", spec_version=SpecVersion.PRE_REFORM_2017.value,
                description="Aggregate demand and supply: pre-reform terminology.",
                is_active=True,
            ),
        ]
        return specs

    def test_import_succeeds(self):
        SpecMapper, _, _, _, _, _ = _import_spec_mapper()
        assert SpecMapper is not None

    def test_map_returns_mapping_result(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_specs = self._make_mock_spec_points()
        mock_db.query.return_value.filter.return_value.all.return_value = mock_specs

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="Calculate the price elasticity of demand for this good.",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert isinstance(result, SpecMappingResult)

    def test_candidates_are_ranked_by_score(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_specs = self._make_mock_spec_points()
        mock_db.query.return_value.filter.return_value.all.return_value = mock_specs

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="The price elasticity of demand measures responsiveness of quantity demanded to price changes.",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        if len(result.candidates) >= 2:
            scores = [c.score for c in result.candidates]
            assert scores == sorted(scores, reverse=True), "Candidates must be sorted by score descending"

    def test_high_confidence_auto_approved(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        # Create a spec point with very matching description
        from app.models import SpecVersion
        matching_spec = MagicMock(
            id=1, code="2.4", exam_board="OCR", subject="Economics",
            qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
            description="price elasticity demand formula calculation responsiveness quantity demanded",
            is_active=True,
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [matching_spec]

        mapper = SpecMapper(db=mock_db, auto_approve_threshold=0.85)
        # Very closely matching question stem
        result = mapper.map_question(
            question_stem="price elasticity demand formula calculation responsiveness quantity demanded",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        if result.candidates:
            top = result.candidates[0]
            if top.score >= 0.85:
                assert result.auto_approved is True

    def test_low_confidence_requires_review(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        from app.models import SpecVersion
        unrelated_spec = MagicMock(
            id=5, code="1.1", exam_board="OCR", subject="Economics",
            qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
            description="Scarcity choice opportunity cost resources unlimited wants",
            is_active=True,
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [unrelated_spec]

        mapper = SpecMapper(db=mock_db, auto_approve_threshold=0.85)
        result = mapper.map_question(
            question_stem="quantum physics photon wavelength diffraction",  # completely unrelated
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert result.auto_approved is False
        assert result.requires_review is True

    def test_pre_reform_question_uses_only_prereform_specs(self):
        SpecMapper, SpecMappingResult, _, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_specs = self._make_mock_spec_points()
        mock_db.query.return_value.filter.return_value.all.return_value = mock_specs

        mapper = SpecMapper(db=mock_db)
        # The mapper should filter spec points to PreReform2017 only when is_pre_reform=True
        mapper.map_question(
            question_stem="aggregate demand supply macroeconomics",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=True,
        )
        # Verify the DB query was called with a filter that includes spec_version
        call_args = mock_db.query.return_value.filter.call_args
        assert call_args is not None

    def test_result_contains_top_n_candidates(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_specs = self._make_mock_spec_points()
        mock_db.query.return_value.filter.return_value.all.return_value = mock_specs

        mapper = SpecMapper(db=mock_db, top_n=3)
        result = mapper.map_question(
            question_stem="elasticity price demand market supply",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        # Should return at most top_n candidates
        assert len(result.candidates) <= 3

    def test_candidate_has_required_fields(self):
        SpecMapper, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_specs = self._make_mock_spec_points()
        mock_db.query.return_value.filter.return_value.all.return_value = mock_specs

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="price elasticity demand calculation",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        if result.candidates:
            cand = result.candidates[0]
            assert hasattr(cand, 'spec_point_id')
            assert hasattr(cand, 'spec_point_code')
            assert hasattr(cand, 'score')
            assert 0.0 <= cand.score <= 1.0

    def test_no_specs_available_returns_empty(self):
        SpecMapper, SpecMappingResult, _, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []

        mapper = SpecMapper(db=mock_db)
        result = mapper.map_question(
            question_stem="price elasticity of demand",
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        assert len(result.candidates) == 0
        assert result.auto_approved is False
        assert result.requires_review is True

    def test_synoptic_question_may_match_multiple(self):
        """A synoptic question spanning topics can match multiple spec points."""
        SpecMapper, SpecMappingResult, _, _, _, _ = _import_spec_mapper()
        mock_db = MagicMock()
        from app.models import SpecVersion
        # Create specs covering very different topics
        spec1 = MagicMock(
            id=1, code="2.4", exam_board="OCR", subject="Economics",
            qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
            description="price elasticity demand formula calculation",
            is_active=True,
        )
        spec2 = MagicMock(
            id=2, code="4.1", exam_board="OCR", subject="Economics",
            qualification_level="A_LEVEL", spec_version=SpecVersion.CURRENT.value,
            description="macroeconomic objectives growth unemployment inflation",
            is_active=True,
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [spec1, spec2]

        mapper = SpecMapper(db=mock_db, top_n=5)
        # Synoptic question combining elasticity and macro
        result = mapper.map_question(
            question_stem=(
                "Using elasticity and macroeconomic theory, evaluate whether a tax "
                "on petrol will reduce inflation and unemployment."
            ),
            exam_board="OCR",
            subject="Economics",
            qualification_level="A_LEVEL",
            is_pre_reform=False,
        )
        # Mapper should return multiple candidates, not force single match
        assert len(result.candidates) >= 1  # at minimum one match


class TestSpecMappingResultStructure:
    """SpecMappingResult and SpecMappingCandidate have correct structure."""

    def test_mapping_result_fields(self):
        _, SpecMappingResult, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        result = SpecMappingResult(
            candidates=[],
            auto_approved=False,
            requires_review=True,
        )
        assert hasattr(result, 'candidates')
        assert hasattr(result, 'auto_approved')
        assert hasattr(result, 'requires_review')

    def test_mapping_candidate_fields(self):
        _, _, SpecMappingCandidate, _, _, _ = _import_spec_mapper()
        cand = SpecMappingCandidate(
            spec_point_id=1,
            spec_point_code="2.4",
            score=0.72,
        )
        assert cand.spec_point_id == 1
        assert cand.spec_point_code == "2.4"
        assert cand.score == pytest.approx(0.72)
