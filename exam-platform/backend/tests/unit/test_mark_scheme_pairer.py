"""
tests/unit/test_mark_scheme_pairer.py — Unit tests for mark scheme pairing.

Tests cover:
- Per-question section extraction from mark scheme PDF text
- Matching extracted sections to Question records by question number
- MarkSchemeStatus assignment (Paired, NoPairFound, PairingFailed)
- Unmatched content flagging
- Normalisation of question number variants (Q1, 1, 1a, (a))
- Section boundary detection in mark scheme text
"""

from __future__ import annotations

import pytest

from app.models import MarkSchemeStatus


# ---------------------------------------------------------------------------
# Fixtures: synthetic mark scheme text blocks
# ---------------------------------------------------------------------------

SIMPLE_MS_TEXT = """
Mark Scheme

1   The process is called photosynthesis.
    Award 1 mark for correct term.
    [1 mark]

2   (a) Carbon dioxide and water are reactants.
    Accept: CO2 and H2O
    [2 marks]

    (b) Glucose and oxygen are products.
    Allow: sugar instead of glucose
    [2 marks]

3   Explanation of enzyme function:
    Any two from:
    - Lower activation energy
    - Specific to substrate
    - Not consumed in reaction
    [2 marks]
"""

FREE_TEXT_MS = """
This mark scheme reflects the range of answers expected at this level.
Candidates should be awarded marks for demonstrating understanding of
the concepts involved. Examiners should use their professional judgement
when marking responses that do not exactly match the mark scheme wording.
"""

MULTI_PART_MS = """
1  (a)  Correct identification of mitosis.  [1]
   (b)  Two cells with identical DNA content.  [2]
   (c)  Any valid description of cytokinesis.  [2]

2  Description of meiosis:
   Award marks as follows:
   - Homologous chromosome separation (1)
   - Four haploid cells produced (1)
   [2]

3  (a) (i)  Named hormone: insulin  [1]
      (ii)  Glucagon raises blood glucose  [1]
"""

NUMBERED_ONLY_MS = """
Question 1
Answer: Natural selection favours adapted individuals.
Mark: 1

Question 2
Two marks for fully correct answer:
- Mutation introduces variation
- Environment selects
Mark: 2

Question 3
Mark: 3
Full explanation of Hardy-Weinberg required.
"""


# ---------------------------------------------------------------------------
# Helper import guard (service not yet implemented — TDD red phase)
# ---------------------------------------------------------------------------

def _import_pairer():
    """Import the mark scheme pairer service (may fail in red phase)."""
    from app.services.extraction.mark_scheme_pairer import (
        MarkSchemePairer,
        extract_ms_sections,
        match_sections_to_questions,
        normalise_question_number,
        PairingResult,
    )
    return MarkSchemePairer, extract_ms_sections, match_sections_to_questions, normalise_question_number, PairingResult


# ---------------------------------------------------------------------------
# Tests: normalise_question_number
# ---------------------------------------------------------------------------

