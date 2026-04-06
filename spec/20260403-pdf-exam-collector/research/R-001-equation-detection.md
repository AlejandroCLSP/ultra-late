# R-001: Algorithmic Equation Detection Heuristics

**Phase**: 2 — Question Extraction  
**Task**: T052  
**Status**: Complete  
**Date**: 2026-04-03

---

## Overview

This document describes purely algorithmic approaches to detecting and extracting mathematical equations from UK exam PDFs. No machine learning or neural networks are used. All heuristics are based on observable properties of the PDF structure: font metadata, Unicode character ranges, spatial layout, and text patterns.

---

## 1. Font-Name Detection

Mathematical content in professionally typeset PDFs uses specialised typefaces. The following font names signal mathematical content when encountered as a `fontname` attribute in pdfplumber word extraction:

| Font Name Pattern | Signal |
|---|---|
| `Symbol` | Standard symbol font (Greek letters, operators) |
| `MT Extra` / `MTExtra` | Microsoft math supplement font |
| `Cambria Math` / `CambriaMath` | OpenType math font (common in Word/AQA papers) |
| `Euclid` (any suffix) | Euclid math font family (older academic papers) |
| `STIX` (any suffix) | Scientific and Technical Information Exchange font |
| `MathJax` | Web-rendered math (rarely in PDFs but possible) |
| `Times-Roman` with math glyphs | Older papers may use Times with Symbol glyphs |

**Implementation note**: Font name matching uses a case-insensitive substring check. A word block whose `fontname` contains any of the above strings is treated as a candidate math region.

**Confidence adjustment**: Font-name detection alone gives confidence = 0.7. Combined with other signals it rises to 0.9–1.0.

---

## 2. Unicode Character Range Detection

pdfplumber extracts Unicode text. Mathematical operators and Greek letters occupy specific Unicode ranges that, when found in a text block, signal equation content:

| Range | Block Name | Example Characters |
|---|---|---|
| U+0391–U+03C9 | Greek letters | α β γ δ θ λ π σ ω |
| U+2200–U+22FF | Mathematical Operators | ∀ ∂ ∇ ∈ ∑ ∏ √ ∞ ∫ |
| U+2100–U+214F | Letterlike Symbols | ℝ ℤ ℕ ℂ |
| U+2308–U+230B | Ceiling/Floor brackets | ⌈ ⌉ ⌊ ⌋ |
| U+27E8–U+27E9 | Angle brackets | ⟨ ⟩ |
| U+00B2, U+00B3 | Superscript digits | ² ³ |
| U+00B0 | Degree sign | ° |
| U+00B1 | Plus-minus | ± |
| U+00D7, U+00F7 | Multiplication / division | × ÷ |

**Detection algorithm**: For each text block, count characters falling in these ranges. If the mathematical character density (math chars / total chars) exceeds 0.15 (15%), the block is flagged as a math region.

**AQA-specific note**: AQA A-level Mathematics papers (2019–2025) consistently use Cambria Math for display equations and embed Greek letters as actual Unicode codepoints rather than Symbol font glyphs. Unicode detection is therefore the primary signal for AQA maths.

---

## 3. Spatial Heuristics for LaTeX Pattern Detection

pdfplumber exposes `top` (y-coordinate from page top) and `size` (font size) for each word. Spatial relationships between adjacent words reveal equation structure:

### 3a. Superscripts / Exponents
- Condition: Word B appears to the right of word A (`x_B > x_A + width_A - overlap`) AND the y-offset of B relative to A is upward by >30% of font size.
- Signal: A is a base, B is an exponent. LaTeX pattern: `{A}^{B}`.
- Example: "x" at y=100 followed by "2" at y=92 (8pt above for 12pt font) → `x^{2}`.

### 3b. Subscripts
- Condition: same as superscripts but y-offset is downward (B.y > A.y + 0.3 * font_size).
- LaTeX pattern: `{A}_{B}`.

