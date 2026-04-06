# Specification: Rebuild AQA Crawler Adapter for Search API / URL Enumeration

| Field                | Value                                     |
|----------------------|-------------------------------------------|
| **Spec ID**          | 20260404-aqa-adapter                      |
| **Status**           | Ready for Review                          |
| **Author**           | Claude Code                               |
| **Created**          | 2026-04-04                                |
| **Last Updated**     | 2026-04-04                                |
| **Affected Files**   | `app/services/crawler/aqa_adapter.py`     |
| **Related Tests**    | `tests/integration/test_aqa_adapter.py`   |

---

## 1. Problem Statement

The existing `AQABoardAdapter` in `app/services/crawler/aqa_adapter.py` discovers exam papers by crawling static HTML pages at `https://www.aqa.org.uk/subjects/{subject}/past-papers/` and extracting `<a href="...pdf">` links via BeautifulSoup. AQA has removed all static past-papers listing pages. The only working discovery page is `https://www.aqa.org.uk/find-past-papers-and-mark-schemes`, which is a JavaScript-powered search tool that loads results via XHR/fetch requests to an internal API.

As a direct consequence, `discover_resources()` returns an empty list for every AQA subject -- the HTML contains no PDF links because the page content is rendered client-side. The OCR adapter is unaffected (OCR still serves static HTML with PDF links).

### 1.1 Impact

- **Zero AQA papers discovered**: The crawler produces no results for AQA subjects.
- **Seed data stale**: Any AQA papers in the database are from prior crawl runs and will not update.
- **GCSE and A-Level Mathematics affected**: These are Phase 1 subjects and the primary use case.

### 1.2 Root Cause

AQA migrated their past-papers discovery from server-rendered HTML pages to a client-side JavaScript search application. The static URLs that the adapter relied on (e.g., `https://www.aqa.org.uk/subjects/mathematics/past-papers/`) now return pages with empty content containers that are populated by JavaScript after page load.

---

## 2. Proposed Solution

Replace the HTML-scraping `discover_resources()` implementation with a two-strategy approach:

1. **Primary Strategy -- Search API Integration**: Reverse-engineer the XHR endpoint that `https://www.aqa.org.uk/find-past-papers-and-mark-schemes` calls, and query it directly with `httpx`.
2. **Fallback Strategy -- URL Enumeration**: Construct candidate PDF URLs from known spec codes, sessions, years, and document types against the AQA filestore (`https://filestore.aqa.org.uk/`), then verify each URL with an HTTP HEAD request.

The fallback strategy is the reliable default. The search API strategy is preferred when available because it may surface documents with non-standard filenames. Both strategies return the same resource dict format.

### 2.1 Strategy Selection

```
if search_api_available():
    resources = discover_via_search_api()
else:
    resources = discover_via_url_enumeration()
```

The adapter will attempt the search API first. If the API returns an error, times out, or returns zero results, the adapter falls through to URL enumeration automatically.

---

## 3. Scope

### 3.1 In Scope (Phase 1)

| Qualification          | Spec Code | Components                                |
|------------------------|-----------|-------------------------------------------|
| GCSE Mathematics       | 8300      | 1F, 1H, 2F, 2H, 3F, 3H                  |
| A-Level Mathematics    | 7357      | 1, 2, 3                                  |

| Document Types | Abbreviation | Description       |
|----------------|-------------|-------------------|
| Question Paper | QP          | The exam itself   |
| Mark Scheme    | MS          | Official answers  |
| Examiner Report| ER          | Chief examiner commentary |
| Insert         | INS         | Data/stimulus booklet |

| Sessions | Years (two-digit) |
|----------|-------------------|
| JUN, NOV | 17, 18, 19, 20, 21, 22, 23, 24, 25 |

### 3.2 Deferred

- A-Level Further Mathematics (7367/1, 7367/2, 7367/3) -- add in Phase 2.
- Other AQA subjects (Sciences, English, etc.).
- Automatic new-year detection (e.g., auto-adding year 26 when papers become available).

### 3.3 Out of Scope

