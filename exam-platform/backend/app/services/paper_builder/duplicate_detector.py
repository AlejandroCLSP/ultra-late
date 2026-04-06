"""
services/paper_builder/duplicate_detector.py — Duplicate and similar question detection.

On add: check for:
  1. Exact duplicate — same question_id already on the paper (score=1.0)
  2. Similar — FTS5 stem similarity + same source resource + adjacent year (score > 0.5)

Returns a DuplicateWarning schema object.
No ML models — purely algorithmic using text overlap and metadata matching.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.paper_build import PaperBuild, PaperQuestion, PaperSection
from app.models.question import Question
from app.schemas.paper_build import DuplicateWarning

logger = logging.getLogger(__name__)

# Similarity threshold above which we flag as near-duplicate
SIMILARITY_THRESHOLD = 0.5


def check_duplicate(
    db: Session,
    paper_id: int,
    candidate_question_id: int,
) -> DuplicateWarning:
    """Check if candidate_question_id is a duplicate/similar to questions on the paper.

    Returns a DuplicateWarning with:
      - is_duplicate: bool
      - similarity_score: 0.0–1.0
      - duplicate_type: "exact" | "similar" | "same_source" | "none"
      - existing_question_id: ID of the conflicting question (if found)
      - message: human-readable explanation
    """
    # Get all question IDs currently on the paper
    existing_pqs = db.execute(
        select(PaperQuestion)
        .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
        .where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()
    existing_q_ids = {pq.question_id for pq in existing_pqs}

    # 1. Exact duplicate check
    if candidate_question_id in existing_q_ids:
        return DuplicateWarning(
            is_duplicate=True,
            similarity_score=1.0,
            duplicate_type="exact",
            existing_question_id=candidate_question_id,
            message=(
                "This question is already on the paper. "
                "Remove the existing one before adding it again."
            ),
        )

    if not existing_q_ids:
        return _no_duplicate()

    # 2. Similar question check
    candidate = db.get(Question, candidate_question_id)
    if candidate is None:
        return _no_duplicate()

    existing_questions = db.execute(
        select(Question).where(Question.id.in_(existing_q_ids))
    ).scalars().all()

    best_score = 0.0
    best_match_id: Optional[int] = None
    best_type = "none"

    for existing in existing_questions:
        score, dup_type = _compute_similarity(candidate, existing)
        if score > best_score:
            best_score = score
            best_match_id = existing.id
            best_type = dup_type

    if best_score >= SIMILARITY_THRESHOLD:
        return DuplicateWarning(
            is_duplicate=True,
            similarity_score=round(best_score, 3),
            duplicate_type=best_type,
            existing_question_id=best_match_id,
            message=(
                f"This question is similar to one already on the paper "
                f"(similarity: {best_score:.0%}). "
                "You can still add it if intended."
            ),
        )

    return _no_duplicate()


def _compute_similarity(candidate: Question, existing: Question) -> tuple[float, str]:
    """Compute a similarity score between two questions.

    Returns (score, type) where score is 0.0–1.0 and type is one of:
      "exact"      — identical question_id (handled above)
      "similar"    — high stem text overlap
      "same_source" — same source resource + same question number + adjacent year
      "none"       — no meaningful similarity
    """
    score = 0.0
    dup_type = "none"

    # Check same source resource + same question number + adjacent year
    if (
        candidate.source_resource_id == existing.source_resource_id
        and candidate.question_number == existing.question_number
    ):
        year_diff = abs((candidate.year or 0) - (existing.year or 0))
        if year_diff <= 2:
            score = max(score, 0.8)
            dup_type = "same_source"

    # Text similarity: token overlap between stems
    if candidate.question_stem and existing.question_stem:
        overlap = _token_overlap(candidate.question_stem, existing.question_stem)
        if overlap > score:
            score = overlap
            dup_type = "similar"

    return score, dup_type


def _token_overlap(text_a: str, text_b: str) -> float:
    """Compute Jaccard token overlap between two text strings.

    Normalises to lowercase, strips punctuation, removes stop words.
    Returns a score between 0.0 and 1.0.
    """
    _STOP_WORDS = {
        "a", "an", "the", "is", "are", "was", "were", "of", "in", "on",
        "at", "to", "for", "with", "by", "and", "or", "but", "not", "that",
        "this", "it", "its", "be", "been", "has", "have", "had", "do", "does",
        "did", "from", "as", "what", "which", "who", "when", "where", "how",
    }

    def tokenise(s: str) -> set[str]:
        tokens = re.findall(r"\b[a-z0-9]+\b", s.lower())
        return {t for t in tokens if t not in _STOP_WORDS and len(t) > 1}

    set_a = tokenise(text_a)
    set_b = tokenise(text_b)
    if not set_a and not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def _no_duplicate() -> DuplicateWarning:
    """Return a 'no duplicate found' warning."""
    return DuplicateWarning(
        is_duplicate=False,
        similarity_score=0.0,
        duplicate_type="none",
        existing_question_id=None,
        message="No duplicate or similar question detected on this paper.",
    )
