"""
app/services/crawler/url_patterns.py — Compiled URL regex constants per board.

This module provides compiled regex patterns for URL classification,
resource type detection, and soft-auth indicator detection.

Used by:
  - aqa_adapter.py
  - ocr_adapter.py
  - crawl_tasks.py (for URL-level filtering)

Edge cases documented in:
  spec/20260403-pdf-exam-collector/research/crawl-edge-cases.md

Last updated: 2026-04-03 (T042)
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# AQA URL patterns
# ---------------------------------------------------------------------------

# AQA past-papers landing page (subject-level)
# Handles both old (/past-papers/) and new (/past-papers-and-mark-schemes) formats
AQA_LANDING_PAGE_RE = re.compile(
    r"https?://(?:www\.)?aqa\.org\.uk"
    r"/subjects/[^/]+"
    r"(?:/[^/]+)?"       # optional level (a-level, gcse)
    r"(?:/[^/]+)?"       # optional code (mathematics-7357)
    r"/past-papers(?:-and-mark-schemes)?/?",
    re.IGNORECASE,
)

# AQA PDF download URL (filestore domain)
AQA_PDF_DOWNLOAD_RE = re.compile(
    r"https?://filestore\.aqa\.org\.uk/"
    r"(?:resources/)?(?:sample-papers/)?(?:\d{4}/)?"  # optional year subdir
    r"[^/?#]+\.pdf",
    re.IGNORECASE,
)

# AQA pagination: ?page=N
AQA_PAGINATION_RE = re.compile(
    r"[?&]page=(\d+)",
    re.IGNORECASE,
)

# AQA filename: AQA-{CODE}-{TYPE}-{SESSION}{YEAR}.PDF
AQA_FILENAME_RE = re.compile(
    r"""
    ^AQA-
    (?P<code>[0-9]{4,6}[FH]?)
    -
    (?P<doc_type>[A-Z]{2,4})
    -
    (?P<session>JUN|JAN|NOV|OCT|MAR|SPECIMEN|SPEC)
    (?P<year>\d{2,4})
    (?:v\d)?
    \.pdf$
    """,
    re.VERBOSE | re.IGNORECASE,
)

# AQA document type codes
AQA_DOC_TYPE_CODES: dict[str, str] = {
    "QP": "PastPaper",
    "MS": "MarkScheme",
    "ENR": "ExaminerReport",
    "ER": "ExaminerReport",
    "INS": "PastPaper",
    "FS": "ReferenceSupplement",
    "SQP": "SpecimenPaper",
    "SPECIMEN": "SpecimenPaper",
    "SPEC": "SpecimenPaper",
}

# AQA session codes
AQA_SESSION_CODES: dict[str, str] = {
    "JUN": "MayJune",
    "JAN": "January",
    "NOV": "OctoberNovember",
    "OCT": "OctoberNovember",
    "MAR": "January",
    "SPECIMEN": "Specimen",
    "SPEC": "Specimen",
}


# ---------------------------------------------------------------------------
# OCR URL patterns
# ---------------------------------------------------------------------------

# OCR qualification landing page
OCR_LANDING_PAGE_RE = re.compile(
    r"https?://(?:www\.)?ocr\.org\.uk"
    r"/qualifications/"
    r"(?:as-and-a-level|gcse|a-level|as-level)/"
    r"[^/?#]+",
    re.IGNORECASE,
)

# OCR PDF download URL (Images or documents directory)
OCR_PDF_DOWNLOAD_RE = re.compile(
    r"https?://(?:www\.)?ocr\.org\.uk/"
    r"(?:Images|documents)/"
    r"[^/?#]+\.pdf",
    re.IGNORECASE,
)

# OCR filename: {QUALCODE}-{COMPONENT}-{TYPE}-{Session}{Year}.pdf
OCR_FILENAME_RE = re.compile(
    r"""
    ^(?P<code>[A-Z][0-9]{3,4})
    (?:-(?P<component>\d{2}))?
    -
    (?P<doc_type>QP|MS|ER|INS|FS)
    -
    (?P<session>Jun|Jan|Nov|Oct|Mar|Specimen|Spec)
    (?P<year>\d{2,4})?
    \.pdf$
    """,
    re.VERBOSE | re.IGNORECASE,
)

# OCR document type codes
OCR_DOC_TYPE_CODES: dict[str, str] = {
    "QP": "PastPaper",
    "MS": "MarkScheme",
    "ER": "ExaminerReport",
    "INS": "PastPaper",
    "FS": "ReferenceSupplement",
}

# OCR session codes
OCR_SESSION_CODES: dict[str, str] = {
    "JUN": "MayJune",
    "JAN": "January",
    "NOV": "OctoberNovember",
    "OCT": "OctoberNovember",
    "MAR": "January",
    "SPECIMEN": "Specimen",
    "SPEC": "Specimen",
}


# ---------------------------------------------------------------------------
# Soft-auth detection patterns
# ---------------------------------------------------------------------------

# Login redirect URL indicators (check in response.url after following redirects)
SOFT_AUTH_LOGIN_URL_PATTERNS = [
    re.compile(r"/login[/?#]", re.IGNORECASE),
    re.compile(r"/signin[/?#]", re.IGNORECASE),
    re.compile(r"/my-aqa", re.IGNORECASE),
    re.compile(r"/my-ocr", re.IGNORECASE),
    re.compile(r"/account/", re.IGNORECASE),
    re.compile(r"login\.aqa\.org\.uk", re.IGNORECASE),
]

# Content-type values that confirm a genuine PDF download
VALID_PDF_CONTENT_TYPES = frozenset([
    "application/pdf",
    "application/octet-stream",
    "binary/octet-stream",
])

# Minimum file size for a real exam paper (bytes)
MIN_REAL_PDF_SIZE_BYTES = 5_120  # 5 KB

# PDF magic bytes (first 5 bytes of a real PDF)
PDF_MAGIC_BYTES = b"%PDF-"


# ---------------------------------------------------------------------------
# URL classification helpers
# ---------------------------------------------------------------------------

def classify_aqa_url(url: str) -> str:
    """Classify an AQA URL as 'landing', 'pdf', 'pagination', or 'other'.

    Args:
        url: Absolute URL string.

    Returns:
        Classification string.
    """
    if AQA_PDF_DOWNLOAD_RE.search(url):
        return "pdf"
    if AQA_LANDING_PAGE_RE.search(url):
        return "landing"
    if AQA_PAGINATION_RE.search(url):
        return "pagination"
    return "other"


def classify_ocr_url(url: str) -> str:
    """Classify an OCR URL as 'landing', 'pdf', or 'other'.

    Args:
        url: Absolute URL string.

    Returns:
        Classification string.
    """
    if OCR_PDF_DOWNLOAD_RE.search(url):
        return "pdf"
    if OCR_LANDING_PAGE_RE.search(url):
        return "landing"
    return "other"


def is_soft_auth_redirect(response_url: str) -> bool:
    """Check whether a response URL indicates a soft-auth redirect.

    Args:
        response_url: The final URL after following redirects.

    Returns:
        True if the URL looks like a login redirect.
    """
    for pattern in SOFT_AUTH_LOGIN_URL_PATTERNS:
        if pattern.search(response_url):
            return True
    return False


def is_real_pdf(content_bytes: bytes, content_type: str) -> bool:
    """Heuristically verify that response bytes represent a real PDF.

    Checks magic bytes, content-type, and file size.

    Args:
        content_bytes: Raw response body bytes.
        content_type: HTTP Content-Type header value.

    Returns:
        True if the content appears to be a genuine PDF.
    """
    # Check size
    if len(content_bytes) < MIN_REAL_PDF_SIZE_BYTES:
        return False

    # Check magic bytes
    if not content_bytes[:5] == PDF_MAGIC_BYTES:
        return False

    # Content-type check (permissive — some servers send wrong type)
    ct_lower = content_type.lower()
    for valid_ct in VALID_PDF_CONTENT_TYPES:
        if valid_ct in ct_lower:
            return True

    # If content-type is HTML, it's definitely not a real PDF
    if "text/html" in ct_lower:
        return False

    # If magic bytes are correct, accept even with unusual content-type
    return True


# ---------------------------------------------------------------------------
# URL exclusion patterns (resources to skip during crawl)
# ---------------------------------------------------------------------------

EXCLUDED_URL_PATTERNS = [
    re.compile(r"/grade-boundaries/", re.IGNORECASE),
    re.compile(r"/principal-examiner-reports/", re.IGNORECASE),
    re.compile(r"accessibility-guide", re.IGNORECASE),
    re.compile(r"/nea/", re.IGNORECASE),
    re.compile(r"/coursework/", re.IGNORECASE),
    re.compile(r"braille", re.IGNORECASE),
]


def should_exclude_url(url: str) -> bool:
    """Return True if this URL matches any exclusion pattern.

    Args:
        url: Absolute URL string.

    Returns:
        True if the URL should be skipped.
    """
    for pattern in EXCLUDED_URL_PATTERNS:
        if pattern.search(url):
            return True
    return False