- Changes to `BaseBoardAdapter` interface.
- Changes to `OCRBoardAdapter`.
- Changes to `metadata_extractor.py` (existing AQA filename regex already handles the naming convention).
- Celery/Redis integration (this adapter runs synchronously).
- PDF download logic (`download_resource()` is unchanged -- filestore URLs still work).

---

## 4. Detailed Design

### 4.1 Architecture Overview

```
AQABoardAdapter
    |
    +-- discover_resources()          <-- REWRITTEN
    |       |
    |       +-- _discover_via_search_api()    [Primary]
    |       |       |
    |       |       +-- _call_search_api(subject, level)
    |       |       +-- _parse_api_response(json_data)
    |       |
    |       +-- _discover_via_url_enumeration()  [Fallback]
    |               |
    |               +-- _generate_candidate_urls()
    |               +-- _verify_url_exists(url)   [HEAD request]
    |
    +-- download_resource()           <-- UNCHANGED
    +-- extract_metadata_from_*()     <-- UNCHANGED
    +-- get_board_name()              <-- UNCHANGED
    +-- get_domain()                  <-- UNCHANGED
    +-- get_rate_limit()              <-- UNCHANGED
```

### 4.2 Spec Code Registry

A new module-level constant defines the enumeration space:

```python
AQA_SPEC_REGISTRY: dict[str, dict] = {
    "gcse-maths": {
        "spec_code": "8300",
        "qualification": "GCSE",
        "subject": "Mathematics",
        "components": [
            {"code": "1F", "tier": "Foundation", "paper": 1},
            {"code": "1H", "tier": "Higher",     "paper": 1},
            {"code": "2F", "tier": "Foundation", "paper": 2},
            {"code": "2H", "tier": "Higher",     "paper": 2},
            {"code": "3F", "tier": "Foundation", "paper": 3},
            {"code": "3H", "tier": "Higher",     "paper": 3},
        ],
    },
    "alevel-maths": {
        "spec_code": "7357",
        "qualification": "A-Level",
        "subject": "Mathematics",
        "components": [
            {"code": "1", "paper": 1},
            {"code": "2", "paper": 2},
            {"code": "3", "paper": 3},
        ],
    },
}

AQA_DOC_TYPES = ["QP", "MS", "ER", "INS"]
AQA_SESSIONS = ["JUN", "NOV"]
AQA_YEARS = ["17", "18", "19", "20", "21", "22", "23", "24", "25"]
AQA_FILESTORE_BASE = "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes"
```

### 4.3 URL Enumeration Strategy (Fallback -- Detailed)

#### 4.3.1 Filename Pattern

AQA filestore filenames follow a consistent convention:

```
AQA-{SPECCODE}{COMPONENT}{TIER}-{DOCTYPE}-{SESSION}{YEAR}.PDF
```

Examples:

| Qualification | Component | Filename                        |
|---------------|-----------|---------------------------------|
| GCSE 8300/1F  | Paper 1 Foundation | `AQA-83001F-QP-JUN23.PDF` |
| GCSE 8300/2H  | Paper 2 Higher     | `AQA-83002H-QP-JUN23.PDF` |
| GCSE 8300/3F  | Paper 3 Foundation | `AQA-83003F-MS-JUN23.PDF` |
| A-Level 7357/1| Paper 1            | `AQA-73571-QP-JUN23.PDF`  |
| A-Level 7357/2| Paper 2            | `AQA-73572-MS-NOV22.PDF`  |

#### 4.3.2 Candidate URL Generation

```python
def _generate_candidate_urls(self) -> list[dict[str, Any]]:
    """Generate all candidate PDF URLs from the spec registry.

    Produces the Cartesian product of:
        specs x components x doc_types x sessions x years

    Returns:
        List of dicts: {url, filename, board, source_page_url,
                        spec_code, component, doc_type, session, year}
    """
    candidates = []
    for spec_key, spec in AQA_SPEC_REGISTRY.items():
        for component in spec["components"]:
            for doc_type in AQA_DOC_TYPES:
                for session in AQA_SESSIONS:
                    for year in AQA_YEARS:
                        code = f"{spec['spec_code']}{component['code']}"
                        filename = f"AQA-{code}-{doc_type}-{session}{year}.PDF"
                        url = f"{AQA_FILESTORE_BASE}/{filename}"
                        candidates.append({
                            "url": url,
                            "filename": filename,
                            "board": "AQA",
                            "source_page_url": AQA_FILESTORE_BASE,
                            "spec_code": spec["spec_code"],
                            "component": component["code"],
                            "doc_type": doc_type,
                            "session": session,
                            "year": year,
                        })
    return candidates
```

