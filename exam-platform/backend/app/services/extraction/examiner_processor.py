"""
services/extraction/examiner_processor.py — Examiner report processor.

Extracts per-question insights from examiner report PDFs using a two-stage
algorithmic approach.  No AI/ML — pure regex and keyword matching.

Stage 1 — Per-question extraction:
  - Extract text from PDF.
  - Identify question-number section headers (same patterns as mark scheme pairer).
  - Accumulate commentary for each section.
  - Classify insight type by keyword matching.
  - Compute extraction confidence (ratio of structured to total content).

Stage 2 — Fallback (confidence < 0.4):
  - If the report is a free-text narrative without clear per-question structure,
    store the entire text in a ReferenceSupplement record linked to the paper.
  - Set fallback_used=True on the ReferenceDocument.
  - Do NOT create ExaminerInsight records.

Insight types (classified by keyword):
  - CommonError:      "common error", "frequent mistake", "often incorrect", etc.
  - Misconception:    "misconception", "confused", "incorrectly believed", etc.
  - ExaminerAdvice:   "advice", "teachers should", "candidates should", etc.
  - HighPerformance:  "high performing", "best answers", "stronger candidates", etc.
  - Other:            default when no keyword matches.

All extracted ExaminerInsightData objects start with review_status=PendingReview.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# Fallback confidence threshold per spec (clarification 4)
_FALLBACK_THRESHOLD = 0.4


# ---------------------------------------------------------------------------
# Insight type classification keywords
# ---------------------------------------------------------------------------

_INSIGHT_KEYWORDS: list[tuple[str, "InsightType"]] = []  # populated after import


def _build_keywords():
    """Build the keyword-to-InsightType mapping (deferred to avoid circular import)."""
    from app.models import InsightType
    return [
        # CommonError — first-priority match
        (
            r"\bcommon\s+error\b|\bfrequent\s+mistake\b|\boften\s+incorrect\b"
            r"|\bfrequently\s+lost\b|\bcommonly\s+confused\b|\blose\s+marks\b",
            InsightType.COMMON_ERROR,
        ),
        # Misconception
        (
            r"\bmisconception\b|\bconfused\b|\bincorrectly\s+believ\b"
            r"|\bfundamental\s+misunderstand\b|\berroneous\b",
            InsightType.MISCONCEPTION,
        ),
        # ExaminerAdvice
        (
            r"\badvice\b|\bteachers?\s+should\b|\bcandidates?\s+should\b"
            r"|\bencourage\b|\bpractis[e|ed]\b|\bemphasise\b|\bemphasize\b",
            InsightType.EXAMINER_ADVICE,
        ),
        # HighPerformance
        (
            r"\bhigh[\s-]?performing\b|\bbest\s+answers?\b|\bstronger\s+candidates?\b"
            r"|\bhighest[\s-]?achieving\b|\bexcellent\s+responses?\b",
            InsightType.HIGH_PERFORMANCE,
        ),
    ]


def classify_insight_type(text: str) -> "InsightType":
    """Classify an insight text into an InsightType using keyword matching.

    Args:
        text: Raw commentary text from the examiner report.

    Returns:
        InsightType enum value (Other if no keywords match).
    """
    from app.models import InsightType

    if not text:
        return InsightType.OTHER

    keywords = _build_keywords()
    for pattern, insight_type in keywords:
        if re.search(pattern, text, re.IGNORECASE):
            return insight_type

    return InsightType.OTHER


# ---------------------------------------------------------------------------
# Per-question commentary extraction
# ---------------------------------------------------------------------------

# Section header patterns — mirrors mark scheme pairer patterns
_Q_SECTION_RE = re.compile(
    r"^\s*(?:question\s+|q\s*)?(\d{1,2})"
    r"(?:\s*\(([a-z]{1,3}|[ivx]{1,5})\))?"
    r"\.?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Headers to skip
_SKIP_HEADERS = re.compile(
    r"^(?:examiner\s+report|marking\s+report|chief\s+examiner|principal\s+examiner"
    r"|section\s+[a-z]|part\s+[a-z0-9]|general\s+comments?|introduction"
    r"|overview|summary|total\s+marks?)\s*$",
    re.IGNORECASE,
)


def extract_question_commentary(text: str) -> dict[str, str]:
    """Extract per-question commentary sections from examiner report text.

    Recognises lines of the form "Question N" or bare "N" as section headers,
    then accumulates the following lines until the next header.

    Args:
        text: Raw text extracted from the examiner report PDF.

    Returns:
        Dict mapping normalised question numbers to their commentary text.
        Empty dict if no structured content is found.
    """
    if not text or not text.strip():
        return {}

    # Sanitise non-printable characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)

    sections: dict[str, list[str]] = {}
    current_key: Optional[str] = None

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        if _SKIP_HEADERS.match(stripped):
            current_key = None
            continue

        # Check for question header (standalone or inline)
        key, remainder = _detect_q_header(stripped)
        if key is not None:
            current_key = key
            if current_key not in sections:
                sections[current_key] = []
            if remainder:
                sections[current_key].append(remainder)
            continue

        if current_key is not None:
            sections[current_key].append(stripped)

    # Join and filter empty sections
    return {
        k: "\n".join(lines).strip()
        for k, lines in sections.items()
        if "\n".join(lines).strip()
    }


def _detect_q_header(line: str) -> tuple[Optional[str], str]:
    """Detect a question number header line.

    Returns (normalised_key, remainder_content) or (None, "").
    """
    m = re.match(
        r"^\s*(?:question\s+|q\s*)?(\d{1,2})"
        r"(?:\s*\(([a-z]{1,3}|[ivx]{1,5})\))?"
        r"\.?(?:\s{2,}|\s*$)(.*)?$",
        line,
        re.IGNORECASE,
    )
    if m:
        num = m.group(1)
        sub = (m.group(2) or "").lower()
        remainder = (m.group(3) or "").strip()
        key = num + sub if sub else num
        return key, remainder

    return None, ""


# ---------------------------------------------------------------------------
# Confidence scoring
# ---------------------------------------------------------------------------

def compute_extraction_confidence(text: str, commentary: dict[str, str]) -> float:
    """Estimate the quality of per-question extraction.

    Confidence is higher when:
    - Multiple question sections are found.
    - The proportion of text captured in sections is high.
    - Section content is substantive (not just one-liners).

    Returns a float in [0.0, 1.0].
    """
    if not text or not text.strip():
        return 0.0

    n_sections = len(commentary)
    if n_sections == 0:
        return 0.0

    # Proportion of total text that ended up in sections
    total_chars = len(text.replace("\n", "").replace(" ", ""))
    captured_chars = sum(
        len(v.replace("\n", "").replace(" ", ""))
        for v in commentary.values()
    )

    if total_chars == 0:
        return 0.0

    capture_ratio = min(captured_chars / total_chars, 1.0)

    # More sections = more structure
    section_score = min(n_sections / 5.0, 1.0)  # 5+ sections → max score

    # Average section length (longer sections more meaningful)
    avg_len = sum(len(v) for v in commentary.values()) / max(n_sections, 1)
    length_score = min(avg_len / 200.0, 1.0)  # 200+ chars per section → max

    confidence = (
        0.4 * capture_ratio
        + 0.3 * section_score
        + 0.3 * length_score
    )
    return round(min(confidence, 1.0), 4)


# ---------------------------------------------------------------------------
# ExaminerInsightData — in-memory representation
# ---------------------------------------------------------------------------

@dataclass
class ExaminerInsightData:
    """In-memory representation of a single extracted examiner insight.

    Before DB persistence, the processor creates these and returns them.
    The Celery task layer (or pair_and_persist) converts these to ORM records.

    Attributes:
        question_number:    Normalised question number string.
        insight_text:       Extracted commentary text.
        insight_type:       Classified InsightType.
        review_status:      Always PendingReview on creation.
        question_id:        Set when matched to a Question record (else None).
        source_resource_id: ID of the examiner report Resource.
    """

    question_number: str
    insight_text: str
    insight_type: "InsightType"
    review_status: "ReviewStatus" = field(default=None)  # type: ignore[assignment]
    question_id: Optional[int] = None
    source_resource_id: Optional[int] = None

    def __post_init__(self):
        if self.review_status is None:
            from app.models import ReviewStatus
            self.review_status = ReviewStatus.PENDING_REVIEW


# ---------------------------------------------------------------------------
# ExaminerProcessor — main orchestrator class
# ---------------------------------------------------------------------------

class ExaminerProcessor:
    """Orchestrates examiner report extraction with fallback.

    Attributes:
        fallback_threshold: Confidence below which full-document fallback triggers.
                            Per spec: 0.4.
    """

    def __init__(self, fallback_threshold: float = _FALLBACK_THRESHOLD) -> None:
        self.fallback_threshold = fallback_threshold

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_text(
        self,
        text: str,
        questions: list[dict],
        source_resource_id: Optional[int] = None,
    ) -> list[ExaminerInsightData]:
        """Extract ExaminerInsightData from report text.

        Args:
            text: Raw examiner report text.
            questions: List of dicts with keys: id, question_number.
            source_resource_id: Optional ID of the source Resource.

        Returns:
            List of ExaminerInsightData (may be empty if unstructured).
            Does NOT trigger fallback — see process_report() for that.
        """
        commentary = extract_question_commentary(text)

        # Build question number → id lookup
        q_lookup: dict[str, int] = {}
        for q in questions:
            num = (q.get("question_number") or "")
            if num:
                q_lookup[str(num).strip()] = q["id"]

        insights: list[ExaminerInsightData] = []
        for q_num, q_text in commentary.items():
            if not q_text.strip():
                continue

            insight_type = classify_insight_type(q_text)
            question_id = q_lookup.get(q_num)

            insights.append(ExaminerInsightData(
                question_number=q_num,
                insight_text=q_text,
                insight_type=insight_type,
                question_id=question_id,
                source_resource_id=source_resource_id,
            ))

        return insights

    def process_report(
        self,
        text: str,
        resource_id: int,
        questions: list[dict],
    ) -> dict:
        """Process report with fallback logic.

        Returns a summary dict:
        {
            "fallback_used": bool,
            "insights": list[ExaminerInsightData],
            "full_text": str | None,   # set when fallback_used=True
            "confidence": float,
            "resource_id": int,
        }
        """
        commentary = extract_question_commentary(text)
        confidence = compute_extraction_confidence(text, commentary)

        if confidence < self.fallback_threshold:
            logger.info(
                "Examiner report resource_id=%d confidence=%.3f < %.1f — using fallback",
                resource_id,
                confidence,
                self.fallback_threshold,
            )
            return {
                "fallback_used": True,
                "insights": [],
                "full_text": text,
                "confidence": confidence,
                "resource_id": resource_id,
            }

        insights = self.process_text(text, questions, source_resource_id=resource_id)
        logger.info(
            "Examiner report resource_id=%d confidence=%.3f — extracted %d insights",
            resource_id,
            confidence,
            len(insights),
        )
        return {
            "fallback_used": False,
            "insights": insights,
            "full_text": None,
            "confidence": confidence,
            "resource_id": resource_id,
        }

    def process_pdf(
        self,
        pdf_bytes: bytes,
        resource_id: int,
        questions: list[dict],
    ) -> dict:
        """Extract text from PDF and run process_report().

        Args:
            pdf_bytes: Raw bytes of the examiner report PDF.
            resource_id: ID of the source Resource record.
            questions: List of question dicts.

        Returns:
            Same summary dict as process_report().
        """
        text = _extract_text_from_pdf(pdf_bytes)
        return self.process_report(text=text, resource_id=resource_id, questions=questions)

    def persist_insights(
        self,
        insights: list[ExaminerInsightData],
        db,
    ) -> int:
        """Persist ExaminerInsightData objects to the database.

        Creates ExaminerInsight ORM records.

        Args:
            insights: List of ExaminerInsightData to persist.
            db: SQLAlchemy session.

        Returns:
            Number of records created.
        """
        from app.models.examiner_insight import ExaminerInsight

        created = 0
        for data in insights:
            if data.question_id is None:
                logger.debug(
                    "Skipping insight for q_num=%s — no matching question_id",
                    data.question_number,
                )
                continue

            record = ExaminerInsight(
                question_id=data.question_id,
                source_resource_id=data.source_resource_id,
                insight_text=data.insight_text,
                insight_type=data.insight_type.value,
                review_status=data.review_status.value,
            )
            db.add(record)
            created += 1

        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.error("DB commit failed during insight persistence: %s", exc)
            raise

        logger.info("Persisted %d ExaminerInsight records", created)
        return created

    def persist_fallback(
        self,
        resource_id: int,
        full_text: str,
        db,
        resource_group_id: Optional[int] = None,
    ) -> "ReferenceDocument":  # noqa: F821
        """Store the full examiner report as a ReferenceDocument with fallback_used=True.

        Args:
            resource_id: ID of the examiner report Resource.
            full_text: Full extracted text of the report.
            db: SQLAlchemy session.
            resource_group_id: Optional — not currently stored on ReferenceDocument.

        Returns:
            The created ReferenceDocument instance.
        """
        from app.models.reference_document import ReferenceDocument

        # Check if already exists for this resource
        existing = (
            db.query(ReferenceDocument)
            .filter(ReferenceDocument.resource_id == resource_id)
            .first()
        )

        if existing:
            existing.fallback_used = True
            existing.full_text = full_text
            db.commit()
            db.refresh(existing)
            logger.info(
                "Updated ReferenceDocument id=%d with fallback_used=True", existing.id
            )
            return existing

        ref_doc = ReferenceDocument(
            resource_id=resource_id,
            document_subtype="ExaminerReport",
            fallback_used=True,
            full_text=full_text,
        )
        db.add(ref_doc)
        db.commit()
        db.refresh(ref_doc)
        logger.info(
            "Created fallback ReferenceDocument id=%d for resource_id=%d",
            ref_doc.id,
            resource_id,
        )
        return ref_doc


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract all text from a PDF using pdfplumber."""
    try:
        import pdfplumber
        import io

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        return "\n".join(pages)
    except ImportError:
        logger.warning("pdfplumber not available — cannot extract examiner report text")
        return ""
    except Exception as exc:
        logger.error("PDF text extraction failed: %s", exc)
        return ""
