"""
flagging.py — Confidence-based question flagging and review queue logic.

Provides:
  - CONFIDENCE_THRESHOLD: float = 0.7
      Questions with extraction_confidence below this value are flagged.

  - flag_low_confidence_question(question) -> None
      Inspects extraction_confidence and sets is_flagged_for_review /
      review_status accordingly. Mutates the Question object in place.

  - is_eligible_for_paper_builder(question) -> bool
      Returns True only for questions that have been admin-approved and are
      not flagged for review. Rejected or pending-review questions return False.

  - approve_question(question) -> None
      Clears the flagged state and sets review_status = AdminApproved.

  - reject_question(question) -> None
      Sets review_status = AdminRejected. Leaves is_flagged_for_review
      unchanged (True) so the question remains visible in the review queue.

Design:
  - Algorithmic only — no ML.
  - A confidence of exactly 0.7 is NOT flagged (threshold is strictly less-than).
  - None confidence is treated as 0.0 (flagged).
  - These functions mutate objects in place; DB persistence is the caller's
    responsibility (Celery tasks or API endpoints call db.commit() after).
"""

from __future__ import annotations

import logging
from typing import Any

from app.models import ReviewStatus

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public constant
# ---------------------------------------------------------------------------

CONFIDENCE_THRESHOLD: float = 0.7


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def flag_low_confidence_question(question: Any) -> None:
    """Flag a question for admin review if its confidence is below the threshold.

    Sets ``question.is_flagged_for_review = True`` and
    ``question.review_status = ReviewStatus.PENDING_REVIEW`` when
    ``extraction_confidence < CONFIDENCE_THRESHOLD``.

    For questions meeting or exceeding the threshold, clears the flag and
    sets ``review_status = ReviewStatus.ADMIN_APPROVED``.

    Args:
        question: Any object with ``extraction_confidence``,
                  ``is_flagged_for_review``, and ``review_status`` attributes.
                  Typically a Question ORM instance or a mock.
    """
    confidence: float | None = getattr(question, "extraction_confidence", None)

    # Treat None as zero confidence — must be reviewed.
    effective_confidence: float = confidence if confidence is not None else 0.0

    if effective_confidence < CONFIDENCE_THRESHOLD:
        question.is_flagged_for_review = True
        question.review_status = ReviewStatus.PENDING_REVIEW.value
        logger.debug(
            "Question flagged for review (confidence=%.4f < %.1f): %s",
            effective_confidence,
            CONFIDENCE_THRESHOLD,
            getattr(question, "id", "?"),
        )
    else:
        question.is_flagged_for_review = False
        question.review_status = ReviewStatus.ADMIN_APPROVED.value
        logger.debug(
            "Question auto-approved (confidence=%.4f >= %.1f): %s",
            effective_confidence,
            CONFIDENCE_THRESHOLD,
            getattr(question, "id", "?"),
        )


def is_eligible_for_paper_builder(question: Any) -> bool:
    """Return True if the question may appear in paper builder queries.

    A question is eligible when:
    - ``is_flagged_for_review`` is False, AND
    - ``review_status`` is ``AdminApproved``.

    Questions that are flagged (pending review) or explicitly rejected are
    excluded from the paper builder pool.

    Args:
        question: Object with ``is_flagged_for_review`` and
                  ``review_status`` attributes.

    Returns:
        True if eligible, False otherwise.
    """
    flagged: bool = bool(getattr(question, "is_flagged_for_review", True))
    status: str = getattr(question, "review_status", ReviewStatus.PENDING_REVIEW.value)

    if flagged:
        return False
    return status == ReviewStatus.ADMIN_APPROVED.value


def approve_question(question: Any) -> None:
    """Admin-approve a question, making it eligible for the paper builder.

    Clears ``is_flagged_for_review`` and sets
    ``review_status = AdminApproved``. Idempotent.

    Args:
        question: Object with ``is_flagged_for_review`` and
                  ``review_status`` attributes.
    """
    question.is_flagged_for_review = False
    question.review_status = ReviewStatus.ADMIN_APPROVED.value
    logger.info(
        "Question approved by admin: %s",
        getattr(question, "id", "?"),
    )


def reject_question(question: Any) -> None:
    """Admin-reject a question, permanently excluding it from the paper builder.

    Sets ``review_status = AdminRejected``. Leaves ``is_flagged_for_review``
    unchanged (True) so the question remains visible in the review queue for
    audit purposes. Idempotent.

    Args:
        question: Object with ``is_flagged_for_review`` and
                  ``review_status`` attributes.
    """
    question.review_status = ReviewStatus.ADMIN_REJECTED.value
    logger.info(
        "Question rejected by admin: %s",
        getattr(question, "id", "?"),
    )