#### 4.3.3 Candidate Count

| Spec         | Components | Doc Types | Sessions | Years | Subtotal |
|--------------|-----------|-----------|----------|-------|----------|
| GCSE 8300    | 6         | 4         | 2        | 9     | 432      |
| A-Level 7357 | 3         | 4         | 2        | 9     | 216      |
| **Total**    |           |           |          |       | **648**  |

648 HEAD requests at 1 req/sec = approximately 11 minutes. This is acceptable for a batch crawl operation.

#### 4.3.4 URL Verification via HEAD Request

```python
def _verify_url_exists(self, url: str) -> bool:
    """Send HEAD request to check if a PDF exists at the given URL.

    Returns True for HTTP 200, False for 404.
    Raises on 429 (rate limit) or 5xx (server error).
    """
    self.apply_rate_limit()
    response = httpx.head(
        url,
        headers=self.get_headers(),
        timeout=15,
        follow_redirects=True,
    )
    if response.status_code == 200:
        return True
    if response.status_code == 404:
        return False
    # Delegate error handling for 429, 403, 5xx
    self.handle_http_error(response.status_code)
    return False
```

#### 4.3.5 Filestore Base URL

The existing adapter references `https://filestore.aqa.org.uk/sample-papers/` as the PDF host. The exact path segment may vary. The implementation must verify the correct base path by testing a known-good URL (e.g., `AQA-83001H-QP-JUN23.PDF`) against these candidate base URLs:

1. `https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/`
2. `https://filestore.aqa.org.uk/sample-papers/`
3. `https://filestore.aqa.org.uk/resources/mathematics/`
4. `https://filestore.aqa.org.uk/`

The first base URL that returns HTTP 200 for the known-good test file becomes the base URL for all subsequent enumeration. This check runs once at the start of `discover_resources()` and is cached for the duration of the crawl.

### 4.4 Search API Strategy (Primary -- Best Effort)

#### 4.4.1 API Discovery

The search page at `https://www.aqa.org.uk/find-past-papers-and-mark-schemes` is expected to make XHR requests to an internal API when the user searches. The implementation task for this strategy requires:

1. Open the AQA finder page in a browser with DevTools Network tab.
2. Perform a search for "Mathematics 8300".
3. Record the XHR/fetch request URL, method, headers, and query parameters.
4. Record the response JSON schema.

This investigation is a prerequisite task before coding the API integration.

#### 4.4.2 Expected API Shape (Hypothetical)

Based on common patterns for such tools, the API likely resembles:

```
GET https://www.aqa.org.uk/api/search/past-papers
    ?query=mathematics
    &specification=8300
    &level=gcse
    &page=1
    &pageSize=50

Response (JSON):
{
    "totalResults": 120,
    "page": 1,
    "pageSize": 50,
    "results": [
        {
            "title": "Question Paper - Paper 1 Higher - June 2023",
            "url": "https://filestore.aqa.org.uk/.../AQA-83001H-QP-JUN23.PDF",
            "type": "Question paper",
            "session": "June 2023",
            "specification": "8300"
        },
        ...
    ]
}
```

#### 4.4.3 API Integration Code Path

```python
def _discover_via_search_api(self) -> list[dict[str, Any]]:
    """Query the AQA search API for past papers.

    Iterates through configured spec codes, queries the API,
    paginates through all results, and returns resource dicts.

    Returns:
        List of resource dicts, or empty list if API unavailable.
    """
    resources = []
    for spec_key, spec in AQA_SPEC_REGISTRY.items():
        try:
            api_results = self._call_search_api(
                specification=spec["spec_code"],
                level=spec["qualification"].lower(),
            )
            resources.extend(self._parse_api_response(api_results))
        except Exception as exc:
            logger.warning(
                "AQA search API failed for %s: %s. "
                "Falling back to URL enumeration.",
                spec_key, exc,
            )
            return []  # Signal to caller: use fallback
    return resources
```