class TestNormaliseQuestionNumber:
    """Question number normalisation — produces canonical form for matching."""

    def test_plain_integer(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("1") == "1"

    def test_q_prefix(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("Q1") == "1"

    def test_question_prefix(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("Question 1") == "1"

    def test_sub_part_letter(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("1a") == "1a"

    def test_sub_part_paren(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("1(a)") == "1a"

    def test_sub_part_roman(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("1(i)") == "1i"

    def test_roman_numeral_standalone(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("(i)") == "i"

    def test_trailing_dot(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("3.") == "3"

    def test_whitespace_stripped(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("  2  ") == "2"

    def test_two_digit(self):
        _, _, _, normalise, _ = _import_pairer()
        assert normalise("12") == "12"


# ---------------------------------------------------------------------------
# Tests: extract_ms_sections
# ---------------------------------------------------------------------------

class TestExtractMsSections:
    """Section extraction from raw mark scheme text."""

    @pytest.fixture(autouse=True)
    def _import(self):
        from app.services.extraction.mark_scheme_pairer import extract_ms_sections
        self.extract_ms_sections = extract_ms_sections

    def test_returns_dict(self):
        result = self.extract_ms_sections(SIMPLE_MS_TEXT)
        assert isinstance(result, dict)

    def test_extracts_top_level_sections(self):
        sections = self.extract_ms_sections(SIMPLE_MS_TEXT)
        assert "1" in sections
        assert "2" in sections or "2a" in sections
        assert "3" in sections

    def test_extracts_sub_part_sections(self):
        sections = self.extract_ms_sections(SIMPLE_MS_TEXT)
        # Either sub-parts are under "2a"/"2b" or nested under "2"
        keys = list(sections.keys())
        has_sub = any("2" in k for k in keys)
        assert has_sub

    def test_section_text_not_empty(self):
        sections = self.extract_ms_sections(SIMPLE_MS_TEXT)
        for key, text in sections.items():
            assert text.strip(), f"Section {key!r} has empty text"

    def test_free_text_produces_fallback_key(self):
        """Unstructured MS returns a single '_full' key or empty dict."""
        sections = self.extract_ms_sections(FREE_TEXT_MS)
        # Either empty (no structured content) or a special fallback key
        assert isinstance(sections, dict)
        if sections:
            # If something was returned, there should be meaningful content
            all_text = " ".join(sections.values())
            assert len(all_text) > 10

    def test_multi_part_question_extraction(self):
        sections = self.extract_ms_sections(MULTI_PART_MS)
        keys = list(sections.keys())
        # Should find content for Q1, Q2, Q3 at minimum
        assert any("1" in k for k in keys)
        assert any("2" in k for k in keys)
        assert any("3" in k for k in keys)

    def test_question_prefix_format(self):
        sections = self.extract_ms_sections(NUMBERED_ONLY_MS)
        assert "1" in sections
        assert "2" in sections
        assert "3" in sections

    def test_returns_marks_in_content(self):
        sections = self.extract_ms_sections(SIMPLE_MS_TEXT)
        content_1 = sections.get("1", "")
        # Should include the mark allocation text
        assert "1" in content_1 or "mark" in content_1.lower()


# ---------------------------------------------------------------------------
# Tests: match_sections_to_questions
# ---------------------------------------------------------------------------

class TestMatchSectionsToQuestions:
    """Matching extracted MS sections to Question-like dicts."""

    def _make_questions(self, nums):
        """Create minimal question dicts for testing."""
        return [
            {"id": i + 1, "question_number": num, "mark_scheme_content": None}
            for i, num in enumerate(nums)
        ]

    def test_exact_match(self):
        _, _, match, _, PairingResult = _import_pairer()
        questions = self._make_questions(["1", "2", "3"])
        sections = {"1": "Answer to Q1", "2": "Answer to Q2", "3": "Answer to Q3"}
        results = match(sections, questions)
        assert isinstance(results, list)
        assert len(results) == 3

    def test_pairing_result_structure(self):
        _, _, match, _, PairingResult = _import_pairer()
        questions = self._make_questions(["1"])
        sections = {"1": "Q1 mark scheme content here"}
        results = match(sections, questions)
        r = results[0]
        assert hasattr(r, "question_id")
        assert hasattr(r, "question_number")
        assert hasattr(r, "matched_content")
        assert hasattr(r, "status")

    def test_paired_status_on_match(self):
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["1", "2"])
        sections = {"1": "Q1 answer", "2": "Q2 answer"}
        results = match(sections, questions)
        for r in results:
            assert r.status == MarkSchemeStatus.PAIRED

    def test_no_pair_found_when_section_missing(self):
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["1", "2", "5"])
        sections = {"1": "Q1 answer", "2": "Q2 answer"}
        results = match(sections, questions)
        statuses = {r.question_number: r.status for r in results}
        assert statuses["5"] == MarkSchemeStatus.NO_PAIR_FOUND

    def test_q_prefix_normalised_for_matching(self):
        """Questions with 'Q1' format match sections stored as '1'."""
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["Q1", "Q2"])
        sections = {"1": "Q1 answer", "2": "Q2 answer"}
        results = match(sections, questions)
        for r in results:
            assert r.status == MarkSchemeStatus.PAIRED

    def test_unmatched_sections_flagged(self):
        """MS sections with no corresponding question are returned as unmatched."""
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["1", "2"])
        sections = {"1": "Q1 answer", "2": "Q2 answer", "99": "Orphan content"}
        results = match(sections, questions)
        unmatched = [r for r in results if r.question_id is None]
        assert len(unmatched) >= 1
        assert any("99" in r.question_number for r in unmatched)

    def test_empty_questions_list(self):
        _, _, match, _, _ = _import_pairer()
        results = match({"1": "content"}, [])
        # All sections come back as unmatched
        assert all(r.question_id is None for r in results)

    def test_empty_sections(self):
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["1", "2"])
        results = match({}, questions)
        for r in results:
            assert r.status == MarkSchemeStatus.NO_PAIR_FOUND

    def test_sub_part_matching(self):
        """Sub-part like '1a' matches question_number '1a' or '1(a)'."""
        _, _, match, _, _ = _import_pairer()
        questions = self._make_questions(["1a", "1b", "2"])
        sections = {"1a": "Sub-part a answer", "1b": "Sub-part b answer", "2": "Q2 answer"}
        results = match(sections, questions)
        paired = [r for r in results if r.status == MarkSchemeStatus.PAIRED]
        assert len(paired) == 3


# ---------------------------------------------------------------------------
# Tests: MarkSchemePairer class (integration of extract + match)
# ---------------------------------------------------------------------------

class TestMarkSchemePairer:
    """End-to-end pairer class tests (no real DB, uses mocked question dicts)."""

    def test_instantiation(self):
        MarkSchemePairer, *_ = _import_pairer()
        pairer = MarkSchemePairer()
        assert pairer is not None

    def test_pair_from_text(self):
        MarkSchemePairer, *_ = _import_pairer()
        pairer = MarkSchemePairer()
        questions = [
            {"id": 1, "question_number": "1", "mark_scheme_content": None},
            {"id": 2, "question_number": "2", "mark_scheme_content": None},
            {"id": 3, "question_number": "3", "mark_scheme_content": None},
        ]
        results = pairer.pair_from_text(SIMPLE_MS_TEXT, questions)
        paired = [r for r in results if r.status == MarkSchemeStatus.PAIRED]
        assert len(paired) >= 2

    def test_pairing_rate_above_80_percent(self):
        """Full paper with 3 questions and matching MS should achieve >80% pairing."""
        MarkSchemePairer, *_ = _import_pairer()
        pairer = MarkSchemePairer()
        questions = [
            {"id": i + 1, "question_number": str(i + 1), "mark_scheme_content": None}
            for i in range(3)
        ]
        results = pairer.pair_from_text(SIMPLE_MS_TEXT, questions)
        question_results = [r for r in results if r.question_id is not None]
        if question_results:
            paired = [r for r in question_results if r.status == MarkSchemeStatus.PAIRED]
            rate = len(paired) / len(question_results)
            assert rate >= 0.8, f"Pairing rate {rate:.0%} < 80%"

    def test_confidence_score_returned(self):
        MarkSchemePairer, *_ = _import_pairer()
        pairer = MarkSchemePairer()
        questions = [{"id": 1, "question_number": "1", "mark_scheme_content": None}]
        results = pairer.pair_from_text(SIMPLE_MS_TEXT, questions)
        for r in results:
            if r.question_id is not None:
                assert hasattr(r, "confidence")
                assert 0.0 <= r.confidence <= 1.0

    def test_pair_from_text_sets_mark_scheme_content(self):
        MarkSchemePairer, *_ = _import_pairer()
        pairer = MarkSchemePairer()
        questions = [{"id": 1, "question_number": "1", "mark_scheme_content": None}]
        results = pairer.pair_from_text(SIMPLE_MS_TEXT, questions)
        paired = [r for r in results if r.status == MarkSchemeStatus.PAIRED]
        if paired:
            r = paired[0]
            assert r.matched_content is not None
            assert len(r.matched_content) > 0


# ---------------------------------------------------------------------------
# Tests: MarkSchemeStatus assignment edge cases
# ---------------------------------------------------------------------------

class TestMarkSchemeStatusEdgeCases:
    """Edge cases for status assignment."""

    def test_pairing_failed_on_completely_unstructured(self):
        """Extremely short or malformed MS may result in PairingFailed."""
        _, extract, _, _, _ = _import_pairer()
        from app.services.extraction.mark_scheme_pairer import extract_ms_sections
        # Single character / binary-like content
        sections = extract_ms_sections("\x00\x01\x02")
        # Should not raise; returns dict (possibly empty)
        assert isinstance(sections, dict)

    def test_no_pair_found_is_default_for_unmatched_questions(self):
        _, _, match, _, _ = _import_pairer()
        questions = [{"id": 99, "question_number": "99", "mark_scheme_content": None}]
        results = match({}, questions)
        assert results[0].status == MarkSchemeStatus.NO_PAIR_FOUND

    def test_question_number_none_handled(self):
        """Questions with no question number should not crash the pairer."""
        _, _, match, _, _ = _import_pairer()
        questions = [{"id": 1, "question_number": None, "mark_scheme_content": None}]
        results = match({"1": "content"}, questions)
        assert len(results) >= 1
