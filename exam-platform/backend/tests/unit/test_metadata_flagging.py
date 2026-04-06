"""
tests/unit/test_metadata_flagging.py — Tests for confidence-based flagging
and admin review queue logic.

Tests verify that:
- Questions with extraction_confidence < 0.7 are flagged as PendingReview.
- Questions with extraction_confidence >= 0.7 receive AdminApproved status.
- Flagged questions are excluded from paper-builder-eligible queries.
- The admin review queue lists flagged questions (PendingReview).
- Approve and reject actions update review_status correctly.
- Flag and approval logic is idempotent.
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from app.models import ReviewStatus


# ---------------------------------------------------------------------------
# Import helpers (lazy so missing modules produce test failures, not import
# errors at collection time)
# ---------------------------------------------------------------------------

def _import_flagging():
    from app.services.extraction.flagging import (
        flag_low_confidence_question,
        is_eligible_for_paper_builder,
        approve_question,
        reject_question,
        CONFIDENCE_THRESHOLD,
    )
    return flag_low_confidence_question, is_eligible_for_paper_builder, approve_question, reject_question, CONFIDENCE_THRESHOLD


def _make_question(confidence: float, review_status: str = ReviewStatus.PENDING_REVIEW.value):
    """Return a simple mock Question-like object."""
    q = MagicMock()
    q.extraction_confidence = confidence
    q.is_flagged_for_review = False
    q.review_status = review_status
    return q


# ---------------------------------------------------------------------------
# Threshold constant
# ---------------------------------------------------------------------------

class TestConfidenceThreshold:
    """The flagging threshold constant must equal 0.7."""

    def test_threshold_is_0_7(self):
        _, _, _, _, CONFIDENCE_THRESHOLD = _import_flagging()
        assert CONFIDENCE_THRESHOLD == pytest.approx(0.7)


# ---------------------------------------------------------------------------
# flag_low_confidence_question
# ---------------------------------------------------------------------------

class TestFlagLowConfidenceQuestion:
    """flag_low_confidence_question sets is_flagged_for_review and review_status."""

    def test_below_threshold_sets_flagged(self):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.5)
        flag(q)
        assert q.is_flagged_for_review is True

    def test_below_threshold_sets_pending_review_status(self):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.5)
        flag(q)
        assert q.review_status == ReviewStatus.PENDING_REVIEW.value

    def test_exactly_at_threshold_not_flagged(self):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.7)
        flag(q)
        assert q.is_flagged_for_review is False

    def test_above_threshold_not_flagged(self):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.95)
        flag(q)
        assert q.is_flagged_for_review is False

    def test_zero_confidence_flagged(self):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.0)
        flag(q)
        assert q.is_flagged_for_review is True

    def test_none_confidence_flagged(self):
        """Questions with None confidence are treated as low-confidence."""
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=None)
        q.extraction_confidence = None
        flag(q)
        assert q.is_flagged_for_review is True

    def test_idempotent_flag_already_flagged(self):
        """Re-flagging an already-flagged question does not raise."""
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.4)
        q.is_flagged_for_review = True
        flag(q)  # Should not raise
        assert q.is_flagged_for_review is True

    def test_high_confidence_review_status_set_to_approved(self):
        """High-confidence questions get AdminApproved review status."""
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.9)
        flag(q)
        assert q.review_status == ReviewStatus.ADMIN_APPROVED.value


# ---------------------------------------------------------------------------
# is_eligible_for_paper_builder
# ---------------------------------------------------------------------------

class TestPaperBuilderEligibility:
    """Flagged questions must not appear in paper builder queries."""

    def test_approved_question_eligible(self):
        _, eligible, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.9, review_status=ReviewStatus.ADMIN_APPROVED.value)
        q.is_flagged_for_review = False
        assert eligible(q) is True

    def test_flagged_pending_question_not_eligible(self):
        _, eligible, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.5, review_status=ReviewStatus.PENDING_REVIEW.value)
        q.is_flagged_for_review = True
        assert eligible(q) is False

    def test_rejected_question_not_eligible(self):
        _, eligible, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.9, review_status=ReviewStatus.ADMIN_REJECTED.value)
        q.is_flagged_for_review = False
        assert eligible(q) is False

    def test_unflagged_high_confidence_eligible(self):
        _, eligible, _, _, _ = _import_flagging()
        q = _make_question(confidence=0.85, review_status=ReviewStatus.ADMIN_APPROVED.value)
        q.is_flagged_for_review = False
        assert eligible(q) is True


# ---------------------------------------------------------------------------
# approve_question / reject_question
# ---------------------------------------------------------------------------

class TestApproveRejectActions:
    """Approve and reject actions update review_status and flagged fields."""

    def test_approve_clears_flagged_and_sets_approved(self):
        _, _, approve, _, _ = _import_flagging()
        q = _make_question(confidence=0.5, review_status=ReviewStatus.PENDING_REVIEW.value)
        q.is_flagged_for_review = True
        approve(q)
        assert q.review_status == ReviewStatus.ADMIN_APPROVED.value
        assert q.is_flagged_for_review is False

    def test_reject_sets_rejected_status(self):
        _, _, _, reject, _ = _import_flagging()
        q = _make_question(confidence=0.5, review_status=ReviewStatus.PENDING_REVIEW.value)
        q.is_flagged_for_review = True
        reject(q)
        assert q.review_status == ReviewStatus.ADMIN_REJECTED.value

    def test_reject_does_not_clear_flagged(self):
        """Rejected questions remain flagged for audit purposes."""
        _, _, _, reject, _ = _import_flagging()
        q = _make_question(confidence=0.3, review_status=ReviewStatus.PENDING_REVIEW.value)
        q.is_flagged_for_review = True
        reject(q)
        assert q.is_flagged_for_review is True

    def test_approve_already_approved_is_idempotent(self):
        _, _, approve, _, _ = _import_flagging()
        q = _make_question(confidence=0.9, review_status=ReviewStatus.ADMIN_APPROVED.value)
        q.is_flagged_for_review = False
        approve(q)  # Should not raise
        assert q.review_status == ReviewStatus.ADMIN_APPROVED.value

    def test_reject_already_rejected_is_idempotent(self):
        _, _, _, reject, _ = _import_flagging()
        q = _make_question(confidence=0.3, review_status=ReviewStatus.ADMIN_REJECTED.value)
        q.is_flagged_for_review = True
        reject(q)  # Should not raise
        assert q.review_status == ReviewStatus.ADMIN_REJECTED.value


# ---------------------------------------------------------------------------
# Boundary / edge confidence values
# ---------------------------------------------------------------------------

class TestConfidenceBoundaries:
    """Test the exact boundary cases of the 0.7 threshold."""

    @pytest.mark.parametrize("confidence,expected_flagged", [
        (0.0, True),
        (0.1, True),
        (0.5, True),
        (0.6999, True),
        (0.7, False),   # exactly at threshold — NOT flagged
        (0.7001, False),
        (0.8, False),
        (1.0, False),
    ])
    def test_threshold_boundary(self, confidence, expected_flagged):
        flag, _, _, _, _ = _import_flagging()
        q = _make_question(confidence=confidence)
        flag(q)
        assert q.is_flagged_for_review == expected_flagged, (
            f"confidence={confidence} expected flagged={expected_flagged} "
            f"but got {q.is_flagged_for_review}"
        )
