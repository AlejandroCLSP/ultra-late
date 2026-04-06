"""
app/services/crawler/metadata_extractor.py — Metadata extraction service.

Extracts document metadata from:
  1. Filename — board-specific regex patterns for AQA and OCR
  2. PDF content — pdfplumber reads first two pages for subject, board,
     copyright year, reference supplement markers
  3. URL — domain and path analysis for board/filename identification

All extraction is purely algorithmic (regex, string matching, heuristics).
No AI or ML models are used.

Confidence scoring:
  Each extracted metadata field is weighted. A complete set of required
  fields yields confidence 1.0; missing fields proportionally reduce it.

Required fields for confidence calculation:
  - exam_board (weight 2)
  - subject_code (weight 2)
  - document_type (weight 2)
  - year (weight 2)
  - session (weight 1)

Optional fields that do not affect confidence:
  - tier, component, region
"""

from __future__ import annotations

import io
import logging
import re
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Field weights for confidence scoring
# ---------------------------------------------------------------------------

_REQUIRED_FIELDS = {
    "exam_board": 2,
    "subject_code": 2,
    "document_type": 2,
    "year": 2,
    "session": 1,
}

_MAX_CONFIDENCE_SCORE = sum(_REQUIRED_FIELDS.values())  # 9


# ---------------------------------------------------------------------------
# AQA filename regex patterns
# ---------------------------------------------------------------------------

# Standard AQA filename: AQA-{code}-{type}-{session}{year}.PDF
# e.g. AQA-74071-QP-JUN23.PDF  or  AQA-84611H-QP-JUN2023.PDF
_AQA_FILENAME_RE = re.compile(
    r"""
    ^AQA-                          # board prefix
    (?P<code>[0-9]{4,6}[FH]?)     # subject code, optional tier suffix
    -
    (?P<doc_type>[A-Z]{2,4})      # document type abbreviation
    -
    (?P<session>JUN|JAN|NOV|OCT|MAR|SPECIMEN|SPEC)  # session
    (?P<year>\d{2,4})             # year (2 or 4 digits)
    (?:v\d)?                      # optional version suffix
    \.pdf$                        # extension
    """,
    re.VERBOSE | re.IGNORECASE,
)

_AQA_DOC_TYPE_MAP = {
    "QP": "PastPaper",
    "MS": "MarkScheme",
    "ER": "ExaminerReport",   # legacy abbreviation (e.g. older AQA docs)
    "WRE": "ExaminerReport",  # current AQA abbreviation (Written Report Examiner)
    "ENR": "ExaminerReport",  # alternate legacy abbreviation
    "INS": "PastPaper",       # insert pages are part of the question paper
    "FS": "ReferenceSupplement",  # formula sheet
    "SPECIMEN": "SpecimenPaper",
    "SPEC": "SpecimenPaper",
}

_AQA_SESSION_MAP = {
    "JUN": "MayJune",
    "JAN": "January",
    "NOV": "OctoberNovember",
    "OCT": "OctoberNovember",
    "MAR": "January",
    "SPECIMEN": "Specimen",
    "SPEC": "Specimen",
}


# ---------------------------------------------------------------------------
# OCR filename regex patterns
# ---------------------------------------------------------------------------

# Standard OCR filename: H557-01-QP-Jun23.pdf  or  J560-01-MS-Jun23.pdf
_OCR_FILENAME_RE = re.compile(
    r"""
    ^(?P<code>[A-Z][0-9]{3,4})    # qualification code
    (?:-(?P<component>\d{2}))?     # optional component number
    -
    (?P<doc_type>QP|MS|ER|INS|FS)  # document type
    -
    (?P<session>Jun|Jan|Nov|Oct|Mar|Specimen|Spec)  # session
    (?P<year>\d{2,4})?            # optional year
    \.pdf$                        # extension
    """,
    re.VERBOSE | re.IGNORECASE,
)

_OCR_DOC_TYPE_MAP = {
    "QP": "PastPaper",
    "MS": "MarkScheme",
    "ER": "ExaminerReport",
    "INS": "PastPaper",
    "FS": "ReferenceSupplement",
}

# OCR descriptive filenames from their website: {id}-{descriptive-name}.pdf
# e.g. 726390-examiners-report-algorithms-and-programming.pdf
#      703780-question-paper-computer-systems.pdf
#      703953-mark-scheme-computer-systems.pdf
_OCR_DESCRIPTIVE_RE = re.compile(
    r"^(?P<id>\d{5,7})-(?P<desc>.+)\.pdf$",
    re.IGNORECASE,
)

_OCR_DESCRIPTIVE_TYPE_MAP = {
    "question-paper": "PastPaper",
    "mark-scheme": "MarkScheme",
    "examiners-report": "ExaminerReport",
    "examiner-report": "ExaminerReport",
    "moderators-report": "ExaminerReport",
    "insert": "PastPaper",
    "pre-release": "ReferenceSupplement",
    "data-booklet": "ReferenceSupplement",
    "formula-sheet": "ReferenceSupplement",
}

