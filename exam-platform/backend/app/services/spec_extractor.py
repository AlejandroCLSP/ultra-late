"""
spec_extractor.py — Algorithmic spec point extractor.

Extracts structured specification points from official exam board PDF specifications
using pdfplumber, regex-based code detection, and heuristic text parsing.

No AI, ML, or embeddings are used. Extraction is entirely rule-based.

Supported boards and formats:
- OCR: codes like "4.1.1", "4.1.2a", "A.1.a"
- AQA: codes like "3.1.1", "3.1.2a", "N1", "A1"

Usage:
    from app.services.spec_extractor import SpecExtractor

    extractor = SpecExtractor(board="OCR", subject="Economics",
                              qualification_level="A_LEVEL",
                              spec_version="Current")
    spec_points = extractor.extract(pdf_bytes)

    # Or run as CLI:
    # python -m app.services.spec_extractor <pdf_path> --board OCR --subject Economics ...

Outputs a list of SpecPointData dataclasses, one per spec point.

Edge cases handled (see spec/research/spec-extraction-edge-cases.md):
- Spec points split across page boundaries: continuation detection via
  mid-sentence page endings.
- Sub-points with letter suffixes (e.g. 4.3.2a): parent_code = "4.3.2".
- Multiple qualification levels in one PDF: detected via section header keywords.
- Pre-reform vs post-reform: detected via PDF metadata publication year.
- Table vs prose layout: pdfplumber table extraction used before text fallback.
"""

from __future__ import annotations

import io
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Regex patterns per board
# ---------------------------------------------------------------------------

# OCR spec code patterns (non-VERBOSE to avoid whitespace handling issues):
#   "4.1.1"       — three-level numeric code
#   "4.1.1a"      — three-level with letter suffix (sub-point)
#   "A.1.a"       — alpha-dot notation (some older OCR specs)
#   "J277/01 1.1" — component-prefixed (CS)
OCR_CODE_PATTERN = re.compile(
    r'^([A-Z]?\d+(?:\.\d+[a-z]?){1,3})\s'
)

# AQA spec code patterns:
#   "3.1.1"     — three-level numeric
#   "3.1.2a"    — three-level with letter suffix
#   "N1"        — topic code (GCSE maths)
#   "A1"        — content section (A-Level maths)
AQA_CODE_PATTERN = re.compile(
    r'^([A-Z]\d+[a-z]?|\d+\.\d+(?:\.\d+)?[a-z]?)\s'
)

