# Crawl Edge Cases: AQA and OCR URL Patterns

**Document type**: Living reference — update whenever a new crawl anomaly is discovered  
**Phase**: Phase 1 — Crawler + Ingestion Pipeline  
**Task**: T042  
**Last updated**: 2026-04-03  

---

## Overview

This document catalogues known edge cases in crawling AQA and OCR past paper pages.
It is a living reference maintained by the crawl operations team. Update this document
whenever a new URL structure change, soft-auth pattern, or pagination anomaly is
discovered during a crawl cycle.

---

## 1. URL Structure Changes Post-Exam Season

AQA and OCR reorganise their URL structures after each examination series.
This is the primary cause of crawl anomalies.

### AQA URL Evolution (2022–2025)

| Period | URL Pattern | Notes |
|--------|------------|-------|
| Pre-2022 | `https://www.aqa.org.uk/subjects/{subject}/past-papers` | No trailing slash; subject as hyphen-separated slug |
| 2022 | `https://www.aqa.org.uk/subjects/{subject}/past-papers/` | Trailing slash added; redirect from old form |
| 2022–2023 | `https://filestore.aqa.org.uk/sample-papers/{FILENAME}.PDF` | Primary PDF host; uppercase filenames |
| 2023 onwards | `https://filestore.aqa.org.uk/resources/sample-papers/{YEAR}/{FILENAME}.PDF` | Year subdirectory added for new series |
| 2024 onwards | `https://filestore.aqa.org.uk/resources/sample-papers/{FILENAME}.PDF` | Year subdirectory removed again |

**Adapter handling**: The AQA adapter discovers URLs by parsing the landing page HTML.
It does not construct PDF URLs directly, so URL migrations are transparent as long as
the landing page links are updated. The adapters should tolerate 301/302 redirects
and follow them (httpx `follow_redirects=True`).

**Known redirect pattern**: After each exam series (approx. July for June series, 
December for November series), AQA updates resource URLs from `/sample-papers/`
to `/resources/{year}/`. Old URLs typically return 301 redirects for 12 months
before being removed. The anomaly detector will flag count changes during this
transition window.

### OCR URL Evolution (2022–2025)

| Period | URL Pattern | Notes |
|--------|------------|-------|
| Pre-2022 | `https://www.ocr.org.uk/Images/xxx/{FILENAME}.pdf` | Images directory; `xxx` is a numeric ID |
| 2022 | `https://www.ocr.org.uk/Images/{numeric-id}/{FILENAME}.pdf` | More explicit numeric IDs in path |
| 2023 | `https://www.ocr.org.uk/qualifications/{name}/documents/{FILENAME}.pdf` | Moved to qualifications tree |
| 2024 onwards | `https://www.ocr.org.uk/Images/{FILENAME}.pdf` | Returned to flat Images directory |

**Adapter handling**: OCR adapter uses BeautifulSoup to find all `.pdf` anchor tags
on the qualification page. URL changes only affect the adapter when the landing page
itself changes its link structure, not the PDF host paths.

---

## 2. Papers Behind Soft-Auth

Some resources appear in publicly listed past-papers pages but require a logged-in
teacher account to download. These are NOT crawled (public-access only policy).

### Detection Heuristics

The following conditions signal a soft-auth block. When detected, set
`AvailabilityStatus = LoginRequired` on the Resource record.

| Signal | Description | Detection Method |
|--------|-------------|-----------------|
| 302 redirect to login | Response URL contains `/login`, `/signin`, `/my-aqa`, `/my-ocr` | Check `response.url` after redirect |
| Content-type mismatch | Server returns HTML for a claimed PDF URL | Check `Content-Type` header; PDF URLs should return `application/pdf` or `application/octet-stream` |
| File size too small | A valid exam paper PDF is always >50KB; files <5KB are suspicious | Check `len(response.content) < 5120` |
| HTML body in PDF response | PDF starts with `<!DOCTYPE html>` instead of `%PDF-` | Check first 5 bytes of response content |

### Known Restricted Resources (as of 2025)

- **AQA**: Papers from the most recent examination series (typically within 6 months of the exam date) are initially restricted. They become publicly available after the results day embargo lifts. They are listed in the HTML but return 403 or redirect when accessed.
- **OCR**: Some non-examination assessment (NEA) materials require teacher login. These are not past papers and should be ignored by the crawler (excluded via URL pattern: `/nea/`, `/coursework/`).

---

## 3. Subject Landing Page URL Patterns

### AQA Subject Pages

Base pattern: `https://www.aqa.org.uk/subjects/{subject-slug}/past-papers/`