# Map OCR descriptive subject names to subject codes
_OCR_SUBJECT_NAME_MAP = {
    "computer-systems": ("Computer Science", "J277"),
    "computational-thinking-algorithms-and-programming": ("Computer Science", "J277"),
    "algorithms-and-programming": ("Computer Science", "H446"),
    "computing-principles": ("Computer Science", "H446"),
    "introduction-to-economics": ("Economics", "J205"),
    "national-and-international-economics": ("Economics", "H460"),
    "microeconomics": ("Economics", "H460"),
    "macroeconomics": ("Economics", "H460"),
}

_OCR_SESSION_MAP = {
    "JUN": "MayJune",
    "JAN": "January",
    "NOV": "OctoberNovember",
    "OCT": "OctoberNovember",
    "MAR": "January",
    "SPECIMEN": "Specimen",
    "SPEC": "Specimen",
}


# ---------------------------------------------------------------------------
# Board domain lookup
# ---------------------------------------------------------------------------

_DOMAIN_BOARD_MAP = {
    "aqa.org.uk": "AQA",
    "filestore.aqa.org.uk": "AQA",
    "ocr.org.uk": "OCR",
    "www.ocr.org.uk": "OCR",
}

# Keywords that signal a reference supplement
_SUPPLEMENT_FILENAME_KEYWORDS = (
    "formula", "formulae", "data-booklet", "data_booklet", "databooklet",
    "periodic-table", "periodic_table", "periodictable", "-fs-", "_fs_",
    "reference", "insert",
)

