# Implementation Plan: Rebuild AQA Crawler Adapter for URL Enumeration

| Field                | Value                                     |
|----------------------|-------------------------------------------|
| **Plan ID**          | 20260404-aqa-adapter                      |
| **Status**           | Ready for Review                          |
| **Author**           | Claude Code                               |
| **Created**          | 2026-04-04                                |
| **Last Updated**     | 2026-04-04                                |
| **Source Spec**       | `spec/20260404-aqa-adapter/spec.md`       |
| **Primary File**     | `app/services/crawler/aqa_adapter.py`     |
| **Test File**        | `tests/integration/test_aqa_adapter.py`   |

---

## 1. Overview

AQA removed their static past-papers HTML pages. The current `AQABoardAdapter.discover_resources()` crawls those pages with BeautifulSoup and returns zero results. This plan replaces the HTML-scraping discovery with a URL enumeration strategy that generates candidate PDF URLs from known spec codes, components, doc types, sessions, and years, then verifies each with an HTTP HEAD request against the AQA filestore.

The implementation follows a strict six-phase sequence designed for a solo developer working quality-first: probe first, build the engine, integrate, clean up, then test at two levels.

---

## 2. Technical Context

| Aspect              | Detail                                      |
|---------------------|---------------------------------------------|
| **Runtime**         | Python 3.12+ (3.14 installed locally)       |
| **Framework**       | FastAPI backend                             |
| **HTTP Client**     | `httpx` (synchronous, already a dependency) |
| **Test Framework**  | `pytest` 8.2+ with `pytest-asyncio`, `pytest-cov` |
| **Linter**          | `ruff` (line-length 100, target py312)      |
| **Type Checker**    | `mypy` (non-strict, ignore-missing-imports) |
| **New Dependencies**| None                                        |

### 2.1 Key Source Files

| File | Role | Change Scope |
|------|------|-------------|
| `app/services/crawler/aqa_adapter.py` | AQA board adapter | **Heavy rewrite** -- new constants, new methods, rewritten `discover_resources()`, removed HTML parsing |
| `app/services/crawler/base_adapter.py` | Abstract base class | **No changes** -- all needed methods (`apply_rate_limit`, `handle_http_error`, `get_headers`) already exist |
| `app/services/crawler/metadata_extractor.py` | Filename/content metadata extraction | **Minor fix** -- add `"ER": "ExaminerReport"` to `_AQA_DOC_TYPE_MAP` (currently missing; `ER` falls through to default `"PastPaper"`) |
| `app/services/crawler/url_patterns.py` | Compiled regex constants | **No changes** -- existing patterns remain valid for downstream consumers |
| `tests/integration/test_aqa_adapter.py` | Test suite | **Full rewrite** -- replace HTML fixture tests with enumeration and strategy tests |

### 2.2 Pre-existing Bug: `ER` Doc Type Mapping

The metadata extractor's `_AQA_DOC_TYPE_MAP` maps `ENR` to `ExaminerReport` but does not map `ER`. The spec uses `ER` as the abbreviation for Examiner Report, and `url_patterns.py` already maps `ER` correctly. The `_AQA_FILENAME_RE` regex accepts 2-4 character doc types, so filenames like `AQA-83001F-ER-JUN23.PDF` will match the regex but the doc type will fall through to the default `"PastPaper"` -- incorrect. This must be fixed as part of this work to ensure metadata extraction works for all generated filenames.

---

## 3. Implementation Phases

### Phase 1: Probe AQA Filestore (Research)

**Goal**: Determine the correct filestore base URL pattern before writing any production code.

**Method**: Manual HTTP probing using a known-good file. The June 2023 GCSE Mathematics Paper 1 Higher question paper is the probe target because it is recent, high-traffic, and almost certainly still hosted.

**Test filename**: `AQA-83001H-QP-JUN23.PDF`

**Candidate base URLs to test** (in order):

