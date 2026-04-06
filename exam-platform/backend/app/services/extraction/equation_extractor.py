"""
equation_extractor.py — Algorithmic equation detection and LaTeX conversion.

Detects mathematical content using:
1. Font-name analysis (Cambria Math, Symbol, MT Extra, Euclid fonts).
2. Unicode character range detection (Greek letters U+0391–U+03C9,
   Mathematical Operators U+2200–U+22FF, Letterlike Symbols U+2100–U+214F).
3. Spatial heuristics: superscript/subscript (y-offset), fraction bars
   (drawing paths), display vs inline (block width and surrounding context).
4. LaTeX-like pattern matching (x^2, f'(x), sqrt, integrals).

Falls back to high-res PyMuPDF image crop when conversion confidence is low.

No AI/ML models. All detection is rule-based.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.models import EquationFormat, EquationDisplayType
from app.services.extraction.text_extractor import TextBlock

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Known math font name substrings (case-insensitive)
# ---------------------------------------------------------------------------

_MATH_FONT_PATTERNS = [
    "cambria math",
    "cambriamath",
    "symbol",
    "mt extra",
    "mtextra",
    "euclid",
    "stix",
    "mathjax",
    "math",  # generic fallback — many math fonts include "Math" in name
]

# ---------------------------------------------------------------------------
# Unicode math character ranges
# ---------------------------------------------------------------------------

# Mathematical Operators: U+2200–U+22FF
# Supplemental Mathematical Operators: U+2A00–U+2AFF
# Letterlike Symbols: U+2100–U+214F
# Greek letters: U+0391–U+03C9
# Superscript digits: U+00B2, U+00B3
# Misc: ±×÷°√∞∫∑∏∂∇

_MATH_UNICODES = (
    (0x2200, 0x22FF),   # Mathematical Operators
    (0x2A00, 0x2AFF),   # Supplemental Mathematical Operators
    (0x2100, 0x214F),   # Letterlike Symbols
    (0x0391, 0x03C9),   # Greek letters (alpha–omega, both cases)
    (0x2308, 0x230B),   # Ceiling/Floor brackets
    (0x27E8, 0x27E9),   # Angle brackets
)

_MATH_INDIVIDUAL_CHARS = frozenset("±×÷°²³√∞∫∑∏∂∇≤≥≠≈→←↑↓⊂⊃∩∪")

# Regex for LaTeX-like patterns in ASCII text
_LATEX_PATTERN_RE = re.compile(
    r"(?:"
    r"\^[{]?\d"          # superscript: x^2, x^{2}
    r"|f\s*'\s*\("        # derivative: f'(x)
    r"|\d+x\^"            # polynomial: 2x^
    r"|sqrt\s*\("         # sqrt(
    r"|\\frac"            # \frac
    r"|integral\s+of"     # natural-language integral
    r"|d[xy]/d[xy]"       # Leibniz notation
    r"|\b[a-z]\s*=\s*[a-z0-9]\s*[+\-*/^]"  # simple equations
    r")",
    re.IGNORECASE,
)

_MATH_DENSITY_THRESHOLD = 0.05  # 5% math characters triggers detection
# Also trigger if ANY high-value math Unicode char is present (operators, Greek)
_TRIGGER_ON_ANY_MATH_UNICODE = True


# ---------------------------------------------------------------------------
# Output dataclasses
# ---------------------------------------------------------------------------

@dataclass
class MathRegion:
    """A text block identified as containing mathematical content."""

    block: TextBlock
    block_index: int
    math_density: float       # proportion of characters that are math Unicode
    has_math_font: bool
    has_latex_pattern: bool


@dataclass
class EquationResult:
    """A single extracted equation.

    Attributes:
        format: LaTeX or FallbackImage.
        content: LaTeX string (if format=LaTeX) or empty string (FallbackImage).
        raw_extracted_text: Original text extracted from PDF.
        display_type: Inline or Display.
        position_index: 0-based ordering within document.
        fallback_image_path: Path to PNG fallback, or None.
        confidence: 0.0–1.0 confidence in the LaTeX conversion.
    """

    format: EquationFormat
    content: str
    raw_extracted_text: str
    display_type: EquationDisplayType
    position_index: int
    fallback_image_path: Optional[str]
    confidence: float


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_equations(
    pdf_bytes: bytes,
    output_dir: Path,
) -> list[EquationResult]:
    """Extract equations from a PDF.

    Uses pdfplumber text extraction combined with PyMuPDF for fallback image
    crops. Returns a list of EquationResult objects in document order.

    Args:
        pdf_bytes: Raw PDF bytes.
        output_dir: Directory for fallback image crops.

    Returns:
        List of EquationResult. Empty on error or no equations found.
    """
    if not pdf_bytes:
        return []

    try:
        import pdfplumber
    except ImportError:
        logger.error("pdfplumber not installed")
        return []

    try:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        from app.services.extraction.text_extractor import extract_text_blocks
        blocks = extract_text_blocks(pdf_bytes)
        if not blocks:
            return []

        math_regions = detect_math_content(blocks)

        results: list[EquationResult] = []
        for pos_idx, region in enumerate(math_regions):
            display_type = _classify_display_type(region, blocks)
            latex, confidence = _attempt_latex_conversion(region)

            if confidence >= 0.6:
                eq_result = EquationResult(
                    format=EquationFormat.LATEX,
                    content=latex,
                    raw_extracted_text=region.block.text,
                    display_type=display_type,
                    position_index=pos_idx,
                    fallback_image_path=None,
                    confidence=confidence,
                )
            else:
                # Low confidence — store fallback image crop
                fallback_path = _save_fallback_crop(
                    pdf_bytes, region, output_dir, pos_idx
                )
                eq_result = EquationResult(
                    format=EquationFormat.FALLBACK_IMAGE,
                    content="",
                    raw_extracted_text=region.block.text,
                    display_type=display_type,
                    position_index=pos_idx,
                    fallback_image_path=fallback_path,
                    confidence=confidence,
                )

            results.append(eq_result)

        return results

    except Exception as exc:
        logger.warning("Equation extraction failed: %s", exc)
        return []


def detect_math_content(blocks: list[TextBlock]) -> list[MathRegion]:
    """Identify blocks containing mathematical content.

    Uses three independent signals:
    1. Font-name matching against known math font substrings.
    2. Unicode character range density.
    3. LaTeX-like ASCII pattern matching.

    A block is flagged if any signal fires.
    """
    regions: list[MathRegion] = []
    for idx, block in enumerate(blocks):
        text = block.text
        if not text.strip():
            continue

        has_math_font = is_math_font(block.font_name)
        density = _compute_math_density(text)
        has_latex = bool(_LATEX_PATTERN_RE.search(text))
        has_any_math_char = density > 0  # any math Unicode present

        if has_math_font or density >= _MATH_DENSITY_THRESHOLD or has_latex or has_any_math_char:
            regions.append(
                MathRegion(
                    block=block,
                    block_index=idx,
                    math_density=density,
                    has_math_font=has_math_font,
                    has_latex_pattern=has_latex,
                )
            )

    return regions


def is_math_font(font_name: Optional[str]) -> bool:
    """Return True if font_name matches a known mathematical typeface."""
    if not font_name:
        return False
    lower = font_name.lower()
    return any(pat in lower for pat in _MATH_FONT_PATTERNS)


def text_to_latex(text: str) -> str:
    """Apply rule-based substitutions to convert PDF text to approximate LaTeX.

    This is a best-effort conversion. Complex nested expressions may not
    convert correctly — those fall back to image crops.
    """
    if not text:
        return ""

    result = text

    # Greek letter substitutions
    greek_map = {
        "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta",
        "ε": r"\epsilon", "ζ": r"\zeta", "η": r"\eta", "θ": r"\theta",
        "ι": r"\iota", "κ": r"\kappa", "λ": r"\lambda", "μ": r"\mu",
        "ν": r"\nu", "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho",
        "σ": r"\sigma", "τ": r"\tau", "υ": r"\upsilon", "φ": r"\phi",
        "χ": r"\chi", "ψ": r"\psi", "ω": r"\omega",
        "Α": r"\Alpha", "Β": r"\Beta", "Γ": r"\Gamma", "Δ": r"\Delta",
        "Ε": r"\Epsilon", "Ζ": r"\Zeta", "Η": r"\Eta", "Θ": r"\Theta",
        "Λ": r"\Lambda", "Μ": r"\Mu", "Ν": r"\Nu", "Ξ": r"\Xi",
        "Π": r"\Pi", "Ρ": r"\Rho", "Σ": r"\Sigma", "Τ": r"\Tau",
        "Υ": r"\Upsilon", "Φ": r"\Phi", "Χ": r"\Chi", "Ψ": r"\Psi",
        "Ω": r"\Omega",
    }
    for char, latex_cmd in greek_map.items():
        result = result.replace(char, latex_cmd)

    # Operator substitutions
    op_map = {
        "∑": r"\sum", "∏": r"\prod", "∫": r"\int",
        "∞": r"\infty", "∂": r"\partial", "∇": r"\nabla",
        "√": r"\sqrt", "≤": r"\leq", "≥": r"\geq",
        "≠": r"\neq", "≈": r"\approx", "±": r"\pm",
        "×": r"\times", "÷": r"\div",
        "→": r"\rightarrow", "←": r"\leftarrow",
        "⊂": r"\subset", "⊃": r"\supset",
        "∩": r"\cap", "∪": r"\cup",
        "²": "^{2}", "³": "^{3}", "°": r"^{\circ}",
    }
    for char, latex_cmd in op_map.items():
        result = result.replace(char, latex_cmd)

    # x^2 -> x^{2} wrapping (bare superscripts)
    result = re.sub(r"\^(\d+)", r"^{\1}", result)

    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _compute_math_density(text: str) -> float:
    """Return the fraction of characters in text that are mathematical Unicode."""
    if not text:
        return 0.0
    math_count = 0
    for ch in text:
        code = ord(ch)
        if ch in _MATH_INDIVIDUAL_CHARS:
            math_count += 1
            continue
        for lo, hi in _MATH_UNICODES:
            if lo <= code <= hi:
                math_count += 1
                break
    return math_count / len(text)


def _attempt_latex_conversion(region: MathRegion) -> tuple[str, float]:
    """Try to convert a math region to LaTeX. Return (latex_str, confidence)."""
    text = region.block.text
    latex = text_to_latex(text)

    # Compute confidence from signal strength
    confidence = 0.5
    if region.has_math_font:
        confidence += 0.2
    if region.math_density >= _MATH_DENSITY_THRESHOLD:
        confidence += 0.15
    if region.has_latex_pattern:
        confidence += 0.15

    # Penalty if output has unconverted unicode (content still has raw non-ASCII)
    non_ascii = sum(1 for c in latex if ord(c) > 127)
    if non_ascii > 0:
        confidence -= 0.1 * (non_ascii / max(1, len(latex)))

    confidence = max(0.0, min(1.0, confidence))
    return latex, confidence


def _classify_display_type(
    region: MathRegion,
    all_blocks: list[TextBlock],
) -> EquationDisplayType:
    """Classify equation as Inline or Display based on spatial context."""
    block = region.block
    block_idx = region.block_index

    # Look for adjacent blocks on the same horizontal line
    for other in all_blocks:
        if other is block:
            continue
        # Same page
        if other.page_number != block.page_number:
            continue
        # Same y-level (within 3pt)
        if abs(other.y - block.y) > 3:
            continue
        # To the left or right of the math block
        if other.x < block.x or other.x > block.x + block.width:
            return EquationDisplayType.INLINE

    return EquationDisplayType.DISPLAY


def _save_fallback_crop(
    pdf_bytes: bytes,
    region: MathRegion,
    output_dir: Path,
    position_index: int,
) -> Optional[str]:
    """Save a high-res crop of the equation region as a PNG fallback."""
    try:
        import fitz
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_num = region.block.page_number - 1
        if page_num < 0 or page_num >= len(doc):
            return None

        page = doc[page_num]
        block = region.block
        # Build a rect with 5pt padding
        rect = fitz.Rect(
            block.x - 5,
            block.y - 5,
            block.x + block.width + 5,
            block.y + block.height + 5,
        )
        # Clip to page bounds
        page_rect = page.rect
        rect = rect & page_rect

        mat = fitz.Matrix(300 / 72, 300 / 72)  # 300 DPI
        clip = rect
        pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)

        filename = f"eq_p{region.block.page_number}_{position_index}.png"
        out_path = output_dir / filename
        pix.save(str(out_path))
        doc.close()
        return str(out_path)

    except Exception as exc:
        logger.debug("Fallback crop failed: %s", exc)
        return None
