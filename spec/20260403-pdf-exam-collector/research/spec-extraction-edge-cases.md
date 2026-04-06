# Spec Point Extraction Edge Cases

**Status**: Living document — update whenever a new edge case is discovered.
**Related**: `exam-platform/backend/app/services/spec_extractor.py`
**Last updated**: 2026-04-04

---

## Overview

Extracting structured spec points from official exam board PDFs is algorithmically
straightforward for well-formatted documents, but several structural edge cases
require explicit handling. This document catalogues known edge cases encountered
during Phase 4 implementation and their current handling approaches.

---

## Edge Case 1: Spec Points Split Across Pages

### Description
pdfplumber processes PDFs one page at a time. When a spec point description begins
near the bottom of a page and continues at the top of the next page, naive line-by-line
extraction will create two fragments:

```
Page 7, bottom:
  "4.1.3  The multiplier effect: government spending injection causes"
  [page boundary]
Page 8, top:
  "a larger final change in national income due to induced consumption."
```

Without continuation detection, this produces:
- `4.1.3`: "The multiplier effect: government spending injection causes"
- (truncated — continuation on page 8 is orphaned and lost)

### Current Handling
`spec_extractor.py` uses the `_looks_like_continuation()` heuristic:
- Checks whether the current description text ends without a sentence terminator
  (no `.`, `;`, or `:` at the end)
- AND the text is long enough (>30 characters) to rule out a code-only line
- If `True`, the pending spec point is not flushed at the page boundary; the
  next page's text is accumulated into `pending_description_parts`

### Known Limitations
- Descriptions ending with a list or parenthetical without terminal punctuation
  may be incorrectly flagged as continued (false positive: description is complete
  but `_looks_like_continuation()` returns True). This results in over-accumulation
  of text into the spec point description rather than creating a new entry.
- Detection relies on punctuation, which is unreliable for spec tables where cells
  may not end with punctuation.

### Example PDFs Where This Occurs
- AQA Mathematics A-Level (7357): Long formula and proof descriptions often span
  two pages in the Algebra section (3.1.2–3.1.4).
- OCR Computer Science A-Level (H446): Some programming paradigm definitions
  (1.2.1–1.2.3) run over page boundaries.

---

## Edge Case 2: Sub-Points with Letter Suffixes

### Description
Some boards number sub-points with a trailing lowercase letter appended to the
parent code rather than using a separate numbering level:

```
4.3.2   Fiscal policy tools
4.3.2a  Expansionary fiscal policy: increasing government spending or reducing taxes
4.3.2b  Contractionary fiscal policy: reducing government spending or increasing taxes
```

Both `4.3.2a` and `4.3.2b` are children of `4.3.2`, not of `4.3`.

### Current Handling
`_infer_parent_code()` in `spec_extractor.py` handles this explicitly:
1. Strips a trailing lowercase letter from the code: `4.3.2a` → `4.3.2`
2. Returns `4.3.2` as the parent_code

The `OCR_CODE_PATTERN` regex (`r'^([A-Z]?\d+(?:\.\d+[a-z]?){1,3})\s'`) explicitly
captures the optional trailing letter as part of the code group, preserving the
full code `4.3.2a` in the `code` field.

### Known Limitations
- Double-letter suffixes (`4.3.2ab`) are not standard in UK exam specifications
  but would break this logic if encountered.
- Some OCR specs use a different notation where letters indicate separate content
  strands (not sub-points), e.g. `3a` in OCR Computer Science where `3a` is a
  standalone content area, not a child of `3`. The extractor currently treats
  all letter-suffix codes as sub-points.

### Example PDFs Where This Occurs
- OCR Economics A-Level (H460): `1.5a` (perfect competition), `1.5b` (monopoly),
  `1.5c` (oligopoly), `1.5d` (monopolistic competition) — all children of `1.5`
- OCR Economics GCSE (J205): `2.3a` (equilibrium analysis) — child of `2.3`
- AQA Mathematics A-Level (7357): `3.1.2a` — child of `3.1.2`

---

## Edge Case 3: Multiple Qualification Levels in One Document

### Description
Some OCR specifications cover both AS-Level and A-Level content in a single PDF,
with section headers indicating which content is AS-only vs full A-Level:

```
AS Level Content
1.1 Introduction to microeconomics ...
1.2 Supply and demand ...

A Level Only Content
2.5 Game theory and oligopoly ...
2.6 Labour market theory ...
```

Spec points from the AS-only section should be tagged `qualification_level=AS_LEVEL`,
while A-Level-only content should be `A_LEVEL`.

### Current Handling
`spec_extractor.py` scans each page for section-header markers:
- `AS_LEVEL_HEADERS` regex: `\b(AS\s+(?:content|level|only|specification))\b`
- `A_LEVEL_HEADERS` regex: `\b(A[- ]?Level\s+(?:content|only|specification))\b`

When a match is found, the `pending_qual` variable is updated and applied to
all subsequent spec points until the next qualification section header.

### Known Limitations
- The extractor starts with `qualification_level` from the CLI argument. If no
  header is found, all spec points get the same level even in a combined spec.