| Priority | Base URL | Rationale |
|----------|----------|-----------|
| 1 | `https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/` | Most likely based on spec research |
| 2 | `https://filestore.aqa.org.uk/sample-papers/` | Referenced in existing adapter docstring |
| 3 | `https://filestore.aqa.org.uk/resources/mathematics/` | Common AQA filestore path for subject resources |
| 4 | `https://filestore.aqa.org.uk/` | Bare root as last resort |

**Probe script** (run manually before coding):

```python
import httpx

TEST_FILE = "AQA-83001H-QP-JUN23.PDF"
CANDIDATES = [
    "https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/",
    "https://filestore.aqa.org.uk/sample-papers/",
    "https://filestore.aqa.org.uk/resources/mathematics/",
    "https://filestore.aqa.org.uk/",
]

for base in CANDIDATES:
    url = f"{base}{TEST_FILE}"
    r = httpx.head(url, follow_redirects=True, timeout=15)
    print(f"{r.status_code}  {url}")
    if r.status_code == 200:
        print(f"  >>> MATCH: Content-Type={r.headers.get('content-type')}")
        print(f"  >>> Final URL: {r.url}")
        break
```

**Deliverable**: The confirmed `AQA_FILESTORE_BASE` constant value. If none of the four candidates return 200, investigate the redirect chain and AQA's current filestore structure before proceeding.

**Gate**: Phase 2 cannot begin until at least one base URL is confirmed.

---

### Phase 2: Build the URL Enumeration Engine

**Goal**: Implement the spec registry, candidate URL generation, skip-combination heuristics, and HEAD-based verification as self-contained methods. No integration with `discover_resources()` yet.

#### 2.1 Add Module-Level Constants

Add to `aqa_adapter.py` (replacing the deprecated pattern constants):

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
AQA_FILESTORE_BASE = "<confirmed in Phase 1>"
```

#### 2.2 Implement `_generate_candidate_urls()`

Cartesian product of specs x components x doc_types x sessions x years. Each candidate is a dict with `url`, `filename`, `board`, `source_page_url`, plus enrichment fields (`spec_code`, `component`, `doc_type`, `session`, `year`).

**Expected output count**: 648 candidates (432 GCSE + 216 A-Level) before skip-combination filtering.

#### 2.3 Implement `_should_skip_combination()`

Encodes known-impossible combinations to reduce HEAD requests:

| Rule | Effect | Savings |
|------|--------|---------|
| A-Level + NOV session | Skip all A-Level NOV candidates | -108 candidates |
| GCSE 8300 + NOV + year < 20 | Skip NOV papers before 2020 | -72 candidates |

Post-filter candidate count: approximately 468 (saving approximately 3 minutes of HEAD requests).

#### 2.4 Implement `_resolve_filestore_base()`

Runs once at the start of discovery. Tests the known-good probe file against candidate base URLs. Caches the result for the lifetime of the `discover_resources()` call. If no base URL resolves, raises `CrawlerError` with a descriptive message.

#### 2.5 Implement `_verify_url_exists()`

Sends HEAD request via `httpx.head()`. Returns `True` for 200, `False` for 404. For 429: catches `RateLimitError` and retries with exponential backoff (2^attempt seconds, max 60s, max 3 retries per URL). For 5xx: increments a consecutive-failure counter; after 3 consecutive 5xx errors, aborts remaining enumeration and returns partial results.

#### 2.6 Implement `_discover_via_url_enumeration()`

Orchestrates: generate candidates, filter skippable, verify each, collect verified resources.

**Deliverable**: All five new private methods added to `AQABoardAdapter`, unit-testable in isolation.

**Gate**: `_generate_candidate_urls()` must produce exactly 648 candidates (before filtering). `_should_skip_combination()` must reduce the count to approximately 468.

---

### Phase 3: Rewrite `discover_resources()` and Constructor

**Goal**: Wire the enumeration engine into the public `discover_resources()` method. Add strategy parameter and search API stub.

#### 3.1 Update `__init__`

Add `strategy` parameter (`"auto"` | `"api"` | `"enumerate"`). Keep `base_urls` for backward compatibility but stop using it.

```python
def __init__(
    self,
    base_urls: list[str] | None = None,
    skip_robots_check: bool = False,
    rate_limit: float = 1.0,
    strategy: str = "auto",
) -> None:
    self._base_urls = base_urls or []
    self._skip_robots_check = skip_robots_check
    self._rate_limit = rate_limit
    self._strategy = strategy
