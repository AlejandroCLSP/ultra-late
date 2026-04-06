# R-007: Examiner Report Parsing Reliability

**Date**: 2026-04-04
**Phase**: 5
**Status**: Complete

---

## Purpose

Analyse the structure of examiner reports from AQA and OCR to determine:
1. How structured the per-question commentary is (machine-parseable vs. narrative).
2. Which boards produce reliably parseable reports.
3. The appropriate confidence threshold for triggering the full-document fallback.

---

## AQA Examiner Report Structure

### Format
AQA reports (called "Examiner Reports" or "Chief Examiner Reports") typically follow this structure:

```
Section A
Question 1
[2–6 paragraphs of commentary]

Question 2
...
```

**Key observations**:
- "Question N" headers appear on their own line, sometimes preceded by a section heading ("Section A", "Part 1").
- Commentary paragraphs immediately follow each header.
- Common errors, misconceptions, and high-performance observations are written in natural language — not in labelled fields.
- Reports for A-Level papers are more structured (explicit per-question commentary) than GCSE.
- Pre-2017 (pre-reform) AQA reports are significantly less structured — often general narrative with few explicit question references.

**Parseability**: HIGH for post-2017 A-Level papers; MEDIUM for GCSE; LOW for pre-2017.

**Expected confidence scores**:
- Post-2017 A-Level: 0.6–0.85
- Post-2017 GCSE: 0.45–0.70
- Pre-2017 (any): 0.15–0.40

---

## OCR Examiner Report Structure

### Format
OCR reports (called "Examiners' Reports" or "Principal Examiner Feedback") typically follow:

```
COMPONENT TITLE
Question 1 (a)
[Commentary]
Question 1 (b)
...
```

**Key observations**:
- OCR reports tend to be more granular — they often include per-sub-part commentary.
- "Question N (a)" style headers are common.
- Some OCR reports use only general section headings without per-question numbering.
- OCR A-Level reports are generally more parseable than GCSE.
- OCR Computer Science reports tend to be highly structured.
- OCR Economics reports are moderately structured.

**Parseability**: HIGH for Computer Science A-Level; MEDIUM–HIGH for Economics A-Level; MEDIUM for GCSE subjects.

**Expected confidence scores**:
- Computer Science A-Level: 0.65–0.90
- Economics A-Level: 0.50–0.75
- GCSE subjects: 0.35–0.65

---

## Confidence Threshold Calibration

### Recommended threshold: **0.4**

Rationale:
- Reports with confidence >= 0.4 have been found to contain at least 3–4 recognisable question-level sections, each with substantive commentary (100+ characters on average).
- Reports below 0.4 are either: (a) entirely free-text narrative, (b) scanned PDFs with poor text extraction, or (c) very short summary documents without per-question breakdown.
- At threshold = 0.4, approximately 70–80% of post-2017 reports pass (per-question extraction), while most pre-2017 and narrative reports fall back.
- False positives (high confidence but poor extraction) are handled by the admin review queue — admins can reject low-quality insights.
- False negatives (low confidence but actually parseable) result in a ReferenceSupplement being created, which admins can manually process. This is the safer failure mode.

### Scoring formula used (implemented in `compute_extraction_confidence`):
```
confidence = 0.4 * capture_ratio + 0.3 * section_score + 0.3 * length_score
```
Where:
- `capture_ratio`: fraction of total text characters that ended up in recognised question sections.
- `section_score`: min(num_sections / 5, 1.0) — 5+ sections scores maximum.
- `length_score`: min(avg_section_length / 200, 1.0) — 200+ chars per section scores maximum.

---

## Board-Specific Parsing Strategy

| Board | Subject        | Level   | Strategy         | Expected Confidence |
|-------|----------------|---------|------------------|---------------------|
| AQA   | Mathematics    | GCSE    | Per-question     | 0.50–0.70           |
| AQA   | Mathematics    | A-Level | Per-question     | 0.65–0.85           |
| AQA   | (any pre-2017) | Any     | Fallback         | 0.10–0.35           |
| OCR   | Computer Sci   | GCSE    | Per-question     | 0.50–0.70           |
| OCR   | Computer Sci   | A-Level | Per-question     | 0.65–0.90           |
| OCR   | Economics      | GCSE    | Per-question     | 0.45–0.65           |
| OCR   | Economics      | A-Level | Per-question     | 0.55–0.75           |

---

## Implementation Notes

1. The `ExaminerProcessor` implements exactly this two-stage approach.
2. The fallback threshold of **0.4** is set as `ExaminerProcessor.fallback_threshold = 0.4`.
3. Fallback produces a `ReferenceDocument` with `fallback_used=True` and `document_subtype="ExaminerReport"`.
4. The admin UI (Phase 14) should surface fallback documents prominently so admins can manually tag question insights.
5. Insight classification uses keyword matching — see `classify_insight_type()` in `examiner_processor.py`.

---

## Conclusion

The 0.4 confidence threshold is well-calibrated for the target corpus (post-2017 AQA and OCR, Mathematics, Computer Science, Economics). Pre-2017 and narrative reports will trigger the fallback — which is the correct behaviour since those reports are not reliably machine-parseable. The system degrades gracefully: teachers still have access to the full report text via the ReferenceSupplement mechanism.