_SUPPLEMENT_CONTENT_KEYWORDS = (
    "formula sheet",
    "formulae sheet",
    "data booklet",
    "periodic table",
    "reference sheet",
    "equations sheet",
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_year(raw: str) -> int | None:
    """Convert 2-digit or 4-digit year string to integer."""
    if not raw:
        return None
    try:
        y = int(raw)
        if y < 100:
            # Two-digit: assume 2000s
            y += 2000
        return y
    except ValueError:
        return None


def _normalise_subject_code_aqa(code: str) -> str:
    """Convert 5-digit AQA code to NNNN/N format, stripping tier suffix."""
    # Strip tier suffix (F or H)
    digits = re.sub(r"[FH]$", "", code.upper())
    if len(digits) == 5:
        return f"{digits[:4]}/{digits[4]}"
    return digits


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_from_filename(filename: str, board: str) -> dict[str, Any]:
    """Extract document metadata from a PDF filename.

    Applies board-specific regex patterns. Returns a dict of metadata fields.
    Always includes exam_board; other fields present only when detected.

    Args:
        filename: The original PDF filename (basename only).
        board: Board identifier, e.g. "aqa" or "ocr" (case-insensitive).

    Returns:
        Dict of metadata fields. Missing fields are absent (not None).
    """
    board_lower = board.lower()
    fname = filename.strip()

    meta: dict[str, Any] = {
        "exam_board": board.upper(),
    }

    if board_lower == "aqa":
        m = _AQA_FILENAME_RE.match(fname)
        if m:
            code = m.group("code")
            doc_abbr = m.group("doc_type").upper()
            session_raw = m.group("session").upper()
            year_raw = m.group("year")

            meta["subject_code"] = _normalise_subject_code_aqa(code)
            meta["document_type"] = _AQA_DOC_TYPE_MAP.get(doc_abbr, "PastPaper")
            meta["session"] = _AQA_SESSION_MAP.get(session_raw, session_raw)
            meta["year"] = _parse_year(year_raw)

            # Tier detection from code suffix
            if code.upper().endswith("F"):
                meta["tier"] = "Foundation"
            elif code.upper().endswith("H"):
                meta["tier"] = "Higher"

    elif board_lower == "ocr":
        # Try structured filename first (H557-01-QP-Jun23.pdf)
        m = _OCR_FILENAME_RE.match(fname)
        if m:
            doc_abbr = m.group("doc_type").upper()
            session_raw = m.group("session").upper()
            year_raw = m.group("year") or ""
            component = m.group("component")

            meta["subject_code"] = m.group("code").upper()
            meta["document_type"] = _OCR_DOC_TYPE_MAP.get(doc_abbr, "PastPaper")
            meta["session"] = _OCR_SESSION_MAP.get(session_raw, session_raw)

            if year_raw:
                meta["year"] = _parse_year(year_raw)
            if session_raw in ("SPECIMEN", "SPEC"):
                meta["document_type"] = "SpecimenPaper"
                meta["session"] = "Specimen"

            if component:
                meta["component"] = component
        else:
            # Try descriptive filename (726390-question-paper-computer-systems.pdf)
            dm = _OCR_DESCRIPTIVE_RE.match(fname)
            if dm:
                desc = dm.group("desc").lower()

                # Detect document type from descriptive prefix
                for type_key, type_val in _OCR_DESCRIPTIVE_TYPE_MAP.items():
                    if desc.startswith(type_key):
                        meta["document_type"] = type_val
                        # Remove the type prefix to get subject part
                        subject_part = desc[len(type_key):].strip("-")
                        break
                else:
                    subject_part = desc

                # Detect subject from remaining descriptive name
                for subj_key, (subj_name, subj_code) in _OCR_SUBJECT_NAME_MAP.items():
                    if subj_key in subject_part or subj_key in desc:
                        meta["subject"] = subj_name
                        meta["subject_code"] = subj_code
                        break

                # Try to detect if post-exam correction version
                if "post-exam-correction" in desc:
                    meta["is_correction"] = True

    return meta


def extract_from_content(pdf_bytes: bytes) -> dict[str, Any]:
    """Extract metadata from the first two pages of a PDF.

    Uses pdfplumber to read text. Extracts:
      - board: "AQA" or "OCR" from board name text on page 1
      - subject: best-guess subject name from heading text
      - copyright_year: integer year from copyright notice
      - is_reference_supplement: True if formula/data sheet detected

    Args:
        pdf_bytes: Raw bytes of the PDF file.

    Returns:
        Dict of extracted metadata fields.
    """
    import pdfplumber

    meta: dict[str, Any] = {}

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            page_texts = []
            for page in pdf.pages[:2]:
                text = page.extract_text() or ""
                page_texts.append(text)

            combined = "\n".join(page_texts)

            # Board detection
            if re.search(r"\bAssessment and Qualifications Alliance\b", combined, re.IGNORECASE):
                meta["board"] = "AQA"
            elif re.search(r"\bAQA\b", combined):
                meta["board"] = "AQA"
            elif re.search(r"\bOxford Cambridge and RSA\b", combined, re.IGNORECASE):
                meta["board"] = "OCR"
            elif re.search(r"\bOCR\b", combined):
                meta["board"] = "OCR"

            # Subject extraction — first non-empty line not matching board/year
            for line in combined.splitlines():
                line = line.strip()
                if not line:
                    continue
                # Skip lines that are just year numbers, board names, or codes
                if re.fullmatch(r"\d{4}", line):
                    continue
                if line in ("AQA", "OCR"):
                    continue
                if re.search(r"(A.?level|GCSE|AS.?level|A2)", line, re.IGNORECASE):
                    meta["subject"] = line
                    break

            # Copyright year
            m = re.search(r"Copyright\s*[©]\s*(\d{4})", combined, re.IGNORECASE)
            if m:
                meta["copyright_year"] = int(m.group(1))

            # Reference supplement detection from content
            for kw in _SUPPLEMENT_CONTENT_KEYWORDS:
                if kw.lower() in combined.lower():
                    meta["is_reference_supplement"] = True
                    break

    except Exception as exc:
        logger.warning("Failed to extract metadata from PDF content: %s", exc)

    return meta


def detect_reference_supplement(pdf_bytes: bytes, filename: str) -> bool:
    """Determine whether a PDF is a reference supplement (formula sheet, data booklet, etc.).

    Uses both filename keyword matching and content analysis.

    Args:
        pdf_bytes: Raw bytes of the PDF file.
        filename: Original filename.

    Returns:
        True if the document appears to be a reference supplement.
    """
    fname_lower = filename.lower()

    # Filename keyword check
    for kw in _SUPPLEMENT_FILENAME_KEYWORDS:
        if kw in fname_lower:
            return True

    # Content check
    content_meta = extract_from_content(pdf_bytes)
    return content_meta.get("is_reference_supplement", False)


def extract_from_url(url: str) -> dict[str, Any]:
    """Extract metadata from a URL (domain and path analysis).

    Args:
        url: Absolute URL to a PDF document.

    Returns:
        Dict of metadata fields extracted from the URL.
    """
    meta: dict[str, Any] = {}

    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        path = parsed.path

        # Board from domain
        for domain_key, board in _DOMAIN_BOARD_MAP.items():
            if domain.endswith(domain_key):
                meta["exam_board"] = board
                break

        # Filename from path
        if path:
            parts = path.rstrip("/").split("/")
            if parts:
                fname = parts[-1]
                if fname.lower().endswith(".pdf"):
                    meta["filename"] = fname

    except Exception as exc:
        logger.debug("Could not extract metadata from URL %s: %s", url, exc)

    return meta


def compute_confidence(metadata: dict[str, Any]) -> float:
    """Compute a confidence score [0.0, 1.0] for extracted metadata.

    Weights required fields; optional fields do not affect score.

    Args:
        metadata: Dict of extracted metadata fields.

    Returns:
        Float in [0.0, 1.0]. 1.0 means all required fields are present.
    """
    if not metadata:
        return 0.0

    score = 0
    for field, weight in _REQUIRED_FIELDS.items():
        if metadata.get(field):
            score += weight

    return round(score / _MAX_CONFIDENCE_SCORE, 4)


def detect_pre_reform(year: int | None) -> bool:
    """Determine whether a paper is pre-2017 curriculum reform.

    The 2017 A-level reforms changed specifications significantly.
    Papers from 2016 and earlier use the old specification structure.

    Args:
        year: Publication year as integer.

    Returns:
        True if year < 2017, False otherwise.
    """
    if year is None:
        return False
    return year < 2017