```

#### 3.2 Rewrite `discover_resources()`

```python
def discover_resources(self) -> list[dict[str, Any]]:
    if self._strategy in ("auto", "api"):
        resources = self._discover_via_search_api()
        if resources:
            logger.info("AQA: discovered %d resources via search API.", len(resources))
            return resources
        if self._strategy == "api":
            raise CrawlerError("AQA search API unavailable and strategy='api'")

    logger.info("AQA: using URL enumeration strategy.")
    resources = self._discover_via_url_enumeration()
    logger.info("AQA: discovered %d resources via URL enumeration.", len(resources))
    return resources
```

#### 3.3 Stub `_discover_via_search_api()`

Returns empty list for now. The search API integration is best-effort and deferred until the enumeration path is proven. The stub logs a debug message and returns `[]`, causing `discover_resources()` to fall through to enumeration in `"auto"` mode.

```python
def _discover_via_search_api(self) -> list[dict[str, Any]]:
    logger.debug("AQA search API: not yet implemented, returning empty.")
    return []
```

This keeps the architecture ready for future API integration without blocking the critical path.

**Deliverable**: `discover_resources()` calls enumeration and returns verified resources.

**Gate**: Calling `AQABoardAdapter(strategy="enumerate").discover_resources()` with mocked HEAD responses returns the expected resource dicts.

---

### Phase 4: Remove Deprecated HTML Parsing Code

**Goal**: Clean dead code out of `aqa_adapter.py`. Do this in a dedicated step so the diff is clear and reviewable.

#### 4.1 Remove from `aqa_adapter.py`

| Item to Remove | Lines (approx) | Reason |
|----------------|----------------|--------|
| `import re` | Top of file | No longer needed (no regex in adapter) |
| `from urllib.parse import urljoin, urlparse` | Top of file | No longer needed |
| `from bs4 import BeautifulSoup` | Top of file | No longer needed |
| `AQA_PAST_PAPERS_PATTERN` | Constant | Dead code |
| `AQA_PDF_URL_PATTERN` | Constant | Dead code |
| `AQA_PAGINATION_PATTERN` | Constant | Dead code |
| `AQA_NEXT_PAGE_SELECTORS` | Constant | Dead code |
| `_parse_html_for_resources()` | Method | Dead code |
| `_extract_next_page_url()` | Method | Dead code |

#### 4.2 Update Module Docstring

Replace the existing docstring (which references HTML crawling, BeautifulSoup, and pagination) with one describing the URL enumeration approach.

#### 4.3 Fix `_AQA_DOC_TYPE_MAP` in `metadata_extractor.py`

Add the missing `"ER": "ExaminerReport"` entry:

```python
_AQA_DOC_TYPE_MAP = {
    "QP": "PastPaper",
    "MS": "MarkScheme",
    "ER": "ExaminerReport",      # <-- ADD THIS
    "ENR": "ExaminerReport",
    "INS": "PastPaper",
    "FS": "ReferenceSupplement",
    "SPECIMEN": "SpecimenPaper",
    "SPEC": "SpecimenPaper",
}
```

**Deliverable**: `aqa_adapter.py` no longer imports `BeautifulSoup`, `re`, or `urljoin`/`urlparse`. Metadata extractor correctly maps `ER` doc type.

**Gate**: `ruff check` and `mypy` pass with no new errors. `grep -r "BeautifulSoup" app/services/crawler/aqa_adapter.py` returns nothing.

---

### Phase 5: Tests with Real HTTP Calls

**Goal**: Build the test suite. Combination of mocked unit tests and real-HTTP integration tests.

#### 5.1 Test File Structure

Create `tests/integration/test_aqa_adapter.py` with clear test class separation:

```
tests/
  __init__.py
  integration/
    __init__.py
    test_aqa_adapter.py
      class TestCandidateUrlGeneration     -- pure logic, no HTTP
      class TestSkipCombination            -- pure logic, no HTTP
      class TestVerifyUrlExists            -- mocked httpx
      class TestStrategySelection          -- mocked httpx
      class TestResourceDictFormat         -- mocked httpx
      class TestMetadataExtractorER        -- pure logic
      class TestLiveFilestoreProbe         -- @pytest.mark.integration, real HTTP
      class TestLiveDiscovery              -- @pytest.mark.integration, real HTTP
