"""
tests/unit/test_metadata_extraction.py — TDD tests for metadata extraction from filenames.

Tests cover:
  - AQA filename patterns -> correct metadata fields
  - OCR filename patterns -> correct metadata fields
  - Confidence scoring (complete = 1.0, partial = lower)
  - Pre-reform detection (year < 2017)

Run: pytest tests/unit/test_metadata_extraction.py
"""

from __future__ import annotations

import pytest

from app.services.crawler.metadata_extractor import (
    extract_from_filename,
    compute_confidence,
    detect_pre_reform,
)


# ---------------------------------------------------------------------------
# AQA filename pattern tests
# ---------------------------------------------------------------------------

class TestAQAFilenameExtraction:
    """AQA naming convention: AQA-{code}-{type}-{session}{year}.PDF"""

    def test_aqa_standard_question_paper(self):
        """AQA standard QP filename parsed correctly."""
        meta = extract_from_filename("AQA-74071-QP-JUN23.PDF", board="aqa")
        assert meta["exam_board"] == "AQA"
        assert meta["subject_code"] == "7407/1"
        assert meta["document_type"] == "PastPaper"
        assert meta["session"] == "MayJune"
        assert meta["year"] == 2023

    def test_aqa_mark_scheme(self):
        """AQA MS filename parsed correctly."""
        meta = extract_from_filename("AQA-74071-MS-JUN23.PDF", board="aqa")
        assert meta["document_type"] == "MarkScheme"
        assert meta["year"] == 2023

    def test_aqa_insert_document(self):
        """AQA INSERT filename detected as PastPaper component."""
        meta = extract_from_filename("AQA-72021-INS-JUN23.PDF", board="aqa")
        assert meta["document_type"] == "PastPaper"

    def test_aqa_january_session(self):
        """AQA JAN session maps to January."""
        meta = extract_from_filename("AQA-74071-QP-JAN23.PDF", board="aqa")
        assert meta["session"] == "January"

    def test_aqa_four_digit_year(self):
        """AQA filename with four-digit year."""
        meta = extract_from_filename("AQA-74071-QP-JUN2023.PDF", board="aqa")
        assert meta["year"] == 2023

    def test_aqa_subject_code_slash_format(self):
        """Subject code NNNNN is converted to NNNN/N format."""
        meta = extract_from_filename("AQA-74082-QP-JUN23.PDF", board="aqa")
        assert meta["subject_code"] == "7408/2"

    def test_aqa_gcse_tier_foundation(self):
        """AQA GCSE Foundation tier detected from filename."""
        meta = extract_from_filename("AQA-84611F-QP-JUN23.PDF", board="aqa")
        assert meta.get("tier") == "Foundation"

    def test_aqa_gcse_tier_higher(self):
        """AQA GCSE Higher tier detected from filename."""
        meta = extract_from_filename("AQA-84611H-QP-JUN23.PDF", board="aqa")
        assert meta.get("tier") == "Higher"

    def test_aqa_examiner_report(self):
        """AQA Examiner Report filename parsed correctly."""
        meta = extract_from_filename("AQA-74071-ENR-JUN23.PDF", board="aqa")
        assert meta["document_type"] == "ExaminerReport"

    def test_aqa_lowercase_filename(self):
        """Filename matching is case-insensitive."""
        meta = extract_from_filename("aqa-74071-qp-jun23.pdf", board="aqa")
        assert meta["exam_board"] == "AQA"
        assert meta["document_type"] == "PastPaper"


# ---------------------------------------------------------------------------
# OCR filename pattern tests
# ---------------------------------------------------------------------------

