"""
services/extraction/mark_scheme_pairer.py — Mark scheme content extraction and pairing.

Algorithmically pairs mark scheme PDF content with Question records by
matching question numbers.  No AI/ML — pure regex and text heuristics.

Pipeline:
1.  extract_ms_sections(text) — split raw MS text into a dict keyed by
    normalised question number.
2.  match_sections_to_questions(sections, questions) — produce PairingResult
    list; set MarkSchemeStatus on each entry.
3.  MarkSchemePairer.pair_from_text() — orchestrate both steps and return results.
4.  pair_resource_group(ms_resource, questions, db, output_dir) — full pipeline:
    read PDF, extract, match, persist to DB, write extracted files.

Mark scheme structure assumptions (UK A-Level / GCSE):
- Question numbers appear at the start of a line, optionally preceded by
  whitespace, e.g. "1", "1.", "Q1", "Question 1".
- Sub-parts use "(a)", "(b)", "(i)" notation — normalised to "1a", "1i" etc.
- Mark allocations in brackets e.g. "[2 marks]", "(3)" — extracted but not
  required for pairing.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Question number normalisation
# ---------------------------------------------------------------------------

# Patterns for top-level question numbers
_TOP_NUM_RE = re.compile(
    r"^(?:question\s*|q\s*)?(\d{1,2})\.?$",
    re.IGNORECASE,
)

# Sub-part suffix patterns: (a), a, (i), i
_SUBPART_PAREN_RE = re.compile(r"\(([a-z]{1,3}|[ivx]{1,5})\)", re.IGNORECASE)

# Standalone sub-part (no leading number)
_STANDALONE_SUBPART_RE = re.compile(r"^\(([a-z]{1,3}|[ivx]{1,5})\)\.?$", re.IGNORECASE)


def normalise_question_number(raw: str) -> str:
    """Produce a canonical question number string for matching.

    Transformations:
    - Strip whitespace
    - Remove "Q" / "Question " prefix  → "1"
    - Collapse "(a)" suffix into letter → "1a"
    - Collapse "(i)" suffix into roman  → "1i"
    - Remove trailing dots

    Args:
        raw: Raw question number string (e.g. "Q1", "1(a)", "Question 3").

    Returns:
        Normalised string (e.g. "1", "1a", "3").
    """
    s = raw.strip()

    # Handle standalone sub-part like "(a)", "(i)"
    m = _STANDALONE_SUBPART_RE.match(s)
    if m:
        return m.group(1).lower()

    # Extract sub-part suffix first
    sub_match = _SUBPART_PAREN_RE.search(s)
    sub_suffix = sub_match.group(1).lower() if sub_match else ""
    if sub_match:
        s = s[: sub_match.start()]

    # Remove "Question " or "Q" prefix
    s = re.sub(r"^(?:question\s+|q\s*)", "", s.strip(), flags=re.IGNORECASE)

    # Remove trailing dot
    s = s.rstrip(".").strip()

    # Also handle trailing letter directly attached: "1a" → base="1", suffix="a"
    if not sub_suffix:
        letter_match = re.match(r"^(\d{1,2})([a-z])$", s, re.IGNORECASE)
        if letter_match:
            return letter_match.group(1) + letter_match.group(2).lower()

    result = s.lower() if sub_suffix else s
    if sub_suffix:
        return result + sub_suffix
    return s


# ---------------------------------------------------------------------------
# Section extraction
# ---------------------------------------------------------------------------

# Line patterns that signal a new question/sub-part in a mark scheme
_MS_SECTION_RE = re.compile(
    r"^\s*"
    r"(?:question\s+|q\s*)?(\d{1,2})"          # leading number (required)
    r"(?:\s*\(([a-z]{1,3}|[ivx]{1,5})\))?"     # optional paren sub-part
    r"(?:\s*\(([ivx]{1,5})\))?"                 # optional second paren sub-sub-part
    r"\.?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Inline question reference in mark scheme: "1(a)", "1a", "Q2"
_INLINE_Q_RE = re.compile(
    r"^\s*(?:question\s+|q\s*)?(\d{1,2})"
    r"(?:\s*[\(\s]([a-z]{1,3}|[ivx]{1,5})[\)\s])?"
    r"\.?\s",
    re.IGNORECASE,
)

# Header lines to skip
_SKIP_HEADERS = re.compile(
    r"^(?:mark\s*scheme|marking\s*guidance|marking\s*instructions?|"
    r"principal\s*examiner|total\s*marks?|section\s+[a-z]|part\s+[a-z0-9])\s*$",
    re.IGNORECASE,
)


def extract_ms_sections(text: str) -> dict[str, str]:
    """Extract per-question sections from raw mark scheme text.

    Uses a line-by-line scan.  Handles two formats:

    Format A — question number on its own line:
        1
        Award 1 mark for ...

    Format B — question number at start of a content line:
        1   The process is called photosynthesis.  [1 mark]

    Format C — "Question N" prefix:
        Question 1
        Answer text here

    Keys are normalised question numbers (e.g. "1", "2a", "3i").
    Values are the accumulated text for that section.

    Returns an empty dict if no structured content is found.
    """
    if not text or not text.strip():
        return {}

    # Sanitise non-printable characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)

    sections: dict[str, list[str]] = {}
    current_key: Optional[str] = None

    lines = text.splitlines()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Skip known header lines
        if _SKIP_HEADERS.match(stripped):
            current_key = None
            continue

        # Try to detect a question number — either standalone or inline prefix
        key, remainder = _detect_section_header_with_remainder(stripped)
        if key is not None:
            current_key = key
            if current_key not in sections:
                sections[current_key] = []
            # If there is content on the same line after the number, add it
            if remainder:
                sections[current_key].append(remainder)
            continue

        # Accumulate content under current key
        if current_key is not None:
            sections[current_key].append(stripped)
        # else: content before first recognised question — skip

    # Convert lists to joined strings, dropping empty sections
    result: dict[str, str] = {}
    for key, lines_list in sections.items():
        joined = "\n".join(lines_list).strip()
        if joined:
            result[key] = joined

    return result


def _detect_section_header_with_remainder(line: str) -> tuple[Optional[str], str]:
    """Return (normalised_question_number, remainder_text) if line starts with a question number.

    Handles two forms:
    - Standalone: "1", "2.", "Q3", "Question 4", "1(a)"  → ("1", "")
    - Inline prefix: "1   Some content here"  → ("1", "Some content here")

    Returns (None, "") if line does not start with a recognisable question number.
    """
    # Pattern: optional Q/Question prefix, 1-2 digit number, optional sub-parts,
    # followed by EITHER end-of-line OR whitespace+content
    inline = re.match(
        r"^\s*(?:question\s+|q\s*)?(\d{1,2})"
        r"(?:\s*\(([a-z]{1,3}|[ivx]{1,5})\))?"
        r"(?:\s*\(([ivx]{1,5})\))?"
        r"\.?(?:\s{2,}|\s*$)(.*)?$",
        line,
        re.IGNORECASE,
    )
    if inline:
        num = inline.group(1)
        sub1 = (inline.group(2) or "").lower()
        sub2 = (inline.group(3) or "").lower()
        remainder = (inline.group(4) or "").strip()
        key = num
        if sub1:
            key += sub1
        if sub2:
            key += sub2
        return key, remainder

    # Standalone sub-part: "(a)", "(i)"
    standalone = re.match(
        r"^\s*\(([a-z]{1,3}|[ivx]{1,5})\)\s*\.?\s*$",
        line,
        re.IGNORECASE,
    )
    if standalone:
        return standalone.group(1).lower(), ""

    # Sub-part inline: "(a)  Some text"
    sub_inline = re.match(
        r"^\s*\(([a-z]{1,3}|[ivx]{1,5})\)\.?\s{1,}(.+)$",
        line,
        re.IGNORECASE,
    )
    if sub_inline:
        return sub_inline.group(1).lower(), sub_inline.group(2).strip()

    return None, ""


# ---------------------------------------------------------------------------
# PairingResult
# ---------------------------------------------------------------------------

@dataclass
class PairingResult:
    """Outcome of pairing a single MS section with a Question.

    Attributes:
        question_id: ID of the matched Question record (None for unmatched MS sections).
        question_number: Normalised question number string.
        matched_content: Extracted mark scheme text for this question.
        status: MarkSchemeStatus enum value.
        confidence: Confidence of the match, 0.0–1.0.
    """

    question_id: Optional[int]
    question_number: str
    matched_content: Optional[str]
    status: "MarkSchemeStatus"  # noqa: F821 — imported at runtime
    confidence: float = 1.0
    is_unmatched_section: bool = False  # True if MS section has no corresponding question


# ---------------------------------------------------------------------------
# Section-to-question matching
# ---------------------------------------------------------------------------

def match_sections_to_questions(
    sections: dict[str, str],
    questions: list[dict],
) -> list[PairingResult]:
    """Match extracted MS sections to question dicts by normalised question number.

    Args:
        sections: Dict of {normalised_q_num: ms_text} from extract_ms_sections().
        questions: List of dicts with keys: id, question_number, mark_scheme_content.

    Returns:
        List of PairingResult — one per question (Paired/NoPairFound) plus one
        per unmatched MS section (question_id=None, is_unmatched_section=True).
    """
    from app.models import MarkSchemeStatus

    results: list[PairingResult] = []

    # Build a lookup of normalised section keys
    normalised_sections: dict[str, str] = {
        normalise_question_number(k): v
        for k, v in sections.items()
    }

    # Track which MS sections were consumed
    consumed_keys: set[str] = set()

    for q in questions:
        raw_num = q.get("question_number") or ""
        if raw_num is None or raw_num == "":
            # Question has no number — cannot pair
            results.append(PairingResult(
                question_id=q.get("id"),
                question_number="",
                matched_content=None,
                status=MarkSchemeStatus.NO_PAIR_FOUND,
                confidence=0.0,
            ))
            continue

        norm = normalise_question_number(str(raw_num))

        if norm in normalised_sections:
            content = normalised_sections[norm]
            consumed_keys.add(norm)
            results.append(PairingResult(
                question_id=q.get("id"),
                question_number=norm,
                matched_content=content,
                status=MarkSchemeStatus.PAIRED,
                confidence=_score_match_confidence(norm, content),
            ))
        else:
            # Try partial match: e.g., question "1a" might be under "1" in MS
            parent_key = re.match(r"^(\d{1,2})", norm)
            partial_match: Optional[str] = None
            if parent_key:
                parent = parent_key.group(1)
                if parent in normalised_sections and parent not in consumed_keys:
                    partial_match = parent

            if partial_match:
                content = normalised_sections[partial_match]
                consumed_keys.add(partial_match)
                results.append(PairingResult(
                    question_id=q.get("id"),
                    question_number=norm,
                    matched_content=content,
                    status=MarkSchemeStatus.PAIRED,
                    confidence=0.7,  # Partial match — lower confidence
                ))
            else:
                results.append(PairingResult(
                    question_id=q.get("id"),
                    question_number=norm,
                    matched_content=None,
                    status=MarkSchemeStatus.NO_PAIR_FOUND,
                    confidence=0.0,
                ))

    # Emit unmatched MS sections (sections with no corresponding question)
    for norm_key, content in normalised_sections.items():
        if norm_key not in consumed_keys:
            results.append(PairingResult(
                question_id=None,
                question_number=norm_key,
                matched_content=content,
                status=MarkSchemeStatus.NO_PAIR_FOUND,
                confidence=0.0,
                is_unmatched_section=True,
            ))

    return results


def _score_match_confidence(q_num: str, content: str) -> float:
    """Score the confidence of a paired match.

    Higher confidence when:
    - Content is non-trivial length (> 20 chars)
    - Contains mark-related keywords
    """
    if not content:
        return 0.5

    score = 0.6
    if len(content) > 20:
        score += 0.1
    if len(content) > 100:
        score += 0.1
    mark_kw = re.search(r"\bmarks?\b|\baward\b|\baccept\b|\ballow\b", content, re.IGNORECASE)
    if mark_kw:
        score += 0.2
    return min(score, 1.0)


# ---------------------------------------------------------------------------
# MarkSchemePairer — orchestrator class
# ---------------------------------------------------------------------------

class MarkSchemePairer:
    """Orchestrates mark scheme extraction and pairing.

    Usage (no DB — using text directly):
        pairer = MarkSchemePairer()
        results = pairer.pair_from_text(ms_text, question_dicts)

    Usage (with DB and PDF bytes):
        pairer = MarkSchemePairer()
        results = pairer.pair_from_pdf(pdf_bytes, question_dicts)
    """

    def __init__(self) -> None:
        pass

    def pair_from_text(
        self,
        ms_text: str,
        questions: list[dict],
    ) -> list[PairingResult]:
        """Pair mark scheme text with questions.

        Args:
            ms_text: Raw text extracted from the mark scheme PDF.
            questions: List of dicts with keys: id, question_number, mark_scheme_content.

        Returns:
            List of PairingResult objects.
        """
        sections = extract_ms_sections(ms_text)
        return match_sections_to_questions(sections, questions)

    def pair_from_pdf(
        self,
        pdf_bytes: bytes,
        questions: list[dict],
    ) -> list[PairingResult]:
        """Extract text from PDF and pair with questions.

        Args:
            pdf_bytes: Raw bytes of the mark scheme PDF.
            questions: List of question dicts.

        Returns:
            List of PairingResult objects.
        """
        text = _extract_text_from_pdf(pdf_bytes)
        return self.pair_from_text(text, questions)

    def pair_and_persist(
        self,
        ms_resource_id: int,
        pdf_bytes: bytes,
        questions: list,  # SQLAlchemy Question ORM objects
        db,               # SQLAlchemy session
        output_dir: Optional[Path] = None,
    ) -> dict:
        """Full pipeline: extract, pair, persist to DB, write files.

        Updates Question.mark_scheme_content and Question.mark_scheme_status
        for each matched question.

        Args:
            ms_resource_id: ID of the mark scheme Resource record.
            pdf_bytes: Raw bytes of the mark scheme PDF.
            questions: List of Question ORM objects from the same ResourceGroup.
            db: SQLAlchemy session.
            output_dir: Optional directory for writing extracted JSON files.

        Returns:
            Summary dict with paired_count, no_pair_count, unmatched_sections.
        """
        from app.models import MarkSchemeStatus

        question_dicts = [
            {
                "id": q.id,
                "question_number": q.question_number,
                "mark_scheme_content": q.mark_scheme_content,
            }
            for q in questions
        ]

        results = self.pair_from_pdf(pdf_bytes, question_dicts)

        paired_count = 0
        no_pair_count = 0
        unmatched_sections = 0

        # Build question ID lookup
        q_by_id = {q.id: q for q in questions}

        for r in results:
            if r.is_unmatched_section:
                unmatched_sections += 1
                logger.debug(
                    "Unmatched MS section: q_num=%s (no corresponding question)",
                    r.question_number,
                )
                continue

            question = q_by_id.get(r.question_id)
            if question is None:
                continue

            question.mark_scheme_status = r.status.value
            if r.status == MarkSchemeStatus.PAIRED:
                question.mark_scheme_content = {
                    "text": r.matched_content,
                    "source_resource_id": ms_resource_id,
                    "confidence": r.confidence,
                }
                paired_count += 1

                # Optionally write to disk
                if output_dir:
                    _write_extracted_content(
                        output_dir=Path(output_dir),
                        question_id=r.question_id,
                        content={
                            "question_number": r.question_number,
                            "mark_scheme_text": r.matched_content,
                            "source_resource_id": ms_resource_id,
                            "confidence": r.confidence,
                        },
                    )
            else:
                no_pair_count += 1

        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.error("DB commit failed during mark scheme pairing: %s", exc)
            raise

        logger.info(
            "Mark scheme pairing complete: paired=%d no_pair=%d unmatched_sections=%d",
            paired_count,
            no_pair_count,
            unmatched_sections,
        )

        return {
            "paired_count": paired_count,
            "no_pair_count": no_pair_count,
            "unmatched_sections": unmatched_sections,
            "total_questions": len(questions),
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract all text from a PDF using pdfplumber.

    Falls back to empty string if pdfplumber is unavailable or extraction fails.
    """
    try:
        import pdfplumber
        import io

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages = []
            for page in pdf.pages:
                text = page.extract_text() or ""
                pages.append(text)
        return "\n".join(pages)
    except ImportError:
        logger.warning("pdfplumber not available — cannot extract MS text from PDF")
        return ""
    except Exception as exc:
        logger.error("PDF text extraction failed: %s", exc)
        return ""


def _write_extracted_content(
    output_dir: Path,
    question_id: int,
    content: dict,
) -> None:
    """Write extracted MS content JSON to disk under mark_schemes/extracted/.

    Args:
        output_dir: Root output directory (e.g. /exam-platform-data/mark_schemes/extracted/).
        question_id: Question ID (used as subdirectory name).
        content: Dict to serialise as JSON.
    """
    try:
        dest = output_dir / str(question_id)
        dest.mkdir(parents=True, exist_ok=True)
        out_file = dest / "mark_scheme.json"
        with open(out_file, "w", encoding="utf-8") as fh:
            json.dump(content, fh, indent=2, ensure_ascii=False)
        logger.debug("Wrote mark scheme content to %s", out_file)
    except Exception as exc:
        logger.warning("Failed to write MS content file for question %d: %s", question_id, exc)
