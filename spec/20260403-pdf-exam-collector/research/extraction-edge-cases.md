# Extraction Edge Case Registry

**Phase**: 2–3 — Question Extraction and Metadata Tagging  
**Task**: T073, T087 (Phase 3 additions)  
**Status**: Living document — update when new edge cases are discovered  
**Created**: 2026-04-03  
**Last updated**: 2026-04-04 (Phase 3 tagging edge cases added)

---

## Purpose

This registry catalogues known PDF parsing and question extraction edge cases specific to UK exam papers. Each entry documents: description, example paper context, current handling approach, and known limitations.

---

## Edge Case 1: Questions Spanning Page Breaks

**Description**: A question part begins on one page and continues on the next. For example, question stem on page 3 and the answer space on page 4, or sub-part (b) on page 3 and sub-part (c) on page 4.

**Example**: AQA Biology A-Level Paper 2 — Question 3 (typical for multi-part questions). OCR A-Level Biology Paper 2 fixture `multipart_question.pdf`.

**Current handling**:
- `extract_text_blocks()` extracts all pages into a single flat list with `page_number` field preserved.
- `detect_question_boundaries()` operates on the full flat list — page boundaries are transparent to the detector.
- `QuestionBoundary.page_range` records the start and end pages.
- `detect_question_groups()` groups sub-parts regardless of their page numbers.
- Multi-part grouping is based on structural pattern matching (sub-part labels), not page proximity.

**Known limitations**:
- If a continuation page begins with "Q3 continued" or "Continued from previous page" text, this text is not currently filtered. The phrase "3" would not be detected as a new boundary (same-line context constraint prevents it), but "continued" may appear as noise in the question stem.
- Remedy: add `ignore_patterns` entry `"^.*continued.*$"` to rule files.

---

## Edge Case 2: Figures Interrupting Question Text

**Description**: A diagram is embedded between the question stem and its sub-parts. The question structure is: stem → diagram → (a) → (b) → (c). The extraction must not split this into separate questions.

**Example**: AQA Chemistry Paper 1 — "The diagram shows the bonding in a molecule of water." [diagram] "(a) State the type of bond shown..."

