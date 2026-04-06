"""
spec_mapper.py — Algorithmic specification point mapping pipeline.

Maps extracted exam questions to official curriculum specification points using
purely algorithmic keyword overlap scoring.

Algorithm:
1. Extract keywords from question_stem: tokenise, remove stop words, apply stemmer.
2. Pre-index SpecificationPoint descriptions as keyword sets, filtered by
   board/subject/qualification_level/spec_version.
3. For each question, compute overlap score:
   score = |intersection(question_kw, spec_kw)| / |union(question_kw, spec_kw)|
   (Jaccard coefficient), boosted for spec point code mentions in question text.
4. Return top-N candidates ranked by score.
5. Auto-approve if top score >= auto_approve_threshold (default 0.85).
6. Queue for admin review if below threshold or no match found.

Pre-reform handling (T098):
   If question.is_pre_reform is True, only SpecificationPoints with
   spec_version=PreReform2017 are considered as candidates.

No AI, ML, embeddings, or neural networks used.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_AUTO_APPROVE_THRESHOLD = 0.85
DEFAULT_TOP_N = 5

# English academic stop words (also defined in spec_extractor.py — duplicated
# intentionally to avoid a cross-service import dependency)
STOP_WORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "up", "about", "into", "through", "during",
    "before", "after", "above", "below", "as", "is", "are", "was", "were",
    "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "will", "would", "could", "should", "may", "might", "shall", "can",
    "its", "this", "that", "these", "those", "i", "it", "he", "she",
    "we", "they", "what", "which", "who", "whom", "how", "when", "where",
    "students", "learners", "candidates", "able", "understand", "explain",
    "describe", "analyse", "evaluate", "apply", "knowledge", "including",
    "use", "such", "not", "no", "all", "each", "any", "both", "own",
    "other", "more", "also", "e.g", "e.g.", "i.e", "i.e.", "etc",
})

# Boost multiplier when spec code is explicitly mentioned in question text
CODE_MENTION_BOOST = 1.25


# ---------------------------------------------------------------------------
# Result data classes
# ---------------------------------------------------------------------------

@dataclass
class SpecMappingCandidate:
    """A single candidate spec point match for a question.

    Attributes:
        spec_point_id: Database ID of the SpecificationPoint.
        spec_point_code: Board-specific code (e.g. "4.1.1").
        score: Overlap score in [0.0, 1.0].
    """
    spec_point_id: int
    spec_point_code: str
    score: float


@dataclass
class SpecMappingResult:
    """Result of mapping one question to specification points.

    Attributes:
        candidates: Top-N SpecMappingCandidate objects sorted by score descending.
        auto_approved: True if the top candidate score >= auto_approve_threshold.
        requires_review: True if no candidates above threshold, or no matches found.
    """
    candidates: list[SpecMappingCandidate] = field(default_factory=list)
    auto_approved: bool = False
    requires_review: bool = True


# ---------------------------------------------------------------------------
# Keyword extraction and stemming
# ---------------------------------------------------------------------------

def stem(word: str) -> str:
    """Simple suffix-stripping stemmer (Porter-like, no external dependency).

    Covers common English inflections in UK exam specification text.
    """
    w = word.lower()
    suffixes_replacements = [
        ("ational", "ate"), ("tional", "tion"), ("enci", "ence"),
        ("anci", "ance"), ("ising", "ise"), ("izing", "ize"),
        ("iness", "y"), ("fulness", "ful"), ("ousness", "ous"),
        ("iveness", "ive"), ("isation", "ise"), ("ization", "ize"),
        ("ations", "ate"), ("ators", "ate"), ("ation", "ate"),
        ("alism", "al"), ("alists", "al"), ("alities", "al"), ("ality", "al"),
        ("izers", "ize"), ("iser", "ise"), ("izer", "ize"),
        ("erships", "er"), ("ership", "er"),
        ("ments", ""), ("ment", ""),
        ("nesses", ""), ("ness", ""),
        ("ities", ""), ("ity", ""),
        ("ives", "ive"),
        ("ings", ""), ("ing", ""),
        ("ries", "ry"), ("ies", "y"),
        ("ers", "er"),
        ("ists", "ist"),
        ("ance", ""), ("ence", ""),
        ("ises", "ise"), ("izes", "ize"),
        ("ates", "ate"), ("ated", "ate"),
        ("ical", "ic"), ("ics", "ic"),
        ("tion", ""), ("ons", ""),
        ("ses", "s"),
        ("ed", ""), ("ly", ""), ("al", ""), ("er", ""),
        ("s", ""),
    ]
    for suffix, replacement in suffixes_replacements:
        if len(w) > len(suffix) + 2 and w.endswith(suffix):
            w = w[: -len(suffix)] + replacement
            break
    return w


def extract_keywords(text: str) -> frozenset[str]:
    """Extract stemmed keywords from text, removing stop words.

    Args:
        text: Input text (question stem or spec point description).

    Returns:
        frozenset of stemmed lowercase keyword strings.
    """
    tokens = re.findall(r'[a-zA-Z][a-zA-Z0-9\-]{2,}', text.lower())
    keywords = frozenset(
        stem(t)
        for t in tokens
        if t not in STOP_WORDS and len(t) >= 3
    )
    return keywords


def keyword_overlap_score(
    question_kw: frozenset[str],
    spec_kw: frozenset[str],
) -> float:
    """Compute Jaccard-coefficient keyword overlap score.

    score = |A ∩ B| / |A ∪ B|

    Returns 0.0 if both sets are empty.
    """
    if not question_kw and not spec_kw:
        return 0.0
    union = question_kw | spec_kw
    if not union:
        return 0.0
    intersection = question_kw & spec_kw
    return len(intersection) / len(union)


# ---------------------------------------------------------------------------
# Main mapper class
# ---------------------------------------------------------------------------

class SpecMapper:
    """Maps questions to specification points using keyword overlap scoring.

    Args:
        db: SQLAlchemy Session (used to query SpecificationPoint records).
        auto_approve_threshold: Score threshold for auto-approval (default 0.85).
        top_n: Number of top candidates to return (default 5).
    """

    def __init__(
        self,
        db: Session,
        auto_approve_threshold: float = DEFAULT_AUTO_APPROVE_THRESHOLD,
        top_n: int = DEFAULT_TOP_N,
    ) -> None:
        self._db = db
        self.auto_approve_threshold = auto_approve_threshold
        self.top_n = top_n

    def map_question(
        self,
        question_stem: str,
        exam_board: str,
        subject: str,
        qualification_level: str,
        is_pre_reform: bool = False,
    ) -> SpecMappingResult:
        """Map a question to specification points.

        Algorithm:
        1. Extract keywords from question_stem.
        2. Load candidate spec points for this board/subject/level, filtered
           by spec_version (PreReform2017 only if is_pre_reform=True).
        3. For each spec point, compute keyword_overlap_score.
        4. Apply CODE_MENTION_BOOST if spec code appears in question text.
        5. Return top_n candidates sorted by score descending.
        6. Auto-approve if top score >= threshold; else require review.

        Args:
            question_stem: Text of the question.
            exam_board: ExamBoard value (e.g. "OCR", "AQA").
            subject: Subject name (e.g. "Economics", "Mathematics").
            qualification_level: QualificationLevel value (e.g. "GCSE", "A_LEVEL").
            is_pre_reform: If True, restrict to PreReform2017 spec points.

        Returns:
            SpecMappingResult with ranked candidates.
        """
        from app.models.specification import SpecificationPoint
        from app.models import SpecVersion

        question_kw = extract_keywords(question_stem or "")

        # Build DB filter
        spec_version_filter = []
        if is_pre_reform:
            # Pre-reform questions must only match pre-reform spec points
            spec_version_filter.append(
                SpecificationPoint.spec_version == SpecVersion.PRE_REFORM_2017.value
            )
        else:
            # Post-reform questions match Current and PostReform2017 but NOT PreReform
            spec_version_filter.append(
                SpecificationPoint.spec_version.in_([
                    SpecVersion.CURRENT.value,
                    SpecVersion.POST_REFORM_2017.value,
                ])
            )

        candidates_db = (
            self._db.query(SpecificationPoint)
            .filter(
                SpecificationPoint.exam_board == exam_board,
                SpecificationPoint.subject == subject,
                SpecificationPoint.qualification_level == qualification_level,
                SpecificationPoint.is_active.is_(True),
                *spec_version_filter,
            )
            .all()
        )

        if not candidates_db:
            logger.debug(
                "spec_mapper: no spec points found for %s/%s/%s (pre_reform=%s)",
                exam_board, subject, qualification_level, is_pre_reform,
            )
            return SpecMappingResult(
                candidates=[],
                auto_approved=False,
                requires_review=True,
            )

        # Score each candidate
        scored: list[tuple[float, SpecificationPoint]] = []
        for sp in candidates_db:
            spec_kw = extract_keywords(sp.description or "")
            base_score = keyword_overlap_score(question_kw, spec_kw)

            # Boost score if spec code explicitly mentioned in question text
            if sp.code and sp.code in (question_stem or ""):
                base_score = min(1.0, base_score * CODE_MENTION_BOOST)

            scored.append((base_score, sp))

        # Sort descending by score; filter out zero-score candidates
        scored.sort(key=lambda x: x[0], reverse=True)
        scored = [(s, sp) for s, sp in scored if s > 0.0]

        # Take top_n
        top = scored[: self.top_n]

        candidates = [
            SpecMappingCandidate(
                spec_point_id=sp.id,
                spec_point_code=sp.code,
                score=score,
            )
            for score, sp in top
        ]

        # Determine approval status
        top_score = candidates[0].score if candidates else 0.0
        auto_approved = top_score >= self.auto_approve_threshold
        requires_review = not auto_approved

        return SpecMappingResult(
            candidates=candidates,
            auto_approved=auto_approved,
            requires_review=requires_review,
        )

    def map_question_batch(
        self,
        questions: list[dict],
    ) -> list[SpecMappingResult]:
        """Map a batch of questions.

        Args:
            questions: List of dicts with keys:
                question_stem, exam_board, subject, qualification_level, is_pre_reform

        Returns:
            List of SpecMappingResult, one per question.
        """
        results = []
        for q in questions:
            result = self.map_question(
                question_stem=q.get("question_stem", ""),
                exam_board=q.get("exam_board", ""),
                subject=q.get("subject", ""),
                qualification_level=q.get("qualification_level", ""),
                is_pre_reform=q.get("is_pre_reform", False),
            )
            results.append(result)
        return results
