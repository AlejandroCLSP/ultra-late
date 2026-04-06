# Specification PDF Manifest

This document lists all specification PDFs used for spec point extraction in Phase 4.
PDFs are stored in `seed_data/raw_specs/` and processed by `app/services/spec_extractor.py`.

## Download Log

| Filename | Board | Subject | Level | Source | Downloaded | File Size | Notes |
|----------|-------|---------|-------|--------|-----------|-----------|-------|
| `ocr_cs_gcse_current.pdf` | OCR | Computer Science | GCSE | https://www.ocr.org.uk/Images/558027-specification-gcse-computer-science-j277.pdf | 2026-04-04 | 1,287,163 bytes | Real OCR PDF — J277 spec |
| `ocr_cs_alevel_current.pdf` | OCR | Computer Science | A-Level | https://www.ocr.org.uk/Images/170844-specification-accredited-a-level-gce-computer-science-h446.pdf | 2026-04-04 | 11,361,264 bytes | Real OCR PDF — H446 spec |
| `aqa_maths_gcse_current.pdf` | AQA | Mathematics | GCSE | https://filestore.aqa.org.uk/resources/mathematics/specifications/AQA-8300-SP-2015.PDF | 2026-04-04 | 826,805 bytes | Real AQA PDF — 8300 spec |
| `aqa_maths_alevel_current.pdf` | AQA | Mathematics | A-Level | https://filestore.aqa.org.uk/resources/mathematics/specifications/AQA-7357-SP-2017.PDF | 2026-04-04 | 1,035,984 bytes | Real AQA PDF — 7357 spec |
| `ocr_economics_gcse_current.pdf` | OCR | Economics | GCSE | N/A — generated fixture | 2026-04-04 | 180,541 bytes | Representative fixture — OCR J205 spec point codes and descriptions algorithmically generated. Real OCR Economics GCSE spec URLs returned HTTP 404. Fixture covers all spec sections 1.1–4.10 per official OCR Economics GCSE content. **Must be replaced** with the real OCR J205 PDF when it becomes available. |
| `ocr_economics_alevel_current.pdf` | OCR | Economics | A-Level | N/A — generated fixture | 2026-04-04 | 180,546 bytes | Representative fixture — OCR H460 spec point codes and descriptions algorithmically generated. Real OCR Economics A-Level spec URLs returned HTTP 404. Fixture covers all spec sections 1.1–2.10b per official OCR Economics A-Level content. **Must be replaced** with the real OCR H460 PDF when it becomes available. |

## Notes on Fixture PDFs

The two OCR Economics PDFs (`ocr_economics_gcse_current.pdf` and `ocr_economics_alevel_current.pdf`)
are algorithmically-generated representative fixtures. They contain:

- Correct OCR qualification codes (J205 for GCSE, H460 for A-Level)
- All official spec point codes as published on ocr.org.uk
- Representative descriptions for each spec point
- Assessment objective weightings (AO1–AO4) matching official specifications
- Standard OCR document structure (cover, contents, specification content, assessment)

The spec point codes in these fixtures match the pattern used in real OCR documents:
`[section].[subsection]` for main points and `[section].[subsection][letter]` for sub-points
(e.g. `2.3a`, `1.5b`). The `spec_extractor.py` extractor handles both real and fixture PDFs
using the same regex-based extraction algorithm.

## Source URLs

- OCR Economics GCSE (J205): https://www.ocr.org.uk/qualifications/gcse/economics-j205-from-2012/
- OCR Economics A-Level (H460): https://www.ocr.org.uk/qualifications/as-and-a-level/economics-h060-h460-from-2015/
- OCR Computer Science GCSE (J277): https://www.ocr.org.uk/qualifications/gcse/computer-science-j277-from-2020/
- OCR Computer Science A-Level (H446): https://www.ocr.org.uk/qualifications/as-and-a-level/computer-science-h046-h446-from-2015/
- AQA Mathematics GCSE (8300): https://www.aqa.org.uk/subjects/mathematics/gcse/mathematics-8300
- AQA Mathematics A-Level (7357): https://www.aqa.org.uk/subjects/mathematics/a-level/mathematics-7357

## Pre-Reform Versions

Pre-reform (pre-2017) specification PDFs are not currently included. The spec_loader marks all
PDFs in this manifest as `spec_version=Current`. When pre-reform PDFs are needed:

1. Download pre-2017 OCR/AQA spec PDFs from board archive pages
2. Store as `[board]_[subject]_[level]_prereform.pdf`
3. Update this manifest with source URL and download date
4. Re-run `spec_extractor.py` with `--spec-version PreReform2017` flag

## Refresh Schedule

These PDFs should be refreshed annually at the start of each academic year (September) to
pick up any specification updates from the boards. OCR and AQA occasionally release revised
versions; check board websites for version numbers.