Common subject slugs:
- Mathematics A-level: `/subjects/mathematics/a-level/mathematics-7357/past-papers-and-mark-schemes`
- Physics A-level: `/subjects/physics/a-level/physics-7408/past-papers-and-mark-schemes`  
- Chemistry A-level: `/subjects/chemistry/a-level/chemistry-7405/past-papers-and-mark-schemes`
- Biology A-level: `/subjects/biology/a-level/biology-7402/past-papers-and-mark-schemes`
- GCSE Mathematics: `/subjects/mathematics/gcse/mathematics-8300/past-papers-and-mark-schemes`
- GCSE Biology: `/subjects/science/gcse/biology-8461/past-papers-and-mark-schemes`

**Note**: AQA changed the URL structure for some subjects in 2023. 
Old format: `/subjects/{subject}/past-papers/`
New format: `/subjects/{subject}/{level}/{subject-code}/past-papers-and-mark-schemes`
Both forms are valid and should be configured in `AQA_LANDING_URLS`.

### OCR Subject/Qualification Pages

Base pattern: `https://www.ocr.org.uk/qualifications/{level}/{subject}-{code}-from-{year}/`

Common patterns:
- Physics A-level: `/qualifications/as-and-a-level/physics-a-h157-h557-from-2015/`
- Maths A-level: `/qualifications/as-and-a-level/mathematics-a-h230-h240-from-2017/`
- GCSE Maths: `/qualifications/gcse/mathematics-j560-from-2015/`
- GCSE Biology: `/qualifications/gcse/biology-a-j247-from-2016/`

**Note**: OCR includes the reform year in the URL slug (`from-2017`, `from-2015`).
This means subjects with the same name have different URLs for pre- and post-reform
qualifications. Always use the post-reform URL (from-2017 or later) as the primary.

---

## 4. Pagination Patterns

### AQA Pagination

AQA uses numeric URL query parameters for pagination.

**Pattern**: `?page=N` (1-indexed)  
**Example**: `https://www.aqa.org.uk/subjects/physics/a-level/physics-7408/past-papers-and-mark-schemes?page=2`

**Detection**: Look for `<a class="next-page">` or `<a rel="next">` elements.
If absent, check for links containing `?page=` with a higher number than the current page.

**Typical page count**: AQA subjects typically have 2–4 pages of past papers.
The anomaly detector should be configured to expect at least 2 pages for
any subject with papers from 2017 onwards.

### OCR Pagination

OCR does not use numbered pagination. All papers for a qualification are listed
on a single page (or a small number of series-specific sub-pages).

**Known exception**: Some OCR subjects with very long paper histories (>10 years)
load additional content via AJAX. The current adapter does not support AJAX loading.
For these subjects, only the initially loaded content will be captured.

**Workaround**: OCR provides separate year-specific pages for some qualifications.
These should be added as separate entries in `OCR_LANDING_URLS`.

---

## 5. Known Unavailable/Embargoed Resources

### Detection

Recent papers (typically within 6 months of the examination date) are listed on
the past-papers page but return 403 or redirect to a login page when accessed.

| Status | HTTP Indicator | Action |
|--------|---------------|--------|
| Embargoed | 403 Forbidden | Set `AvailabilityStatus = LoginRequired`; retry after 6 months |
| Moved | 301/302 redirect to different PDF | Follow redirect; update `source_url` if PDF is found |
| Removed | 404 Not Found | Set `AvailabilityStatus = Unavailable`; do not retry |
| Login required | Redirect to `/login` | Set `AvailabilityStatus = LoginRequired` |

### Re-check Schedule

Resources marked `LoginRequired` or `Unavailable` should be re-checked on a monthly
basis for the first 12 months after initial discovery, as boards make papers publicly
available on a rolling schedule.

---

## 6. Special File Types to Exclude

The following URL patterns on past-papers pages should NOT be downloaded as they
are not exam PDFs:

| Pattern | Description | Action |
|---------|-------------|--------|
| `/grade-boundaries/` | Grade boundary documents | Skip — different data type |
| `/principal-examiner-reports/` | Legacy format | Skip — usually duplicated in ExaminerReport |
| `accessibility-guide` | Accessibility information | Skip |
| `-accessibility.pdf` | Accessible format versions | Download with `is_accessibility_format=True` flag (future feature) |
| `large-print` in filename | Large print versions | Download with `is_large_print=True` flag (future feature) |
| `braille` in filename | Braille versions | Skip for Phase 1 |

---

## Update Log

| Date | Change | Author |
|------|--------|--------|
| 2026-04-03 | Initial document created | Phase 1 implementation |

---

*This document is a living reference. Update it whenever a new crawl anomaly is
discovered or a board changes its URL structure. File new observations as issues
in the project tracker.*