```

#### 5.2 Unit Tests (Mocked HTTP)

| Test Class | Test | Assertion |
|------------|------|-----------|
| `TestCandidateUrlGeneration` | `test_total_count` | Exactly 648 candidates |
| | `test_gcse_filename_includes_tier` | All GCSE filenames contain `F` or `H` |
| | `test_alevel_filename_no_tier` | A-Level filenames have no `F`/`H` suffix |
| | `test_all_sessions_present` | Both `JUN` and `NOV` in output |
| | `test_all_doc_types_present` | `QP`, `MS`, `ER`, `INS` all present |
| | `test_all_years_present` | Years `17` through `25` all present |
| | `test_url_format` | Each URL starts with `AQA_FILESTORE_BASE` and ends with `.PDF` |
| | `test_resource_dict_keys` | Each dict has `url`, `filename`, `board`, `source_page_url`, `spec_code`, `component`, `doc_type`, `session`, `year` |
| `TestSkipCombination` | `test_alevel_nov_skipped` | A-Level + NOV returns True |
| | `test_gcse_nov_pre2020_skipped` | GCSE 8300 + NOV + year `"18"` returns True |
| | `test_gcse_jun_not_skipped` | GCSE + JUN + any year returns False |
| | `test_gcse_nov_2020_not_skipped` | GCSE + NOV + year `"20"` returns False |
| | `test_filtered_count_less_than_648` | After filtering, count < 648 |
| `TestVerifyUrlExists` | `test_returns_true_on_200` | Mock HEAD 200 -> `True` |
| | `test_returns_false_on_404` | Mock HEAD 404 -> `False` |
| | `test_raises_rate_limit_on_429` | Mock HEAD 429 -> `RateLimitError` |
| | `test_raises_server_error_on_500` | Mock HEAD 500 -> `ServerError` |
| | `test_redirect_to_login_returns_false` | Mock HEAD 200 with redirect to `/login` -> `False` |
| `TestStrategySelection` | `test_auto_uses_enumeration_when_api_empty` | `strategy="auto"` -> enumeration results |
| | `test_enumerate_skips_api` | `strategy="enumerate"` -> enumeration only |
| | `test_api_raises_when_forced_and_unavailable` | `strategy="api"` -> `CrawlerError` |
| `TestResourceDictFormat` | `test_required_keys_present` | `url`, `filename`, `board`, `source_page_url` in every dict |
| | `test_board_is_aqa` | `board == "AQA"` for all |
| | `test_filename_matches_url_basename` | `filename == url.split("/")[-1]` |
| `TestMetadataExtractorER` | `test_er_maps_to_examiner_report` | `extract_from_filename("AQA-83001H-ER-JUN23.PDF", "aqa")["document_type"] == "ExaminerReport"` |

#### 5.3 Integration Tests (Real HTTP)

Marked with `@pytest.mark.integration` so they can be skipped in CI with `-m "not integration"`.

| Test Class | Test | What It Does |
|------------|------|-------------|
| `TestLiveFilestoreProbe` | `test_known_good_gcse_url_resolves` | HEAD request to `{BASE}/AQA-83001H-QP-JUN23.PDF` returns 200 |
| | `test_known_good_alevel_url_resolves` | HEAD request to `{BASE}/AQA-73571-QP-JUN23.PDF` returns 200 |
| | `test_known_bad_url_returns_404` | HEAD request to `{BASE}/AQA-99999-QP-JUN23.PDF` returns 404 |
| | `test_head_returns_pdf_content_type` | Response Content-Type contains `application/pdf` |
| `TestLiveDiscovery` | `test_discover_returns_nonempty` | `discover_resources()` returns non-empty list |
| | `test_discover_includes_gcse_and_alevel` | Results include both `8300` and `7357` spec codes |
| | `test_discover_includes_multiple_doc_types` | At least QP and MS present in results |
| | `test_all_urls_are_valid` | Spot-check 5 random URLs from results with GET requests -> 200 |

#### 5.4 Mocking Strategy

Use `unittest.mock.patch` on `httpx.head` and `httpx.get` for unit tests. Create a helper `mock_head_response(status_code, url=None, headers=None)` that returns a mock `httpx.Response` object with the required attributes.

**Deliverable**: Full test file with both mocked and live tests. All mocked tests pass. Live tests pass against AQA filestore (rate-limited, polite).

**Gate**: `pytest tests/integration/test_aqa_adapter.py -m "not integration"` -- all pass. `pytest tests/integration/test_aqa_adapter.py -m "integration"` -- at least the known-good URL tests pass.

---

### Phase 6: Integration Test with Full Crawl Pipeline

**Goal**: Verify the adapter works end-to-end within the application's crawl pipeline, not just in isolation.

#### 6.1 Manual End-to-End Test

Run from the backend directory:

```python
from app.services.crawler.aqa_adapter import AQABoardAdapter