class TestOCRFilenameExtraction:
    """OCR naming convention varies by qualification type."""

    def test_ocr_alevel_question_paper(self):
        """OCR A-Level QP filename parsed correctly."""
        meta = extract_from_filename("H557-01-QP-Jun23.pdf", board="ocr")
        assert meta["exam_board"] == "OCR"
        assert meta["document_type"] == "PastPaper"
        assert meta["year"] == 2023

    def test_ocr_mark_scheme(self):
        """OCR MS filename parsed correctly."""
        meta = extract_from_filename("H557-01-MS-Jun23.pdf", board="ocr")
        assert meta["document_type"] == "MarkScheme"

    def test_ocr_examiner_report(self):
        """OCR ExaminerReport filename parsed."""
        meta = extract_from_filename("H557-01-ER-Jun23.pdf", board="ocr")
        assert meta["document_type"] == "ExaminerReport"

    def test_ocr_specimen_paper(self):
        """OCR specimen paper detected."""
        meta = extract_from_filename("H557-01-QP-Specimen.pdf", board="ocr")
        assert meta["document_type"] == "SpecimenPaper"

    def test_ocr_january_session(self):
        """OCR Jan session maps to January."""
        meta = extract_from_filename("H557-01-QP-Jan24.pdf", board="ocr")
        assert meta["session"] == "January"
        assert meta["year"] == 2024

    def test_ocr_gcse_filename(self):
        """OCR GCSE filename parsed correctly."""
        meta = extract_from_filename("J560-01-QP-Jun23.pdf", board="ocr")
        assert meta["exam_board"] == "OCR"
        assert meta["year"] == 2023


# ---------------------------------------------------------------------------
# Confidence scoring tests
# ---------------------------------------------------------------------------

class TestConfidenceScoring:
    def test_full_metadata_confidence_is_1(self):
        """Complete metadata dict yields confidence 1.0."""
        meta = {
            "exam_board": "AQA",
            "subject_code": "7407/1",
            "document_type": "PastPaper",
            "session": "MayJune",
            "year": 2023,
            "tier": None,
        }
        score = compute_confidence(meta)
        assert score == 1.0

    def test_missing_session_reduces_confidence(self):
        """Missing session field reduces confidence below 1.0."""
        meta = {
            "exam_board": "AQA",
            "subject_code": "7407/1",
            "document_type": "PastPaper",
            "year": 2023,
        }
        score = compute_confidence(meta)
        assert 0.0 < score < 1.0

    def test_missing_year_reduces_confidence(self):
        """Missing year field reduces confidence below 1.0."""
        meta = {
            "exam_board": "AQA",
            "document_type": "PastPaper",
            "session": "MayJune",
        }
        score = compute_confidence(meta)
        assert 0.0 < score < 1.0

    def test_empty_metadata_confidence_is_0(self):
        """Empty metadata dict yields confidence 0.0."""
        score = compute_confidence({})
        assert score == 0.0

    def test_confidence_is_float_between_0_and_1(self):
        """Confidence is always in [0.0, 1.0]."""
        meta = {"exam_board": "AQA"}
        score = compute_confidence(meta)
        assert 0.0 <= score <= 1.0


# ---------------------------------------------------------------------------
# Pre-reform detection tests
# ---------------------------------------------------------------------------

class TestPreReformDetection:
    def test_year_before_2017_is_pre_reform(self):
        """Papers from before 2017 are pre-reform."""
        assert detect_pre_reform(2016) is True
        assert detect_pre_reform(2010) is True
        assert detect_pre_reform(2000) is True

    def test_year_2017_is_post_reform(self):
        """2017 is the reform cutoff — not pre-reform."""
        assert detect_pre_reform(2017) is False

    def test_year_after_2017_is_post_reform(self):
        """Papers from 2017 onwards are post-reform."""
        assert detect_pre_reform(2018) is False
        assert detect_pre_reform(2023) is False

    def test_none_year_returns_false(self):
        """None year cannot be classified — returns False."""
        assert detect_pre_reform(None) is False


# ---------------------------------------------------------------------------
# Unknown board / unrecognised filename tests
# ---------------------------------------------------------------------------

class TestUnrecognisedFilenames:
    def test_unrecognised_filename_returns_partial_metadata(self):
        """Unrecognised filename returns at least the board field."""
        meta = extract_from_filename("random_file_name.pdf", board="aqa")
        assert meta.get("exam_board") == "AQA"

    def test_unrecognised_filename_has_low_confidence(self):
        """Unrecognised filename yields low confidence score."""
        meta = extract_from_filename("random_file_name.pdf", board="aqa")
        score = compute_confidence(meta)
        assert score < 0.5