# Stop words for keyword extraction (English academic context)
STOP_WORDS = frozenset({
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

# Section headers that signal qualification level changes
AS_LEVEL_HEADERS = re.compile(
    r'\b(AS\s+(?:content|level|only|specification))\b', re.IGNORECASE
)
A_LEVEL_HEADERS = re.compile(
    r'\b(A[- ]?Level\s+(?:content|only|specification))\b', re.IGNORECASE
)

# Year patterns in PDF metadata or text
YEAR_PATTERN = re.compile(r'\b(200[0-9]|201[0-9]|202[0-9])\b')

# Pre-reform cutoff year
PRE_REFORM_CUTOFF_YEAR = 2017


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class SpecPointData:
    """A single spec point extracted from a PDF.

    Attributes:
        code: Board-specific identifier, e.g. "4.1.1" or "N1".
        description: Full description text for the spec point.
        parent_code: Code of the immediate parent (None for top-level).
        spec_version: "PreReform2017", "PostReform2017", or "Current".
        qualification_level: Overrides extractor-level qual if detected in PDF
            (e.g. "AS_LEVEL" vs "A_LEVEL" in a combined spec).
        page_number: Source page number (1-indexed).
        confidence: 0.0–1.0 confidence score for this extraction.
    """
    code: str
    description: str
    parent_code: Optional[str]
    spec_version: str
    qualification_level: str
    page_number: int
    confidence: float


@dataclass
class ExtractionResult:
    """Result of running the extractor against one PDF.

    Attributes:
        spec_points: All extracted spec points.
        publication_year: Detected year from PDF metadata or text.
        errors: Error messages per page.
        warnings: Non-fatal issues (e.g. ambiguous code detected).
        pages_processed: Total pages read.
    """
    spec_points: list[SpecPointData] = field(default_factory=list)
    publication_year: Optional[int] = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pages_processed: int = 0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _infer_parent_code(code: str) -> Optional[str]:
    """Infer the parent code from a spec point code.

    Rules:
    - "4.1.1a" -> parent is "4.1.1"
    - "4.1.1"  -> parent is "4.1"
    - "4.1"    -> parent is "4"
    - "4"      -> no parent (None)
    - "N1"     -> no parent (None) — top-level topic code
    - "A1a"    -> parent is "A1"
    """
    # Strip trailing lowercase letter: "4.1.1a" -> "4.1.1"
    stripped = re.sub(r'[a-z]$', '', code)
    if stripped != code:
        return stripped

    # Remove last numeric segment separated by dot: "4.1.1" -> "4.1"
    dot_match = re.match(r'^(.+)\.\d+$', stripped)
    if dot_match:
        return dot_match.group(1)

    # Remove trailing digit from alpha+digit code: "A1" -> "A"? No, these are top-level.
    return None


def _detect_publication_year(text: str) -> Optional[int]:
    """Extract the most recent year from text (used for version detection)."""
    years = [int(y) for y in YEAR_PATTERN.findall(text) if int(y) >= 2000]
    if not years:
        return None
    # Return most common year, breaking ties with most recent
    from collections import Counter
    freq = Counter(years)
    return freq.most_common(1)[0][0]


def _infer_spec_version(publication_year: Optional[int]) -> str:
    """Determine spec version from publication year."""
    if publication_year is None:
        return "Current"
    if publication_year < PRE_REFORM_CUTOFF_YEAR:
        return "PreReform2017"
    elif publication_year == PRE_REFORM_CUTOFF_YEAR:
        return "PostReform2017"
    else:
        return "Current"


def _is_section_header(text: str) -> bool:
    """Return True if this text block looks like a section header, not a spec point."""
    t = text.strip()
    if len(t) < 3:
        return True
    # All-caps short text is likely a header
    if len(t) < 50 and t.isupper():
        return True
    # Starts with a common header keyword
    header_keywords = (
        "contents", "introduction", "appendix", "glossary", "assessment",
        "overview", "component", "section", "unit", "module", "chapter",
        "aims", "objectives", "rationale", "subject content",
    )
    lower = t.lower()
    if any(lower.startswith(kw) for kw in header_keywords):
        return True
    return False


def _looks_like_continuation(prev_text: str) -> bool:
    """Return True if prev_text ends mid-sentence (spec point split across pages)."""
    if not prev_text:
        return False
    stripped = prev_text.rstrip()
    # Ends without a sentence terminator
    if stripped and stripped[-1] not in '.;:':
        # And it's not very short (not just a code on its own line)
        if len(stripped) > 30:
            return True
    return False


def stem(word: str) -> str:
    """Simple suffix-stripping stemmer (Porter-like, no NLTK dependency).

    Handles common English inflections sufficient for keyword matching
    in UK exam specification text.
    """
    w = word.lower()
    # Suffixes from most to least specific
    for suffix, replacement in [
        ("ational", "ate"), ("tional", "tion"), ("enci", "ence"),
        ("anci", "ance"), ("ising", "ise"), ("izing", "ize"),
        ("iness", "y"), ("fulness", "ful"), ("ousness", "ous"),
        ("iveness", "ive"), ("isation", "ise"), ("ization", "ize"),
        ("isation", "ise"),
        ("ations", "ate"), ("ators", "ate"), ("ation", "ate"),
        ("alism", "al"), ("aliti", "al"), ("alities", "al"),
        ("izers", "ize"), ("iser", "ise"), ("izer", "ize"),
        ("ising", "ise"), ("izing", "ize"),
        ("ership", "er"),
        ("ments", ""), ("ment", ""),
        ("nesses", ""), ("ness", ""),
        ("ities", ""), ("ity", ""),
        ("ives", "ive"), ("ives", "ive"),
        ("ings", ""), ("ing", ""),
        ("ries", "ry"), ("ies", "y"),
        ("ers", "er"), ("ers", ""),
        ("ists", "ist"),
        ("ance", ""), ("ence", ""),
        ("ises", "ise"), ("izes", "ize"),
        ("ates", "ate"), ("ated", "ate"),
        ("ical", "ic"), ("ics", "ic"),
        ("tion", ""), ("ons", ""),
        ("ses", "s"),
        ("ed", ""), ("ly", ""), ("al", ""), ("er", ""),
        ("s", ""),
    ]:
        if len(w) > len(suffix) + 2 and w.endswith(suffix):
            w = w[: -len(suffix)] + replacement
            break
    return w


def extract_keywords(text: str) -> frozenset[str]:
    """Extract keywords from text: tokenise, remove stop words, stem.

    Returns a frozenset of stemmed keyword strings.
    """
    # Tokenise: split on non-alphanumeric, keep words >= 3 chars
    tokens = re.findall(r'[a-zA-Z][a-zA-Z0-9\-]{2,}', text.lower())
    keywords = frozenset(
        stem(t) for t in tokens
        if t not in STOP_WORDS and len(t) >= 3
    )
    return keywords


# ---------------------------------------------------------------------------
# Main extractor class
# ---------------------------------------------------------------------------

class SpecExtractor:
    """Algorithmically extracts spec points from board specification PDFs.

    Algorithm:
    1. Open PDF with pdfplumber.
    2. Extract text with layout (font size, position) per page.
    3. Detect publication year for spec_version determination.
    4. For each page, attempt table extraction first (some boards use tables).
    5. Fall back to line-by-line regex scan for spec codes.
    6. Apply cross-page continuation logic for split descriptions.
    7. Infer parent_code from numbering depth.
    8. Assign confidence scores based on extraction confidence indicators.

    Args:
        board: "OCR" or "AQA".
        subject: Human-readable subject name.
        qualification_level: "GCSE", "AS_LEVEL", or "A_LEVEL".
        spec_version: Override; if None, auto-detected from PDF year.
        min_code_level: Minimum dot depth to extract (default 2 for "4.1.1").
    """

    def __init__(
        self,
        board: str,
        subject: str,
        qualification_level: str,
        spec_version: Optional[str] = None,
        min_code_level: int = 2,
    ) -> None:
        self.board = board.upper()
        self.subject = subject
        self.qualification_level = qualification_level
        self._spec_version_override = spec_version
        self.min_code_level = min_code_level
        self._code_pattern = OCR_CODE_PATTERN if self.board == "OCR" else AQA_CODE_PATTERN

    def extract(self, pdf_bytes: bytes) -> ExtractionResult:
        """Run the full extraction pipeline on PDF bytes.

        Returns:
            ExtractionResult with spec_points list and diagnostics.
        """
        result = ExtractionResult()

        try:
            import pdfplumber
        except ImportError:
            result.errors.append("pdfplumber not installed")
            return result

        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                # Detect publication year from PDF metadata
                meta = pdf.metadata or {}
                meta_text = " ".join(str(v) for v in meta.values() if v)
                result.publication_year = _detect_publication_year(meta_text)

                spec_version = (
                    self._spec_version_override
                    or _infer_spec_version(result.publication_year)
                )

                all_text_blocks: list[tuple[int, str]] = []  # (page_no, text)
                pending_code: Optional[str] = None
                pending_qual: str = self.qualification_level
                pending_description_parts: list[str] = []
                pending_page: int = 1

                result.pages_processed = len(pdf.pages)

                for page_no, page in enumerate(pdf.pages, start=1):
                    # Try table extraction first
                    tables = []
                    try:
                        tables = page.extract_tables() or []
                    except Exception as e:
                        result.warnings.append(
                            f"Page {page_no}: table extraction failed: {e}"
                        )

                    table_codes_found = set()
                    for table in tables:
                        for row in table:
                            if not row:
                                continue
                            # Assume first cell may be a code, rest is description
                            row_cells = [str(c or "").strip() for c in row]
                            if len(row_cells) >= 2:
                                possible_code = row_cells[0]
                                possible_desc = " ".join(row_cells[1:]).strip()
                                if self._is_valid_code(possible_code) and possible_desc:
                                    sp = self._make_spec_point(
                                        possible_code, possible_desc,
                                        spec_version, pending_qual, page_no,
                                        confidence=0.85,  # table extraction is reliable
                                    )
                                    if sp:
                                        result.spec_points.append(sp)
                                        table_codes_found.add(possible_code)

                    # Text extraction
                    page_text = ""
                    try:
                        page_text = page.extract_text() or ""
                    except Exception as e:
                        result.errors.append(f"Page {page_no}: text extraction failed: {e}")
                        continue

                    # Detect qualification level changes within the document
                    if AS_LEVEL_HEADERS.search(page_text):
                        pending_qual = "AS_LEVEL"
                    elif A_LEVEL_HEADERS.search(page_text):
                        pending_qual = "A_LEVEL" if "A_LEVEL" in (
                            "GCSE", "AS_LEVEL", "A_LEVEL"
                        ) else self.qualification_level

                    # Also check publication year in page text
                    if result.publication_year is None:
                        page_year = _detect_publication_year(page_text)
                        if page_year:
                            result.publication_year = page_year
                            if self._spec_version_override is None:
                                spec_version = _infer_spec_version(page_year)

                    # Line-by-line code detection
                    lines = page_text.splitlines()
                    for line_no, line in enumerate(lines):
                        stripped = line.strip()
                        if not stripped:
                            continue

                        # Check if this line starts a new spec point
                        match = self._code_pattern.match(stripped)
                        if match:
                            code = match.group(1)
                            if not self._is_valid_code(code) or code in table_codes_found:
                                continue

                            # Flush pending spec point
                            if pending_code and pending_description_parts:
                                desc = " ".join(pending_description_parts).strip()
                                if desc and not _is_section_header(desc):
                                    sp = self._make_spec_point(
                                        pending_code, desc,
                                        spec_version, pending_qual, pending_page,
                                        confidence=0.75,
                                    )
                                    if sp:
                                        result.spec_points.append(sp)

                            # Start new spec point
                            pending_code = code
                            pending_page = page_no
                            remaining = stripped[match.end():].strip()
                            pending_description_parts = [remaining] if remaining else []
                        elif pending_code:
                            # Continue previous spec point description
                            if not _is_section_header(stripped):
                                pending_description_parts.append(stripped)

                    # Handle cross-page continuation
                    if pending_code and pending_description_parts:
                        current_text = " ".join(pending_description_parts)
                        if _looks_like_continuation(current_text):
                            # Keep accumulating on next page
                            continue
                        else:
                            # Flush at end of page if description seems complete
                            pass

                # Flush any remaining pending spec point after all pages
                if pending_code and pending_description_parts:
                    desc = " ".join(pending_description_parts).strip()
                    if desc and not _is_section_header(desc):
                        sp = self._make_spec_point(
                            pending_code, desc,
                            spec_version, pending_qual,
                            result.pages_processed,
                            confidence=0.7,
                        )
                        if sp:
                            result.spec_points.append(sp)

        except Exception as exc:
            result.errors.append(f"Extraction failed: {exc}")
            logger.exception("SpecExtractor.extract failed")

        # Deduplicate by code (keep highest confidence)
        result.spec_points = _deduplicate_spec_points(result.spec_points)

        logger.info(
            "SpecExtractor: extracted %d spec points from %d pages (%s %s %s)",
            len(result.spec_points),
            result.pages_processed,
            self.board,
            self.subject,
            self.qualification_level,
        )
        return result

    def _is_valid_code(self, code: str) -> bool:
        """Return True if code meets minimum depth requirement.

        min_code_level=2 means at least one dot: "4.1" passes, "4" does not.
        """
        if not code or len(code) < 2:
            return False
        # Single-letter+digit topic codes like "N1", "A1" are valid for AQA
        if re.match(r'^[A-Z]\d+[a-z]?$', code):
            return True
        dot_count = code.count('.')
        # dot_count >= (min_code_level - 1): for min_code_level=2, need >= 1 dot
        return dot_count >= max(1, self.min_code_level - 1)

    def _make_spec_point(
        self,
        code: str,
        description: str,
        spec_version: str,
        qualification_level: str,
        page_number: int,
        confidence: float = 0.75,
    ) -> Optional[SpecPointData]:
        """Create a SpecPointData from extracted code and description."""
        # Clean description: collapse whitespace
        desc = re.sub(r'\s+', ' ', description).strip()
        if not desc or len(desc) < 5:
            return None
        # Trim descriptions that are clearly section headers
        if _is_section_header(desc):
            return None

        parent = _infer_parent_code(code)
        return SpecPointData(
            code=code,
            description=desc,
            parent_code=parent,
            spec_version=spec_version,
            qualification_level=qualification_level,
            page_number=page_number,
            confidence=confidence,
        )


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def _deduplicate_spec_points(points: list[SpecPointData]) -> list[SpecPointData]:
    """Remove duplicate spec points, keeping highest-confidence version."""
    seen: dict[str, SpecPointData] = {}
    for sp in points:
        key = f"{sp.code}::{sp.spec_version}::{sp.qualification_level}"
        if key not in seen or sp.confidence > seen[key].confidence:
            seen[key] = sp
    # Return in insertion order of first occurrence
    result = []
    seen_keys: set[str] = set()
    for sp in points:
        key = f"{sp.code}::{sp.spec_version}::{sp.qualification_level}"
        if key not in seen_keys and seen.get(key) == sp:
            seen_keys.add(key)
            result.append(sp)
    return result


# ---------------------------------------------------------------------------
# JSON output helper
# ---------------------------------------------------------------------------

def to_json(result: ExtractionResult, board: str, subject: str,
            qualification_level: str) -> list[dict]:
    """Convert ExtractionResult to the JSON seed data format.

    Returns a list of dicts matching the SpecificationPoint schema used
    by spec_loader.py:
    {
        "exam_board": "OCR",
        "subject": "Economics",
        "qualification_level": "A_LEVEL",
        "code": "1.2a",
        "description": "...",
        "spec_version": "Current",
        "parent_code": "1.2",
        "is_active": true
    }
    """
    output = []
    for sp in result.spec_points:
        output.append({
            "exam_board": board.upper(),
            "subject": subject,
            "qualification_level": sp.qualification_level or qualification_level,
            "code": sp.code,
            "description": sp.description,
            "spec_version": sp.spec_version,
            "parent_code": sp.parent_code,
            "is_active": True,
        })
    return output


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _run_cli() -> None:
    """CLI: extract spec points from a PDF and write JSON seed file."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Extract specification points from an exam board PDF."
    )
    parser.add_argument("pdf_path", help="Path to the specification PDF")
    parser.add_argument("--board", required=True, choices=["OCR", "AQA"],
                        help="Exam board")
    parser.add_argument("--subject", required=True,
                        help='Subject name, e.g. "Economics"')
    parser.add_argument("--level", required=True,
                        choices=["GCSE", "AS_LEVEL", "A_LEVEL", "IGCSE"],
                        help="Qualification level")
    parser.add_argument("--spec-version",
                        choices=["PreReform2017", "PostReform2017", "Current"],
                        default=None,
                        help="Override spec version (auto-detected from PDF if not set)")
    parser.add_argument("--output", "-o", default=None,
                        help="Output JSON file path (default: stdout)")
    parser.add_argument("--min-code-level", type=int, default=2,
                        help="Minimum dot depth for codes (default: 2 = '4.1.1')")

    args = parser.parse_args()

    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    pdf_bytes = pdf_path.read_bytes()

    extractor = SpecExtractor(
        board=args.board,
        subject=args.subject,
        qualification_level=args.level,
        spec_version=args.spec_version,
        min_code_level=args.min_code_level,
    )
    result = extractor.extract(pdf_bytes)

    if result.errors:
        for err in result.errors:
            print(f"WARNING: {err}", file=sys.stderr)

    output_data = to_json(result, args.board, args.subject, args.level)

    json_str = json.dumps(output_data, indent=2, ensure_ascii=False)

    if args.output:
        Path(args.output).write_text(json_str, encoding="utf-8")
        print(
            f"Wrote {len(output_data)} spec points to {args.output}",
            file=sys.stderr,
        )
    else:
        print(json_str)


if __name__ == "__main__":
    _run_cli()