#### 4.4.4 API Availability Detection

The search API is considered unavailable if any of these conditions are met:

- The API endpoint returns a non-2xx status code.
- The response is not valid JSON.
- The response contains zero results for a known-good query (8300 Mathematics GCSE should always have results).
- The request times out after 30 seconds.

When the API is unavailable, `discover_resources()` falls through to URL enumeration without raising an exception.

### 4.5 Rewritten `discover_resources()` Method

```python
def discover_resources(self) -> list[dict[str, Any]]:
    """Discover AQA past paper PDFs via search API or URL enumeration.

    Strategy:
        1. Attempt the AQA search API (fast, comprehensive).
        2. If API fails or returns nothing, fall back to URL enumeration
           (reliable, based on known filename patterns and HEAD requests).

    Returns:
        List of resource dicts: {url, filename, board, source_page_url}
    """
    # Strategy 1: Search API
    resources = self._discover_via_search_api()
    if resources:
        logger.info(
            "AQA: discovered %d resources via search API.", len(resources)
        )
        return resources

    # Strategy 2: URL enumeration
    logger.info("AQA: search API unavailable, using URL enumeration.")
    resources = self._discover_via_url_enumeration()
    logger.info(
        "AQA: discovered %d resources via URL enumeration.", len(resources)
    )
    return resources
```

### 4.6 Constructor Changes

The `__init__` method no longer requires `base_urls` since the adapter no longer crawls HTML pages. The parameter is retained for backward compatibility but ignored when URL enumeration is used.

```python
def __init__(
    self,
    base_urls: list[str] | None = None,    # Deprecated, retained for compat
    skip_robots_check: bool = False,
    rate_limit: float = 1.0,
    strategy: str = "auto",                 # "auto" | "api" | "enumerate"
) -> None:
    self._base_urls = base_urls or []
    self._skip_robots_check = skip_robots_check
    self._rate_limit = rate_limit
    self._strategy = strategy
```

The `strategy` parameter allows tests and callers to force a specific discovery strategy:
- `"auto"` (default): Try API first, fall back to enumeration.
- `"api"`: Use search API only. Raise `CrawlerError` if unavailable.
- `"enumerate"`: Use URL enumeration only. Skip API entirely.

---

## 5. Resource Dict Format

The output format is unchanged from the existing adapter. Every discovered resource is a dict with these keys:

```python
{
    "url": "https://filestore.aqa.org.uk/sample-papers/AQA-83001H-QP-JUN23.PDF",
    "filename": "AQA-83001H-QP-JUN23.PDF",
    "board": "AQA",
    "source_page_url": "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes",
}
```

The `source_page_url` field is set to:
- The search API endpoint URL (when discovered via API).
- The filestore base URL (when discovered via enumeration).

---

## 6. Removed / Deprecated Code

The following methods and constants become dead code and should be removed:

| Item                            | Reason                                     |
|---------------------------------|--------------------------------------------|
| `_parse_html_for_resources()`   | No HTML pages to parse                     |
| `_extract_next_page_url()`      | No pagination to follow                    |
| `AQA_PAST_PAPERS_PATTERN`       | Static page URLs no longer exist           |
| `AQA_PDF_URL_PATTERN`           | PDF discovery no longer uses regex on HTML |
| `AQA_PAGINATION_PATTERN`        | No pagination                              |
| `AQA_NEXT_PAGE_SELECTORS`       | No pagination                              |

These methods are used in existing tests (`test_aqa_adapter.py`). The tests must be rewritten alongside the adapter (see Section 8).

---

## 7. Error Handling

### 7.1 Rate Limiting (429)

The `apply_rate_limit()` method from `BaseBoardAdapter` is called before every HTTP request (HEAD or GET). If a 429 response is received:

- `handle_http_error()` raises `RateLimitError`.
- The caller (`_discover_via_url_enumeration`) catches `RateLimitError` and applies exponential backoff: wait 2^attempt seconds (max 60s), then retry the same URL.
- After 3 consecutive 429s on the same URL, skip it and log a warning.

### 7.2 Filestore Unavailability

If the filestore returns 5xx errors consistently (3+ consecutive failures):