### 3c. Fractions (Stacked Blocks)
- Condition: Two text blocks share the same horizontal range (x0A ≈ x0B, x1A ≈ x1B) but appear on different y-levels with a thin horizontal rule (a line element) between them.
- Detection via PyMuPDF: `page.get_drawings()` returns drawing paths; a thin horizontal segment between two text blocks is a fraction bar.
- LaTeX pattern: `\frac{numerator}{denominator}`.

### 3d. Square Root / Radical
- No direct spatial signal in Unicode text. Detection via: text token containing "√" (U+221A) or the word "sqrt" adjacent to parentheses.
- LaTeX: `\sqrt{...}`.

### 3e. Integral / Summation Limits
- Tokens "∫", "∑", "∏" followed by superscript/subscript tokens indicate limits.
- LaTeX: `\int_{a}^{b}`, `\sum_{i=0}^{n}`.

---

## 4. MathML Markers in PDF Metadata

Some PDF generators (LibreOffice, modern Word exports) embed MathML in the PDF's XML metadata or as an alternate representation in the content stream. Detection:

1. Use `PyMuPDF`'s `doc.get_xml_metadata()` to check for `<math xmlns="...">` tags.
2. Use pdfplumber's `page.objects["anno"]` to check for annotation attachments that may contain MathML.

**Practical finding**: AQA and OCR official PDFs (2019–2025 sample set) do not embed MathML. This detection strategy is noted for completeness but has low priority for initial implementation.

---

## 5. Display vs Inline Equation Classification

| Criterion | Inline Equation | Display Equation |
|---|---|---|
| Block width | Narrow (< 30% of page width) | Wide or full-width |
| Surrounding context | Embedded mid-sentence (text before AND after on same line) | Standalone text block, no text on same line |
| Vertical gap | No gap above/below | ≥ 8pt gap above, ≥ 8pt gap below |
| y-position | y falls within surrounding text line y-range | y is outside surrounding text line y-range |

**Algorithm**: After identifying a math region, examine the `x0` of the next non-math text block on the same page at a similar y-level. If a text block appears immediately to the right (within 10pt), the equation is inline. If the next text block is on a substantially different y-level (>12pt below), the equation is display.

---

## 6. AQA Mathematics Paper Specifics

Based on analysis of AQA A-level Mathematics Paper 1/2/3 (2019–2024):

- Display equations are set in Cambria Math, font size 12–14pt.
- Question stems typically contain a mix of regular Helvetica text and embedded math words in Cambria Math.
- Fraction bars appear as PDF drawing paths (`DrawingType.Line`) with width ≈ 0.5pt.
- Greek letters are raw Unicode in the text stream (not Symbol font).
- Answer space lines are drawn as lines at y-intervals of approximately 14pt.
- Mark allocations appear right-aligned in square brackets at the bottom of the question box.

---

## 7. Known Limitations

1. **Scanned PDFs**: No text stream → no font or Unicode detection possible. All equations must be captured as image crops. Detection signal: pdfplumber text yield < 50 characters per page.
2. **Rasterised equations**: Some older AQA/OCR papers rasterise equations as embedded PNG/JPEG bitmaps. These appear as image objects in the PDF, not text. The image extractor handles these.
3. **Ambiguous tokens**: Tokens like "O" (letter O) vs "0" (zero) and "l" vs "1" can confuse pattern matching in handwritten-scan derived PDFs.
4. **Multi-line equations**: Complex display equations may span multiple text blocks on adjacent lines; the current spatial stacking heuristic handles two-level fractions but not deep nested fractions.
5. **Chemical equations**: Chemical formulae (H₂O, CO₂) trigger Unicode subscript detection but are not mathematical equations in the LaTeX sense. A subject-aware filter (Chemistry papers flag chemical formula context) partially mitigates this.

---

## 8. Implementation References

- `equation_extractor.py` — main implementation.
- `detect_math_content()` — per-block Unicode/font detection.
- `text_to_latex()` — rule-based LaTeX reconstruction.
- `is_math_font()` — font-name lookup.
- Fallback image crops stored under `questions/equations/[question_id]/`.