**Current handling**:
- Text extraction skips image blocks (they appear as `ImageBlock` in PyMuPDF's dict, not text blocks).
- The question stem is captured as the text before the first sub-part label.
- Images are extracted separately by `image_extractor.py` and linked to the question via `QuestionBoundary.start_block_index` proximity.
- `group_detector._extract_stimulus_text()` captures only text between the top-level number and first sub-part — diagram placeholder not included in stimulus_text.

**Known limitations**:
- If a diagram has a caption ("Figure 1") that appears as a text block between the stem and sub-parts, it may be included in `stimulus_text`. This is acceptable — it provides context.
- If the diagram physically precedes the question number (rare — introductory images before Q1), it is not associated with the question automatically. The pipeline stores it as an unattached image asset.

---

## Edge Case 3: Footnotes and Endnotes

**Description**: Asterisked terms in question stems have footnote definitions at the bottom of the page. For example: "Calculate the activation energy* of the reaction." with "* activation energy is defined as..." at page bottom.

**Example**: AQA Chemistry exam papers routinely footnote technical terms.

**Current handling**:
- Footnotes appear at large y-coordinate values (near page bottom in pdfplumber's top-origin convention).
- Font size is typically smaller (8–9pt vs 12pt body text).
- Current `detect_question_boundaries()` does not explicitly filter footnotes — they are captured as part of the last question's block range.
- They do NOT get detected as question boundaries (no question number pattern match).

**Known limitations**:
- Footnote text is incorrectly included in the `question_stem` of the last question on the page.
- Remedy (planned): add a footer detection pass — identify text blocks in the bottom 15% of the page with smaller font size, flag them as `BlockType.FOOTER`, exclude from question stem assembly.

---

## Edge Case 4: Watermarks on Scanned PDFs

**Description**: Some older papers (pre-2010) and unofficial copies have diagonal text watermarks (e.g. "DRAFT", "SPECIMEN", "NOT FOR EXAMINATION") overlaid on the page. These degrade text extraction confidence and may be mistaken for question content.

**Example**: Certain pre-reform (pre-2017) papers sourced from third-party archives, not official board websites.

**Detection heuristic**:
- Low text extraction confidence: pdfplumber yields < 50 unique characters per page for what should be a dense question paper.
- High image-to-text ratio: `len(page.images) / len(page.chars)` > 0.5 on a non-diagram page.
- Diagonal text: if available via PDF drawing rotation metadata, rotated text blocks (angle ≠ 0°, ≠ 90°) are watermarks.

**Current handling**:
- No active watermark filtering implemented.
- Resources flagged with `metadata_confidence < 0.5` (set by metadata extractor) are flagged for manual review via `ExtractionStatus.FLAGGED_FOR_REVIEW`.
- The confidence scorer applies a text_extraction_yield penalty when yield is low.

**Known limitations**:
- Watermark text may fragment question text extraction, producing garbled question stems.
- Planned remedy: detect `page.rotation != 0` or diagonal text blocks via character position analysis; mask those regions before text extraction.

---

## Edge Case 5: Two-Column Layouts

**Description**: Some AQA Data Response questions and most MCQ sections use a two-column page layout. Left column contains Q1–Q5, right column contains Q6–Q10. Without column splitting, the extractor reads across columns producing garbled question order.

**Example**: AQA Biology Paper 1 Multiple Choice section — 25 MCQs arranged in two columns of roughly equal width.

**Current handling**:
- `detect_columns()` in `text_extractor.py` identifies two-column pages via horizontal gap analysis.
- Returns `cols=2` when a gap spanning >15% of page width appears in the middle third of the page.
- When `cols=2`, text blocks should be sorted by column first (x < page_width/2 → column 1; x >= page_width/2 → column 2), then by y-position within each column.

**Known limitations**:
- `detect_columns()` is implemented but `extract_text_blocks()` does not yet re-sort blocks by column. This is a known gap — blocks are returned in pdfplumber's natural order (approximately top-to-bottom, left-to-right but not column-aware).
- Remedy: in `extract_text_blocks()`, when `detect_columns(pdf_bytes, page_number) == 2`, re-sort blocks: all blocks with `x < page_width/2` before blocks with `x >= page_width/2`, each sorted by y within their column group.
- **Status**: Tracked as Phase 2 known gap; to be resolved before Phase 6 (UI display).

---

## Edge Case 6: Hybrid Scanned-and-Digital PDFs

**Description**: Some papers have a digitally typeset cover page (with metadata — board, subject, year, component) but question pages are scanned images (JPEG embedded in PDF). Text extraction fails silently on scanned pages — pdfplumber returns empty text.

**Example**: Some pre-2015 OCR papers were distributed as digital cover + scanned content.

**Detection heuristic**:
- Compare `len(page.extract_text() or "")` across pages.
- If pages 1–2 yield > 100 characters but pages 3+ yield < 20 characters → hybrid.
- Alternatively: count `len(page.images)` vs `len(page.chars)`. If images >> chars on non-cover pages → scanned content.

**Current handling**:
- `metadata_extractor.py` extracts metadata from the first two pages (which are digital) — this works correctly.
- Question extraction on scanned pages returns 0 boundaries.
- `ExtractionStatus` set to `FLAGGED_FOR_REVIEW` by the confidence scorer (low text_extraction_yield).

**Known limitations**:
- No OCR is applied to scanned pages. This is by design (Phase 2 is algorithmic only — no ML/OCR).
- Questions from scanned-page PDFs are not extracted. The resource is flagged for manual processing.
- Planned (post-Phase 2): admin interface will allow manual question entry for flagged resources.

---

## Additional Edge Cases Discovered During Development

### Edge Case 7: Multi-tier Question Numbering (OCR)

Some OCR papers use nested numbering: `1(a)(i)`, `1(a)(ii)`. The sub-part regex `_SUBPART_RE` handles `(i)`, `(ii)`, `(iii)` as sub-parts but does not distinguish between `(a)(i)` nesting and `(a)` standalone. All are treated as same-level sub-parts. QuestionGroup only captures one level of nesting. Tracked for Phase 3 enhancement.

### Edge Case 8: Marks on Separate Lines

AQA sometimes places the marks annotation on its own line after the question text:
```
State the number of electrons in an atom of X.
                                                [1 mark]
```
The marks annotation "[1 mark]" appears as a separate text block at a large x-offset (right-aligned). The `_find_marks_near()` function joins tokens across a 30-block window — this correctly picks up right-aligned marks.

### Edge Case 9: Bold Question Numbers Mid-Paragraph

In some CCEA and WJEC papers, question numbers appear in bold mid-paragraph style without a line break. These are not at x < 50pt. The left-margin constraint filters them correctly — they are not misdetected as boundaries. However, the question may have its stem split. Tracked as board-specific rule gap.

---

---

## Phase 3 — Metadata Tagging Edge Cases

The following edge cases were identified and documented during Phase 3 (T075–T087) metadata tagging implementation. All handling is algorithmic.

---

### Edge Case T3-1: MCQ Question Type Misclassification — Insufficient Option Labels

**Description**: Some exam papers present MCQ options without the standard A/B/C/D labels. For example, questions may list options as "1/2/3/4", "I/II/III/IV", or unnamed bullets. The classifier requires at least 3 labelled options matching A, B, C, or D (upper or lower case) to classify as MCQ.

**Example**: CAIE IGCSE Multiple Choice Papers sometimes use numbered options (1–4) rather than lettered options for certain question styles.

**Current handling**: If fewer than 3 A/B/C/D labels are found, the question falls through to the next classifier (DiagramBased, DataResponse, Calculation, ExtendedWriting, or Structured). The question stem and answer space will determine the resulting type. In most cases, a "choose one" question with non-standard labels resolves to Structured.

**Known limitations**: True MCQ questions labelled with non-alphabetic options are not classified as MCQ. This affects confidence scoring and paper builder MCQ filtering. Mitigation: board-specific extraction rules can pre-normalise option labels to A/B/C/D during the extraction stage (Phase 2, rule_loader.py).

---

### Edge Case T3-2: Extended Writing vs. Calculation Ambiguity — High-Mark Show-That Questions

**Description**: Questions of the form "Show that [result] = [value]" have marks >= 8 and contain mathematical working, but are derivation/proof questions (Calculation type), not Extended Writing. Because "show that" is in `_CALCULATION_KEYWORDS`, the Calculation check fires before Extended Writing. However, if the question also contains essay keywords ("evaluate", "discuss"), the Extended Writing check can misfire.

**Example**: AQA A-Level Maths — "Show that the sum of the first 20 terms of the arithmetic series is 1130. [8 marks]" — correctly classified as Calculation. Contrast: AQA Economics A-Level — "Evaluate whether a rise in interest rates will reduce inflation. Show your reasoning. [12 marks]" — should be ExtendedWriting, not Calculation.

**Current handling**: The classifier priority order is Calculation (step 4) before ExtendedWriting (step 5). "Show that" in the stem triggers Calculation classification. For the economics example, "show" does not appear in `_CALCULATION_KEYWORDS` alone — the extended writing classification fires because "evaluate" is an essay keyword and marks >= 8. This is correct.

**Known limitations**: If both a calculation keyword and an essay keyword are present ("Evaluate and calculate..."), Calculation takes priority. This may misclassify extended analytical questions. Admin review (is_flagged_for_review) provides a correction path. Logged for potential rule refinement.

---

### Edge Case T3-3: Pre-Reform Detection — Ambiguous Year-Coded Filenames

**Description**: The `is_pre_reform` flag is inherited from the parent Resource, which sets it during Phase 1 metadata extraction using the `detect_pre_reform(year)` function. The threshold is year < 2017. However, some boards issued post-2017 papers under old specification codes (e.g. AQA issued 2017 specimen papers using pre-2017 numbering conventions).

**Example**: A specimen paper issued in 2016 for the new 2017 specification may be filed with year=2016 in the filename, triggering `is_pre_reform=True`, even though it is actually a post-reform specimen.

**Current handling**: `assign_metadata()` propagates whatever `is_pre_reform` value is on the source Resource. No override logic exists at the question level. If the resource-level classification is wrong, all its questions will also be incorrectly tagged.

**Known limitations**: No question-level pre-reform override. Resolution requires admin correction of the parent Resource record (will be surfaced in the Phase 14 admin interface). For spec mapping (Phase 4), pre-reform questions are matched only to PreReform2017 spec points — an incorrect flag here will cause mapping failures.

---

### Edge Case T3-4: Topic Tag Over-Matching — Broad Keywords Spanning Multiple Subjects

**Description**: High-frequency mathematical terms appear as keywords in multiple taxonomy nodes across different subjects. For example, "proportion" appears in both Mathematics > Number > Ratio and Proportion and in Economics > Supply and Demand (price proportional to demand). A question using "proportion" will match both taxonomy nodes if both taxonomies are loaded.

**Example**: "The price of apples is proportional to their weight. Calculate the price of 3 kg." — matches both Mathematics > Number > Ratio and Proportion and (incorrectly) Economics > Demand if the wrong taxonomy is loaded.

**Current handling**: `assign_topic_tags()` takes a single taxonomy argument; the calling code (metadata_tagging_stage) is responsible for selecting the correct taxonomy based on the question's subject field (inherited from the resource). Only one subject taxonomy is loaded per batch in normal pipeline operation.

**Known limitations**: If a question's subject is unknown (subject=None on the resource), the taxonomy selection logic in the Celery task layer must default to a safe choice (e.g. no taxonomy, returning empty topic_tags). This is preferred over cross-subject false positives.

---

### Edge Case T3-5: Confidence Threshold — Very Short Questions Without Marks

**Description**: Single-word or very short question stems (e.g. "Name one...") with no marks annotation produce low confidence scores because mark detection fails. These are typically worth 1 mark but the mark annotation is missing from the PDF (it appears in the mark scheme only). `extraction_confidence` is set below 0.7, triggering admin review flagging.

**Example**: OCR GCSE Computer Science — "Name one input device. [1]" — if the "[1]" mark annotation is not captured by the text extractor, `marks_detected=False` in ConfidenceInput, lowering the confidence score below threshold.

**Current handling**: These questions are correctly flagged as PendingReview by `flag_low_confidence_question()`. Admin review can approve them with the correct marks value entered manually. The short-stem heuristic (stem length < 20 chars) is a known signal — future refinement could partially restore confidence for very-short MCQ-pattern questions where a single answer line is detected.

**Known limitations**: Systematic over-flagging of 1-mark short-answer questions is expected. Admin workload will be concentrated on these. Phase 14 admin interface should batch-approve short-answer questions after random-sample review.

---

## Update Protocol

Add a new edge case when:
1. A test failure reveals an unexpected PDF structure.
2. A crawl anomaly results in a parsing failure.
3. Manual review of extracted questions identifies systematic errors.

Format: follow the template used above (description, example, current handling, known limitations).

Reference this document from Phase 2 technical notes and link from the admin interface's "Extraction Quality" page (Phase 14).