- Log an error with the failing URL range.
- Abort the remaining enumeration.
- Return whatever resources have been verified so far (partial results are better than no results).

### 7.3 Network Timeouts

- HEAD requests: 15-second timeout.
- GET requests (search API): 30-second timeout.
- On timeout: log warning, skip the URL, continue enumeration.

### 7.4 Soft-Auth Detection

The existing `download_resource()` method already detects redirects to login pages and suspiciously small files. This logic is unchanged. Additionally, during HEAD-based enumeration, if a 200 response redirects to a non-PDF URL (detected via `response.url` inspection), the URL is marked as invalid.

---

## 8. Testing Strategy

### 8.1 Unit Tests (New)

Replace the existing `tests/integration/test_aqa_adapter.py` with tests for the new strategies.

#### URL Enumeration Tests

| Test Case                                          | Assertion                                           |
|----------------------------------------------------|-----------------------------------------------------|
| `test_generate_candidate_urls_count`               | Produces exactly 648 candidates                     |
| `test_generate_candidate_urls_gcse_format`         | GCSE filenames include tier (F/H)                   |
| `test_generate_candidate_urls_alevel_format`       | A-Level filenames have no tier suffix               |
| `test_generate_candidate_urls_all_sessions`        | Both JUN and NOV sessions present                   |
| `test_generate_candidate_urls_all_doc_types`       | QP, MS, ER, INS all present                         |
| `test_generate_candidate_urls_year_range`           | Years 17-25 all present                             |
| `test_verify_url_exists_returns_true_on_200`       | Mock HEAD 200 -> True                               |
| `test_verify_url_exists_returns_false_on_404`      | Mock HEAD 404 -> False                              |
| `test_verify_url_raises_on_429`                    | Mock HEAD 429 -> RateLimitError                     |
| `test_discover_via_enumeration_filters_404s`       | Only 200-status URLs in results                     |

#### Strategy Selection Tests

| Test Case                                          | Assertion                                           |
|----------------------------------------------------|-----------------------------------------------------|
| `test_discover_uses_api_when_available`             | API returns results -> API results used             |
| `test_discover_falls_back_when_api_fails`           | API raises exception -> enumeration used            |
| `test_discover_falls_back_when_api_returns_empty`   | API returns [] -> enumeration used                  |
| `test_strategy_override_enumerate`                  | `strategy="enumerate"` skips API                    |
| `test_strategy_override_api`                        | `strategy="api"` skips enumeration                  |

#### Resource Format Tests

| Test Case                                          | Assertion                                           |
|----------------------------------------------------|-----------------------------------------------------|
| `test_resource_dict_has_required_keys`             | url, filename, board, source_page_url present       |
| `test_resource_board_is_aqa`                        | board == "AQA"                                      |
| `test_resource_filename_matches_url`               | Filename is the basename of the URL                 |

### 8.2 Integration Tests

A live integration test (marked `@pytest.mark.integration`) that makes real HEAD requests to the AQA filestore for a small subset of known-good URLs:

```python
KNOWN_GOOD_URLS = [
    "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/AQA-83001H-QP-JUN23.PDF",
    "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/AQA-73571-QP-JUN23.PDF",
]
```

These tests verify that the filestore URL pattern is still valid and AQA has not changed their filestore structure.

### 8.3 Metadata Extraction Tests

The existing `TestAQAMetadataExtraction` tests in `test_aqa_adapter.py` remain valid because `extract_metadata_from_filename()` is unchanged. The filenames produced by URL enumeration (e.g., `AQA-83001H-QP-JUN23.PDF`) match the existing regex in `metadata_extractor.py`:

```
^AQA-(?P<code>[0-9]{4,6}[FH]?)-(?P<doc_type>[A-Z]{2,4})-(?P<session>JUN|...|SPEC)(?P<year>\d{2,4})(?:v\d)?\.pdf$
```

No changes to the metadata extractor are required.

---

## 9. Performance Considerations

### 9.1 Enumeration Time Budget

| Metric                    | Value          |
|---------------------------|----------------|
| Total candidate URLs      | 648            |
| Rate limit                | 1 req/sec      |
| Expected 404 rate         | ~60-70%        |
| HEAD request overhead     | ~200ms avg     |
| Estimated wall-clock time | ~11 minutes    |