- Header detection is case-insensitive but may miss non-standard phrasings
  (e.g. "Content assessed at AS only" — `only` precedes `as`).
- OCR does not consistently use these headers across all combined specifications.
  In some PDFs, the AS/A-Level split is indicated by a column in a table rather
  than a section header, which the current logic does not detect.

### Workaround
When running `spec_extractor.py` on a combined AS+A-Level spec, run it twice:
```
python -m app.services.spec_extractor ocr_econ_alevel.pdf --board OCR --subject Economics \
  --level AS_LEVEL -o specpoints_econ_ocr_as.json

python -m app.services.spec_extractor ocr_econ_alevel.pdf --board OCR --subject Economics \
  --level A_LEVEL -o specpoints_econ_ocr_alevel.json
```
Then manually review and deduplicate records.

### Example PDFs Where This Occurs
- OCR Economics H460: AS and A-Level content combined in one PDF

---

## Edge Case 4: Pre-Reform vs Post-Reform Versions in the Same Subject Area

### Description
Major curriculum reforms in 2017 produced two distinct specification sets for most
subjects. The pre-reform specifications (pre-2017) use different numbering schemes,
topic structures, and assessment objectives. AQA Mathematics is a clear example:

Pre-reform (pre-2017):
```
1.  Pure Mathematics
1.1 Algebra: quadratics, simultaneous equations, inequalities
```

Post-reform (2017+):
```
3.1.1  Proof — algebraic proof by deduction, exhaustion, counter-example
3.1.2  Algebra and functions — laws of indices, surds, quadratics
```

Questions from pre-2017 papers must map only to pre-reform spec points.

### Current Handling
`spec_extractor.py` detects the publication year by:
1. Reading PDF metadata (`/CreationDate`, `/ModDate`, `/Keywords`) via pdfplumber
2. Searching first 10 pages for year patterns (e.g. "Published 2015")
3. Calling `_infer_spec_version(publication_year)`:
   - `year < 2017` → `PreReform2017`
   - `year == 2017` → `PostReform2017`
   - `year > 2017` → `Current`

The `--spec-version` CLI flag overrides automatic detection.

### Known Limitations
- OCR PDF metadata dates are often the PDF creation/modification date, not the
  specification publication year. A PDF from 2020 may contain a 2015 specification.
- Some boards republish old specifications in new PDFs with updated metadata dates.
- The `PostReform2017` vs `Current` distinction is coarse — boards release minor
  revisions each year without changing the major spec structure.

### Detection Recommendation
Inspect the PDF manually for explicit version strings:
- AQA: "For use from September 2017" in the header
- OCR: "Version N | Published YYYY" in the document footer
- Look for statement "This specification replaces ..." or "Superseded ..."

### Example PDFs Where This Occurs
- AQA Mathematics GCSE (8300): 2015 spec (post-reform) vs 2006 spec (pre-reform)
- AQA Mathematics A-Level (7357): 2017 spec vs pre-2017 C1/C2/C3/C4 modular spec

---

## Edge Case 5: Spec Points in Tables vs Prose Layout

### Description
Different boards and subjects use different layout conventions:

**Prose layout** (most common):
```
4.1.1  Students should understand the price mechanism as a means of allocating
       resources in a market economy.
```

**Table layout** (some OCR and AQA sections):
```
| Spec point | Content |
|------------|---------|
| 4.1.1      | Students should understand the price mechanism ... |
| 4.1.2      | Students should understand market failure ... |
```

pdfplumber's text extraction processes table cells as part of the linear text flow,
which can cause table-layout spec points to appear as garbled text (cell contents
merged without separators).

### Current Handling
`spec_extractor.py` first attempts pdfplumber's `page.extract_tables()` for each
page before falling back to `page.extract_text()`. For table-layout spec points:
1. Table extraction: first cell treated as code, remaining cells as description
2. Table-extracted codes are tracked in `table_codes_found` to prevent duplicate
   detection by the line-by-line text scan

### Known Limitations
- pdfplumber's table detection uses heuristics based on whitespace and lines. Complex
  multi-column table layouts (e.g. tables with merged cells, nested tables) may not
  be detected correctly.
- Borderless tables (whitespace-only column alignment) are harder to detect than
  tables with explicit borders.
- The "first cell = code" assumption breaks down when tables have header rows or
  when the first column contains non-code content.

### Boards Using Table Layout
- OCR Computer Science GCSE (J277): Assessment objectives laid out in a table
- AQA Mathematics A-Level (7357): Mathematical notation requirements in tables
- Some OCR Economics sections use numbered-list-within-table layouts

### Recommendation
After extraction, manually inspect `specpoints_*.json` files for entries where
`code` is unexpectedly long (> 10 chars) or `description` is unexpectedly short
(< 20 chars) — these likely indicate table-layout misidentification.

---

## Updating This Document

Add new edge cases following this template:

### Edge Case N: [Short title]

**Description**: What happens and why it's a problem.
**Current Handling**: How `spec_extractor.py` addresses it (or doesn't).
**Known Limitations**: Where the current approach fails.
**Example PDFs**: Which PDFs exhibit this edge case.

Update the **Last updated** date at the top of this document whenever a new
edge case is added.