adapter = AQABoardAdapter(strategy="enumerate", rate_limit=1.0)
resources = adapter.discover_resources()

print(f"Total resources discovered: {len(resources)}")
for r in resources[:10]:
    print(f"  {r['filename']}  ->  {r['url']}")

# Verify metadata extraction works on discovered filenames
for r in resources[:5]:
    meta = adapter.extract_metadata_from_filename(r["filename"])
    print(f"  {r['filename']}:")
    print(f"    subject_code={meta.get('subject_code')}")
    print(f"    document_type={meta.get('document_type')}")
    print(f"    session={meta.get('session')}")
    print(f"    year={meta.get('year')}")
    print(f"    confidence={meta.get('metadata_confidence')}")
```

#### 6.2 Acceptance Criteria Validation

| # | Criterion | How to Verify |
|---|-----------|--------------|
| AC-1 | Non-empty results for GCSE 8300 | `any(r for r in resources if "8300" in r["filename"])` |
| AC-2 | Non-empty results for A-Level 7357 | `any(r for r in resources if "7357" in r["filename"])` |
| AC-3 | Required dict keys | All resources have `url`, `filename`, `board`, `source_page_url` |
| AC-4 | Board is AQA | `all(r["board"] == "AQA" for r in resources)` |
| AC-5 | URLs are valid | Spot-check 10 URLs with GET -> 200 |
| AC-6 | Both tiers present | `"F"` and `"H"` appear in GCSE filenames |
| AC-7 | isinstance check | `isinstance(adapter, BaseBoardAdapter)` is True |
| AC-8 | No Celery/Redis | Adapter runs synchronously, no external deps |
| AC-9 | Metadata extraction works | `extract_metadata_from_filename()` returns valid metadata for all generated filenames |
| AC-10 | Fallback works | `AQABoardAdapter(strategy="auto").discover_resources()` returns results (API stub returns empty, falls to enumeration) |
| AC-11 | Tests pass | All unit and integration tests green |
| AC-12 | Rate limiting | Adapter sleeps between requests (observable in logs) |

**Deliverable**: All 12 acceptance criteria verified.

**Gate**: Ready for merge.

---

## 4. Detailed File Changes

### 4.1 `app/services/crawler/aqa_adapter.py` -- Full Change Summary

| Section | Action | Detail |
|---------|--------|--------|
| Module docstring | **Replace** | Remove HTML/BeautifulSoup references. Document URL enumeration approach. |
| Imports | **Remove** `re`, `urljoin`, `urlparse`, `BeautifulSoup` | No longer needed |
| Imports | **Add** `from app.services.crawler.base_adapter import CrawlerError` | For strategy="api" error |
| `AQA_PAST_PAPERS_PATTERN` | **Delete** | Dead code |
| `AQA_PDF_URL_PATTERN` | **Delete** | Dead code |
| `AQA_PAGINATION_PATTERN` | **Delete** | Dead code |
| `AQA_NEXT_PAGE_SELECTORS` | **Delete** | Dead code |
| `AQA_SPEC_REGISTRY` | **Add** | New constant -- spec codes, components, tiers |
| `AQA_DOC_TYPES` | **Add** | `["QP", "MS", "ER", "INS"]` |
| `AQA_SESSIONS` | **Add** | `["JUN", "NOV"]` |
| `AQA_YEARS` | **Add** | `["17", ..., "25"]` |
| `AQA_FILESTORE_BASE` | **Add** | Confirmed base URL from Phase 1 |
| `AQA_FILESTORE_BASE_CANDIDATES` | **Add** | List of candidate base URLs for `_resolve_filestore_base()` |
| `AQA_PROBE_FILENAME` | **Add** | `"AQA-83001H-QP-JUN23.PDF"` -- known-good file for probing |
| `__init__` | **Modify** | Add `strategy` parameter |
| `discover_resources()` | **Rewrite** | Strategy dispatch: API -> enumeration |
| `_discover_via_search_api()` | **Add** | Stub that returns `[]` |
| `_discover_via_url_enumeration()` | **Add** | Orchestrates enumeration pipeline |
| `_resolve_filestore_base()` | **Add** | Probes candidate base URLs, caches result |
| `_generate_candidate_urls()` | **Add** | Cartesian product generation |
| `_should_skip_combination()` | **Add** | Known-impossible combination filter |
| `_verify_url_exists()` | **Add** | HEAD request with retry logic |
| `_parse_html_for_resources()` | **Delete** | Dead code |
| `_extract_next_page_url()` | **Delete** | Dead code |
| `download_resource()` | **No change** | Filestore URLs still work |
| `extract_metadata_from_*()` | **No change** | Filename patterns are compatible |

### 4.2 `app/services/crawler/metadata_extractor.py` -- Minor Fix

| Section | Action | Detail |
|---------|--------|--------|
| `_AQA_DOC_TYPE_MAP` | **Add entry** | `"ER": "ExaminerReport"` |

### 4.3 `tests/integration/test_aqa_adapter.py` -- Full Rewrite

New file (no existing tests directory found, so `tests/` and `tests/integration/` directories must be created with `__init__.py` files).

---

## 5. Error Handling Design

| Scenario | Behavior | Recovery |
|----------|----------|----------|
| All filestore base URL candidates return non-200 | `_resolve_filestore_base()` raises `CrawlerError("Could not resolve AQA filestore base URL")` | Adapter returns empty list; logged at ERROR level |
| HEAD request returns 404 | `_verify_url_exists()` returns `False` | URL skipped, enumeration continues |
| HEAD request returns 429 | `RateLimitError` caught; exponential backoff (2s, 4s, 8s) | After 3 retries, skip URL and log WARNING |
| HEAD request returns 5xx | `ServerError` caught; increment consecutive-failure counter | After 3 consecutive 5xx, abort enumeration and return partial results |
| HEAD request times out (15s) | `httpx.TimeoutException` caught | Skip URL, log WARNING, continue |
| HEAD 200 but final URL contains `/login` | Soft-auth redirect detected | Return `False` (URL invalid) |
| `strategy="api"` and API unavailable | Raise `CrawlerError` | Caller must handle (no silent fallback) |
| `strategy="auto"` and API unavailable | Log INFO, fall through to enumeration | Transparent fallback |

---

## 6. Performance Budget

| Metric | Value | Notes |
|--------|-------|-------|
| Total candidates (raw) | 648 | Cartesian product |
| Total candidates (after skip filter) | ~468 | A-Level NOV and pre-2020 GCSE NOV removed |
| Rate limit | 1 req/sec | Polite crawling |
| HEAD request avg latency | ~200ms | Dominated by rate limit sleep |
| Base URL probe | 1-4 HEAD requests | One-time cost |
| Estimated wall-clock time | ~8 minutes | 468 requests at 1/sec |
| Expected hit rate | ~30-40% | ~140-190 verified resources |

The 8-minute runtime is acceptable for a batch crawl operation.

---

## 7. Assumptions

1. **AQA filestore remains publicly accessible** for past paper PDFs without authentication.
2. **HEAD requests are not blocked** by AQA filestore infrastructure.
3. **Filename convention `AQA-{CODE}-{TYPE}-{SESSION}{YEAR}.PDF`** is uniform across all GCSE and A-Level Mathematics papers.
4. **The `ExamPaperCollector/1.0` User-Agent** is not blocked.
5. **No CAPTCHA or Cloudflare challenge** on the filestore domain.
6. **A-Level papers are JUN-only**; NOV session applies only to GCSE.
7. **GCSE NOV papers exist only from 2020 onward** for the 8300 specification.
8. **The existing `_AQA_FILENAME_RE` regex** in `metadata_extractor.py` matches all generated filenames (confirmed by inspection: the regex accepts 4-6 digit codes with optional `F`/`H` suffix, 2-4 char doc types, all session codes, and 2-4 digit years).

---

## 8. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| AQA changes filestore URL structure | Low | High -- all enumeration breaks | `_resolve_filestore_base()` tests multiple candidates; easy to add new candidates |
| AQA blocks HEAD requests | Low | High -- enumeration cannot verify | Fall back to GET with `Range: bytes=0-0` header; or attempt search API |
| AQA adds Cloudflare/bot protection to filestore | Low | High | Detect via non-200 response; log clear error; manual investigation needed |
| Some papers use non-standard filenames | Medium | Low -- those papers missed | Search API strategy (when implemented) will catch these |
| GCSE NOV papers exist before 2020 | Low | Low -- those papers missed | Easy fix: adjust `_should_skip_combination()` threshold |
| Rate limiting triggers 429 responses | Medium | Low -- handled by backoff | Exponential backoff with 3 retries already planned |

---

## 9. Complexity Tracking

| Item | Estimate | Confidence | Notes |
|------|----------|-----------|-------|
| Phase 1 (Probe) | 15 min | High | Manual script execution |
| Phase 2 (Engine) | 2 hours | High | Straightforward Cartesian product + HTTP logic |
| Phase 3 (Integration) | 45 min | High | Wiring existing methods into public API |
| Phase 4 (Cleanup) | 30 min | High | Deleting code is fast; linter/type-check validation |
| Phase 5 (Tests) | 2.5 hours | Medium | Integration tests with real HTTP may require debugging |
| Phase 6 (E2E) | 30 min | High | Manual verification against live filestore |
| **Total** | **~6.5 hours** | Medium-High | Solo developer, single file focus |

---

## 10. Definition of Done

- [ ] `AQA_FILESTORE_BASE` constant confirmed via live probe
- [ ] `_generate_candidate_urls()` produces 648 candidates
- [ ] `_should_skip_combination()` reduces candidates to ~468
- [ ] `_verify_url_exists()` correctly handles 200, 404, 429, 5xx
- [ ] `discover_resources()` returns non-empty results for both GCSE and A-Level
- [ ] All HTML parsing code removed from `aqa_adapter.py`
- [ ] `BeautifulSoup` no longer imported in `aqa_adapter.py`
- [ ] `_AQA_DOC_TYPE_MAP` includes `"ER": "ExaminerReport"`
- [ ] `strategy` parameter works for `"auto"`, `"api"`, `"enumerate"`
- [ ] All unit tests pass (`pytest -m "not integration"`)
- [ ] Integration tests pass against live filestore (`pytest -m "integration"`)
- [ ] `ruff check` passes with no new errors
- [ ] `mypy` passes with no new errors
- [ ] All 12 acceptance criteria from spec Section 15 verified