11 minutes is acceptable for a batch operation that runs infrequently (daily or on-demand).

### 9.2 Optimization: Concurrent HEAD Requests

To reduce wall-clock time, HEAD requests can be batched using `httpx.AsyncClient` with a concurrency limiter (max 3 concurrent requests to stay polite). This would reduce the 11-minute runtime to approximately 4 minutes.

However, async execution is out of scope for Phase 1 (synchronous execution required). This optimization can be added in a future iteration.

### 9.3 Optimization: Skip Known-404 Patterns

Certain combinations are known to never exist:

- **NOV session for A-Level**: A-Level exams are JUN-only (A-Level exams are sat in May/June). NOV A-Level papers do not exist.
- **ER for NOV sessions**: Examiner reports are typically only published for the main JUN session.
- **INS for some components**: Not all papers have insert booklets.

These heuristics can be applied to reduce the candidate count from 648 to approximately 400, saving 4 minutes.

The implementation should define a `_should_skip_combination()` method that encodes these rules:

```python
def _should_skip_combination(
    self, spec: dict, component: dict, doc_type: str, session: str, year: str
) -> bool:
    """Return True if this combination is known to never exist."""
    # A-Level papers are JUN-only
    if spec["qualification"] == "A-Level" and session == "NOV":
        return True
    # No NOV papers before 2020 for GCSE Maths
    if session == "NOV" and int(year) < 20 and spec["spec_code"] == "8300":
        return True
    return False
```

---

## 10. Configuration

No new configuration files or environment variables are required. All enumeration parameters (spec codes, sessions, years, doc types) are defined as module-level constants in `aqa_adapter.py`.

When a new year's papers become available (e.g., 2026 papers in late 2026), add `"26"` to the `AQA_YEARS` list. This is a one-line code change.

---

## 11. Dependencies

### 11.1 Existing (No Changes)

| Package       | Usage                          |
|---------------|--------------------------------|
| `httpx`       | HTTP GET/HEAD requests         |
| `beautifulsoup4` | Removed from AQA adapter (retained for OCR) |
| `pdfplumber`  | Content-based metadata extraction |

### 11.2 New

None. The URL enumeration strategy uses only `httpx` (already a dependency) and standard library modules.

---

## 12. Migration Plan

### 12.1 Steps

1. **Create feature branch**: `feature/aqa-search-api-adapter`
2. **Implement URL enumeration strategy** (Section 4.3): This is the reliable fallback and should be built first.
3. **Write unit tests** for enumeration (Section 8.1): Ensure full coverage before proceeding.
4. **Run live integration test**: Verify HEAD requests against AQA filestore with known-good URLs. Determine the correct filestore base URL path.
5. **Investigate AQA search API** (Section 4.4.1): Open DevTools, capture the API endpoint, document the request/response format.
6. **Implement search API strategy** (Section 4.4): If the API is accessible and stable, implement the primary strategy.
7. **Remove deprecated code** (Section 6): Delete HTML parsing methods and related constants.
8. **Update tests**: Replace HTML fixture-based tests with enumeration and API mock tests.
9. **Manual end-to-end test**: Run `discover_resources()` and verify it returns a realistic set of AQA Mathematics PDFs.
10. **Merge to main**.

### 12.2 Rollback

If the new adapter fails in production:
- The old adapter code can be restored from git history.
- However, the old adapter also returns zero results (AQA removed static pages), so rollback does not restore functionality -- it only restores the previous broken state.
- The real rollback path is to revert to the last known-good crawl data in the database.

---

## 13. Assumptions Made

1. **AQA filestore URLs remain stable**: The `https://filestore.aqa.org.uk/` domain and filename convention have been consistent since at least 2017. We assume this will continue.
2. **Filename convention is uniform**: All AQA Maths GCSE and A-Level papers follow `AQA-{CODE}-{TYPE}-{SESSION}{YEAR}.PDF`. Non-standard filenames (if any) will be missed by enumeration but caught by the search API strategy.
3. **HEAD requests are not blocked**: AQA filestore does not block HEAD requests or require authentication for publicly available past papers.
4. **No CAPTCHA or bot protection**: The filestore serves files directly without Cloudflare challenges or similar bot detection.
5. **NOV session papers exist only for GCSE**: A-Level Mathematics exams are sat only in the May/June session. November resit papers exist only for GCSE.
6. **The `ExamPaperCollector/1.0` User-Agent is not blocked**: The existing honest User-Agent header continues to be accepted.
7. **The existing `metadata_extractor.py` regex handles all generated filenames**: The `_AQA_FILENAME_RE` pattern matches all filenames produced by the enumeration logic.

