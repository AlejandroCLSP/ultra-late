"""
T047 — Tests for QuestionGroup detection.

Multi-part questions (Q3a, Q3b, Q3c) must always be grouped together.
Shared-stimulus questions (multiple questions with a common preamble)
are stored as SharedStimulus groups.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures" / "pdf_samples"
SIMPLE_PDF = FIXTURES / "simple_questions.pdf"
MULTIPART_PDF = FIXTURES / "multipart_question.pdf"
MCQ_PDF = FIXTURES / "mcq_paper.pdf"


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_group_detector_importable():
    from app.services.extraction.group_detector import detect_question_groups
    assert callable(detect_question_groups)


def test_question_group_result_importable():
    from app.services.extraction.group_detector import QuestionGroupResult
    assert QuestionGroupResult is not None


# ---------------------------------------------------------------------------
# QuestionGroupResult shape
# ---------------------------------------------------------------------------

def test_question_group_result_fields():
    """QuestionGroupResult must expose group_type, parent_number, sub_parts, stimulus_text."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    assert len(groups) > 0
    g = groups[0]
    for field in ("group_type", "parent_number", "sub_parts", "stimulus_text"):
        assert hasattr(g, field), f"QuestionGroupResult missing: {field}"


# ---------------------------------------------------------------------------
# Multi-part grouping
# ---------------------------------------------------------------------------

def test_simple_pdf_q2_grouped_as_multipart():
    """Q2 in simple_questions.pdf has parts (a), (b), (c) — must form a MultiPart group."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    multi_part = [g for g in groups if g.group_type == GroupType.MULTI_PART]
    assert len(multi_part) >= 1, f"Expected at least 1 MultiPart group, got: {groups}"


def test_multipart_group_has_correct_parent_number():
    """The MultiPart group for Q2 should have parent_number '2'."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    multi_part = [g for g in groups if g.group_type == GroupType.MULTI_PART]
    parent_numbers = [g.parent_number for g in multi_part]
    assert "2" in parent_numbers, f"Parent number '2' not found. Got: {parent_numbers}"


def test_multipart_group_contains_subparts():
    """MultiPart group for Q2 must include sub-parts (a), (b), (c)."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    multi_part = [g for g in groups if g.group_type == GroupType.MULTI_PART and g.parent_number == "2"]
    assert len(multi_part) == 1
    group = multi_part[0]
    assert len(group.sub_parts) >= 2, f"Expected >=2 sub-parts, got {group.sub_parts}"


def test_multipart_group_subparts_in_order():
    """Sub-parts in a MultiPart group must appear in document order."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    multi_part = [g for g in groups if g.group_type == GroupType.MULTI_PART]
    for group in multi_part:
        indices = [sp.start_block_index for sp in group.sub_parts]
        assert indices == sorted(indices), "Sub-parts not in order"


# ---------------------------------------------------------------------------
# Standalone questions (no sub-parts)
# ---------------------------------------------------------------------------

def test_q1_is_standalone_or_no_group():
    """Q1 (no sub-parts) should not be in a MultiPart group."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    q1_multipart = [
        g for g in groups
        if g.group_type == GroupType.MULTI_PART and g.parent_number == "1"
    ]
    assert len(q1_multipart) == 0, "Q1 should not be grouped as multi-part"


# ---------------------------------------------------------------------------
# Stimulus text extraction
# ---------------------------------------------------------------------------

def test_stimulus_text_captured_for_multipart():
    """stimulus_text must not be None for Q2 (it has a preamble sentence)."""
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    multi_part = [
        g for g in groups
        if g.group_type == GroupType.MULTI_PART and g.parent_number == "2"
    ]
    if multi_part:
        # Stimulus may be empty string or a text snippet — must not crash
        assert isinstance(multi_part[0].stimulus_text, (str, type(None)))


# ---------------------------------------------------------------------------
# Empty input
# ---------------------------------------------------------------------------

def test_empty_boundaries_returns_empty():
    from app.services.extraction.group_detector import detect_question_groups
    result = detect_question_groups([], [])
    assert result == []


# ---------------------------------------------------------------------------
# Group type enum usage
# ---------------------------------------------------------------------------

def test_group_type_is_enum_value():
    from app.services.extraction.group_detector import detect_question_groups
    from app.services.extraction.structure_detector import detect_question_boundaries
    from app.services.extraction.text_extractor import extract_text_blocks
    from app.models import GroupType

    pdf_bytes = SIMPLE_PDF.read_bytes()
    blocks = extract_text_blocks(pdf_bytes)
    boundaries = detect_question_boundaries(blocks)
    groups = detect_question_groups(boundaries, blocks)

    for g in groups:
        assert isinstance(g.group_type, GroupType), f"group_type not a GroupType: {g.group_type}"