---

## 14. Non-Functional Requirements

| Requirement         | Specification                                            |
|---------------------|----------------------------------------------------------|
| **Rate Limiting**   | Max 1 request/second (default), configurable via constructor |
| **Timeout**         | 15s for HEAD, 30s for API GET, 60s for PDF download     |
| **Idempotency**     | Multiple calls to `discover_resources()` produce identical results (no side effects) |
| **Logging**         | INFO: strategy used, total resources found. DEBUG: each URL checked. WARNING: failures, fallbacks |
| **User-Agent**      | `ExamPaperCollector/1.0` (NFR-004 compliance)           |
| **No Auth Required**| Adapter must not store or transmit credentials           |
| **Synchronous**     | No async, no Celery, no Redis                            |

---

## 15. Acceptance Criteria

1. `AQABoardAdapter.discover_resources()` returns a non-empty list of resource dicts for GCSE Mathematics (8300) when run against the live AQA filestore.
2. `AQABoardAdapter.discover_resources()` returns a non-empty list of resource dicts for A-Level Mathematics (7357) when run against the live AQA filestore.
3. Each resource dict contains `url`, `filename`, `board`, and `source_page_url` keys.
4. The `board` field is `"AQA"` for all resources.
5. All returned URLs are valid (HTTP 200 on GET request).
6. GCSE resources include both Foundation (F) and Higher (H) tier papers.
7. The adapter implements `BaseBoardAdapter` and passes `isinstance(adapter, BaseBoardAdapter)`.
8. The adapter works without Celery or Redis (pure synchronous execution).
9. `extract_metadata_from_filename()` correctly parses all filenames produced by URL enumeration.
10. The adapter falls back to URL enumeration when the search API is unavailable, without raising an exception.
11. All unit tests pass. All integration tests pass against the live filestore.
12. Rate limiting is enforced at 1 request/second or less.

---

## 16. Open Questions

None. The user provided sufficient detail to produce a complete specification. All technical decisions are documented in the Assumptions section (Section 13) and can be revised during implementation if real-world behavior differs from expectations.

---

## 17. Appendix: Full Enumeration Matrix (GCSE 8300)

For reference, the GCSE 8300 enumeration space (one session, one year):

| Component | QP | MS | ER | INS |
|-----------|----|----|----|-----|
| 8300/1F   | AQA-83001F-QP-JUN23.PDF | AQA-83001F-MS-JUN23.PDF | AQA-83001F-ER-JUN23.PDF | AQA-83001F-INS-JUN23.PDF |
| 8300/1H   | AQA-83001H-QP-JUN23.PDF | AQA-83001H-MS-JUN23.PDF | AQA-83001H-ER-JUN23.PDF | AQA-83001H-INS-JUN23.PDF |
| 8300/2F   | AQA-83002F-QP-JUN23.PDF | AQA-83002F-MS-JUN23.PDF | AQA-83002F-ER-JUN23.PDF | AQA-83002F-INS-JUN23.PDF |
| 8300/2H   | AQA-83002H-QP-JUN23.PDF | AQA-83002H-MS-JUN23.PDF | AQA-83002H-ER-JUN23.PDF | AQA-83002H-INS-JUN23.PDF |
| 8300/3F   | AQA-83003F-QP-JUN23.PDF | AQA-83003F-MS-JUN23.PDF | AQA-83003F-ER-JUN23.PDF | AQA-83003F-INS-JUN23.PDF |
| 8300/3H   | AQA-83003H-QP-JUN23.PDF | AQA-83003H-MS-JUN23.PDF | AQA-83003H-ER-JUN23.PDF | AQA-83003H-INS-JUN23.PDF |

Multiply by 2 sessions and 9 years = 432 total GCSE candidates.
