# Tasks: Rebuild AQA Crawler Adapter for URL Enumeration

| Field                | Value                                     |
|----------------------|-------------------------------------------|
| **Tasks ID**         | 20260404-aqa-adapter                      |
| **Status**           | Completed (2026-04-04)                    |
| **Author**           | Claude Code                               |
| **Created**          | 2026-04-04                                |
| **Source Plan**      | `spec/20260404-aqa-adapter/plan.md`       |
| **Source Spec**      | `spec/20260404-aqa-adapter/spec.md`       |
| **Primary File**     | `app/services/crawler/aqa_adapter.py`     |
| **Test File**        | `tests/integration/test_aqa_adapter.py`   |

---

## Summary

39 tasks across 6 phases. Replaces the broken HTML-scraping `AQABoardAdapter.discover_resources()` with a URL enumeration strategy (HEAD-based verification of constructed filestore URLs) and a stubbed search API fallback. Follows TDD: tests precede their corresponding implementation within each phase where applicable.

---

## Phase 1: Probe AQA Filestore (Research) -- 3 tasks

> **Goal**: Determine the correct `AQA_FILESTORE_BASE` constant before writing production code. Gate: at least one base URL confirmed with HTTP 200.

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T001   | [x]   | **Create probe script**: Write a standalone Python script that sends HTTP HEAD requests to the four candidate base URLs (`sample-papers-and-mark-schemes/`, `sample-papers/`, `resources/mathematics/`, bare root) using the known-good test file `AQA-83001H-QP-JUN23.PDF`. Print status code, Content-Type, and final redirect URL for each. | `scripts/probe_aqa_filestore.py` |
| T002   | [x]   | **Execute probe script**: Run the script from T001. Record the first base URL that returns HTTP 200 with `Content-Type: application/pdf`. Document the confirmed base URL and any redirect chain observed. | (manual execution, output recorded in T003) |
| T003   | [x]   | **Document probe results**: Record the confirmed `AQA_FILESTORE_BASE` value as a comment at the top of the probe script. If no candidate returns 200, document the error responses and investigate further before proceeding. This value is used in T007. | `scripts/probe_aqa_filestore.py` |

---

## Phase 2: Build the URL Enumeration Engine -- 14 tasks

> **Goal**: Implement constants, candidate generation, skip-combination heuristics, filestore base resolution, and HEAD-based verification as self-contained private methods in `aqa_adapter.py`. Tests first, then implementation.

### Phase 2A: Tests for Enumeration Engine (TDD)

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T004   | [x]   | **Create test file and directory structure**: Create `tests/__init__.py` and `tests/integration/__init__.py` if they do not exist. Overwrite `tests/integration/test_aqa_adapter.py` with a new file containing imports, a `mock_head_response(status_code, url=None, headers=None)` helper factory, and the `@pytest.fixture def adapter()` that returns `AQABoardAdapter(skip_robots_check=True, strategy="enumerate")`. | `tests/__init__.py`, `tests/integration/__init__.py`, `tests/integration/test_aqa_adapter.py` |
| T005   | [x][P]| **Write `TestCandidateUrlGeneration` tests**: 8 test methods -- `test_total_count` (648 candidates), `test_gcse_filename_includes_tier` (all GCSE filenames contain F or H before the dash), `test_alevel_filename_no_tier` (A-Level filenames have no F/H suffix), `test_all_sessions_present` (JUN and NOV), `test_all_doc_types_present` (QP, MS, ER, INS), `test_all_years_present` (17 through 25), `test_url_format` (starts with `AQA_FILESTORE_BASE`, ends with `.PDF`), `test_resource_dict_keys` (url, filename, board, source_page_url, spec_code, component, doc_type, session, year). | `tests/integration/test_aqa_adapter.py` |
| T006   | [x][P]| **Write `TestSkipCombination` tests**: 5 test methods -- `test_alevel_nov_skipped` (A-Level + NOV returns True), `test_gcse_nov_pre2020_skipped` (GCSE 8300 + NOV + year "18" returns True), `test_gcse_jun_not_skipped` (GCSE + JUN + any year returns False), `test_gcse_nov_2020_not_skipped` (GCSE + NOV + year "20" returns False), `test_filtered_count_less_than_648` (after filtering, count < 648 and approximately 468). | `tests/integration/test_aqa_adapter.py` |
| T007   | [x][P]| **Write `TestVerifyUrlExists` tests**: 5 test methods using `unittest.mock.patch("httpx.head")` -- `test_returns_true_on_200` (mock 200 -> True), `test_returns_false_on_404` (mock 404 -> False), `test_raises_rate_limit_on_429` (mock 429 -> RateLimitError), `test_raises_server_error_on_500` (mock 500 -> ServerError or increment failure counter), `test_redirect_to_login_returns_false` (mock 200 with final URL containing `/login` -> False). | `tests/integration/test_aqa_adapter.py` |

### Phase 2B: Implementation of Enumeration Engine

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T008   | [x]   | **Add module-level constants**: Replace deprecated constants (`AQA_PAST_PAPERS_PATTERN`, `AQA_PDF_URL_PATTERN`, `AQA_PAGINATION_PATTERN`, `AQA_NEXT_PAGE_SELECTORS`) with `AQA_SPEC_REGISTRY`, `AQA_DOC_TYPES`, `AQA_SESSIONS`, `AQA_YEARS`, `AQA_FILESTORE_BASE` (value from T003), `AQA_FILESTORE_BASE_CANDIDATES` (list of 4 candidate URLs), and `AQA_PROBE_FILENAME` (`"AQA-83001H-QP-JUN23.PDF"`). Keep `MIN_PDF_SIZE_BYTES`. | `app/services/crawler/aqa_adapter.py` |
| T009   | [x]   | **Implement `_generate_candidate_urls(self)`**: Cartesian product of `AQA_SPEC_REGISTRY` x components x `AQA_DOC_TYPES` x `AQA_SESSIONS` x `AQA_YEARS`. Each candidate is a dict with keys: `url`, `filename`, `board` ("AQA"), `source_page_url`, `spec_code`, `component`, `doc_type`, `session`, `year`. Filename pattern: `AQA-{spec_code}{component_code}-{doc_type}-{session}{year}.PDF`. Must produce exactly 648 candidates. | `app/services/crawler/aqa_adapter.py` |
| T010   | [x][P]| **Implement `_should_skip_combination(self, spec, component, doc_type, session, year)`**: Return True for A-Level + NOV session. Return True for GCSE 8300 + NOV + year < 20. Return False otherwise. Reduces candidate count from 648 to approximately 468. | `app/services/crawler/aqa_adapter.py` |
| T011   | [x][P]| **Implement `_resolve_filestore_base(self)`**: Send HEAD request to each URL in `AQA_FILESTORE_BASE_CANDIDATES` combined with `AQA_PROBE_FILENAME`. Return the first base URL where HTTP 200 is received. Cache the result in `self._resolved_base`. Raise `CrawlerError("Could not resolve AQA filestore base URL")` if none succeed. Call `self.apply_rate_limit()` before each HEAD request. | `app/services/crawler/aqa_adapter.py` |
| T012   | [x]   | **Implement `_verify_url_exists(self, url)`**: Send HEAD request via `httpx.head(url, headers=self.get_headers(), timeout=15, follow_redirects=True)`. Call `self.apply_rate_limit()` first. Return True for 200 (but False if final URL contains `/login` or `/signin` -- soft-auth detection). Return False for 404 (catch `ResourceNotFoundError`). For 429: catch `RateLimitError`, retry with exponential backoff (2^attempt seconds, max 60s, max 3 retries). For 5xx: catch `ServerError`, increment `self._consecutive_5xx`; if >= 3, set `self._abort_enumeration = True` and return False. | `app/services/crawler/aqa_adapter.py` |
| T013   | [x]   | **Implement `_discover_via_url_enumeration(self)`**: Orchestrator method. Call `_resolve_filestore_base()`. Call `_generate_candidate_urls()`. Filter through `_should_skip_combination()`. Iterate remaining candidates, call `_verify_url_exists()` for each. Collect verified resources. Short-circuit if `self._abort_enumeration` is True. Log count at INFO level. Return list of verified resource dicts. | `app/services/crawler/aqa_adapter.py` |
| T014   | [x]   | **Run Phase 2 tests**: Execute `pytest tests/integration/test_aqa_adapter.py -k "TestCandidateUrlGeneration or TestSkipCombination or TestVerifyUrlExists" -v`. All tests from T005, T006, T007 must pass. Fix any failures before proceeding. | (test execution) |

---

## Phase 3: Rewrite `discover_resources()` and Constructor -- 7 tasks

> **Goal**: Wire the enumeration engine into the public API. Add strategy parameter, search API stub, and strategy selection tests.

### Phase 3A: Tests for Strategy Selection (TDD)

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T015   | [x]   | **Write `TestStrategySelection` tests**: 3 test methods -- `test_auto_uses_enumeration_when_api_empty` (strategy="auto", mock `_discover_via_search_api` returning [], verify `_discover_via_url_enumeration` called and results returned), `test_enumerate_skips_api` (strategy="enumerate", verify `_discover_via_search_api` NOT called), `test_api_raises_when_forced_and_unavailable` (strategy="api", mock API returning [], verify `CrawlerError` raised). | `tests/integration/test_aqa_adapter.py` |
| T016   | [x][P]| **Write `TestResourceDictFormat` tests**: 3 test methods using mocked enumeration -- `test_required_keys_present` (url, filename, board, source_page_url in every dict), `test_board_is_aqa` (board == "AQA" for all), `test_filename_matches_url_basename` (filename == url.split("/")[-1]). | `tests/integration/test_aqa_adapter.py` |

### Phase 3B: Implementation

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T017   | [x]   | **Update `__init__` signature**: Add `strategy: str = "auto"` parameter. Store as `self._strategy`. Initialize `self._resolved_base: str | None = None`, `self._consecutive_5xx: int = 0`, `self._abort_enumeration: bool = False`. Keep `base_urls` parameter for backward compatibility (unused). | `app/services/crawler/aqa_adapter.py` |
| T018   | [x]   | **Rewrite `discover_resources()`**: If strategy is "auto" or "api", call `_discover_via_search_api()`. If it returns non-empty, log and return. If strategy is "api" and results are empty, raise `CrawlerError`. Otherwise (strategy "auto" or "enumerate"), call `_discover_via_url_enumeration()`, log count, and return. | `app/services/crawler/aqa_adapter.py` |
| T019   | [x]   | **Implement `_discover_via_search_api()` stub**: Log a debug message "AQA search API: not yet implemented, returning empty." and return `[]`. This preserves architecture for future API integration without blocking the critical enumeration path. | `app/services/crawler/aqa_adapter.py` |
| T020   | [x]   | **Update class docstring**: Replace the HTML-crawling description with documentation of the URL enumeration strategy, the strategy parameter options ("auto", "api", "enumerate"), and the fallback behavior. | `app/services/crawler/aqa_adapter.py` |
| T021   | [x]   | **Run Phase 3 tests**: Execute `pytest tests/integration/test_aqa_adapter.py -k "TestStrategySelection or TestResourceDictFormat" -v`. All tests from T015 and T016 must pass. | (test execution) |

---

## Phase 4: Remove Deprecated Code and Fix Metadata Bug -- 7 tasks

> **Goal**: Delete dead HTML-parsing code, clean up imports, and fix the `ER` doc type mapping bug in `metadata_extractor.py`.

### Phase 4A: Metadata Bug Fix (TDD)

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T022   | [x]   | **Write `TestMetadataExtractorER` test**: 1 test method -- `test_er_maps_to_examiner_report`: Call `extract_from_filename("AQA-83001H-ER-JUN23.PDF", "aqa")` and assert `result["document_type"] == "ExaminerReport"`. This test should FAIL initially (currently maps to "PastPaper" due to missing `ER` entry). | `tests/integration/test_aqa_adapter.py` |
| T023   | [x]   | **Fix `_AQA_DOC_TYPE_MAP`**: Add `"ER": "ExaminerReport"` entry to the map in `metadata_extractor.py`. Place it after the `"MS"` entry and before the `"ENR"` entry for logical ordering. | `app/services/crawler/metadata_extractor.py` |
| T024   | [x]   | **Verify metadata fix**: Run `pytest tests/integration/test_aqa_adapter.py -k "TestMetadataExtractorER" -v`. Must pass. | (test execution) |

### Phase 4B: Dead Code Removal

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T025   | [x]   | **Remove deprecated imports**: Delete `import re`, `from urllib.parse import urljoin, urlparse`, and `from bs4 import BeautifulSoup` from `aqa_adapter.py`. Add `import httpx` at the top level (replacing the lazy imports inside methods). Add `from app.services.crawler.base_adapter import CrawlerError, RateLimitError, ServerError` to the imports. | `app/services/crawler/aqa_adapter.py` |
| T026   | [x]   | **Remove deprecated constants**: Delete `AQA_PAST_PAPERS_PATTERN`, `AQA_PDF_URL_PATTERN`, `AQA_PAGINATION_PATTERN`, `AQA_NEXT_PAGE_SELECTORS` from `aqa_adapter.py` (already replaced by new constants in T008). | `app/services/crawler/aqa_adapter.py` |
| T027   | [x]   | **Remove deprecated methods**: Delete `_parse_html_for_resources()` and `_extract_next_page_url()` from the `AQABoardAdapter` class. | `app/services/crawler/aqa_adapter.py` |
| T028   | [x]   | **Replace module docstring**: Update the docstring at the top of `aqa_adapter.py` to describe the URL enumeration approach (spec registry, candidate generation, HEAD verification, strategy selection). Remove all references to HTML crawling, BeautifulSoup, and pagination. | `app/services/crawler/aqa_adapter.py` |

---

## Phase 5: Complete Test Suite -- 8 tasks

> **Goal**: Build the remaining mocked and live integration tests. Ensure full coverage of the rewritten adapter.

### Phase 5A: Preserve Existing Valid Tests

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T029   | [x]   | **Migrate `TestAQAMetadataExtraction` tests**: Port all 6 metadata extraction tests from the old test file (test_parse_question_paper_filename, test_parse_mark_scheme_filename, test_parse_22_year, test_parse_21_year, test_parse_foundation_tier, test_parse_higher_tier) into the new test file. These tests remain valid because `extract_metadata_from_filename()` is unchanged. | `tests/integration/test_aqa_adapter.py` |
| T030   | [x][P]| **Migrate `TestAQAAdapterBoardInfo` tests**: Port all 4 board info tests (test_get_board_name, test_get_domain, test_get_rate_limit, test_user_agent_is_exam_paper_collector) into the new test file. These tests remain valid. | `tests/integration/test_aqa_adapter.py` |

### Phase 5B: Live Integration Tests

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T031   | [x]   | **Write `TestLiveFilestoreProbe` tests**: 4 test methods, all marked `@pytest.mark.integration` -- `test_known_good_gcse_url_resolves` (HEAD to `{BASE}/AQA-83001H-QP-JUN23.PDF` returns 200), `test_known_good_alevel_url_resolves` (HEAD to `{BASE}/AQA-73571-QP-JUN23.PDF` returns 200), `test_known_bad_url_returns_404` (HEAD to `{BASE}/AQA-99999-QP-JUN23.PDF` returns 404), `test_head_returns_pdf_content_type` (response Content-Type contains `application/pdf`). | `tests/integration/test_aqa_adapter.py` |
| T032   | [x]   | **Write `TestLiveDiscovery` tests**: 4 test methods, all marked `@pytest.mark.integration` -- `test_discover_returns_nonempty` (returns non-empty list), `test_discover_includes_gcse_and_alevel` (results contain both 8300 and 7357 filenames), `test_discover_includes_multiple_doc_types` (at least QP and MS present), `test_all_urls_are_valid` (spot-check 5 random URLs with HEAD -> 200). Use `strategy="enumerate"` and `rate_limit=1.0`. | `tests/integration/test_aqa_adapter.py` |

### Phase 5C: Run Full Test Suite

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T033   | [x]   | **Run all mocked tests**: `pytest tests/integration/test_aqa_adapter.py -m "not integration" -v`. All non-integration tests must pass. | (test execution) |
| T034   | [x]   | **Run linter and type checker**: `ruff check app/services/crawler/aqa_adapter.py app/services/crawler/metadata_extractor.py tests/integration/test_aqa_adapter.py` and `mypy app/services/crawler/aqa_adapter.py`. Fix any errors. | (tool execution) |
| T035   | [x]   | **Run live integration tests** (optional, rate-limited): `pytest tests/integration/test_aqa_adapter.py -m "integration" -v`. At minimum, `test_known_good_gcse_url_resolves` and `test_known_good_alevel_url_resolves` must pass. | (test execution) |

---

## Phase 6: End-to-End Integration Verification -- 4 tasks

> **Goal**: Verify the adapter works end-to-end in the crawl pipeline. Validate all 12 acceptance criteria from the spec.

| Task   | Flags | Description | File(s) |
|--------|-------|-------------|---------|
| T036   | [x]   | **Manual E2E test**: Run the adapter from the backend directory via `python -c` or an interactive script. Instantiate `AQABoardAdapter(strategy="enumerate", rate_limit=1.0)`. Call `discover_resources()`. Print total count, first 10 filenames, and verify the list is non-empty. Verify both 8300 and 7357 spec codes appear in results. | (manual execution) |
| T037   | [x]   | **Validate metadata extraction on discovered filenames**: For the first 5 resources from T036, call `adapter.extract_metadata_from_filename(r["filename"])`. Verify each returns valid `subject_code`, `document_type`, `session`, `year`, and `metadata_confidence > 0.5`. Verify ER doc type maps to "ExaminerReport" if present. | (manual execution) |
| T038   | [x]   | **Validate all 12 acceptance criteria**: Check each criterion from spec Section 15 -- (AC-1) non-empty GCSE results, (AC-2) non-empty A-Level results, (AC-3) required dict keys, (AC-4) board is AQA, (AC-5) URLs valid via spot-check, (AC-6) both tiers present, (AC-7) isinstance check, (AC-8) no Celery/Redis, (AC-9) metadata extraction works, (AC-10) fallback works with strategy="auto", (AC-11) all tests pass, (AC-12) rate limiting enforced. Record pass/fail for each. | (manual verification) |
| T039   | [x]   | **Final cleanup and review**: Review all modified files for TODO comments, debug prints, or temporary code. Ensure the probe script from Phase 1 is either deleted or moved to a `scripts/` directory. Verify `ruff check` and `mypy` pass clean. Mark ready for merge. | `app/services/crawler/aqa_adapter.py`, `app/services/crawler/metadata_extractor.py`, `tests/integration/test_aqa_adapter.py` |

---

## Dependencies Graph

```
Phase 1 (Research):
  T001 --> T002 --> T003

Phase 2 (Enumeration Engine):
  T003 --> T004
  T004 --> T005 [P]
  T004 --> T006 [P]
  T004 --> T007 [P]
  T005 + T006 + T007 --> T008
  T008 --> T009
  T009 --> T010 [P]
  T009 --> T011 [P]
  T010 + T011 --> T012
  T012 --> T013
  T013 --> T014

Phase 3 (Public API):
  T014 --> T015
  T014 --> T016 [P]
  T015 --> T017
  T017 --> T018
  T018 --> T019
  T019 --> T020
  T020 --> T021

Phase 4 (Cleanup + Bug Fix):
  T021 --> T022
  T022 --> T023
  T023 --> T024
  T024 --> T025
  T025 --> T026
  T026 --> T027
  T027 --> T028

Phase 5 (Full Test Suite):
  T028 --> T029
  T028 --> T030 [P]
  T029 + T030 --> T031
  T031 --> T032
  T032 --> T033
  T033 --> T034
  T034 --> T035

Phase 6 (E2E Verification):
  T035 --> T036
  T036 --> T037
  T037 --> T038
  T038 --> T039
```

---

## Parallel Execution Examples

Tasks marked with `[P]` can be worked on simultaneously when their prerequisites are complete:

| Parallel Group | Tasks | Prerequisite | Rationale |
|----------------|-------|--------------|-----------|
| Group A        | T005, T006, T007 | T004 | Independent test classes in the same file, no code dependencies between them |
| Group B        | T010, T011 | T009 | `_should_skip_combination` and `_resolve_filestore_base` are independent private methods |
| Group C        | T015, T016 | T014 | `TestStrategySelection` and `TestResourceDictFormat` are independent test classes |
| Group D        | T029, T030 | T028 | Metadata and board-info tests are independent test classes being ported |

---

## Validation Checklist

- [x] All 9 spec registry components covered (6 GCSE + 3 A-Level)
- [x] All 4 document types have generation and test coverage (QP, MS, ER, INS)
- [x] All sessions covered (JUN, NOV) with skip-combination rules
- [x] All years covered (17-25)
- [x] Total candidate count validated (648 raw, ~468 filtered)
- [x] HEAD verification logic covers 200, 404, 429, 5xx, timeout, soft-auth
- [x] Strategy parameter covers all 3 modes (auto, api, enumerate)
- [x] Search API stub present for future implementation
- [x] ER doc type bug fix included (metadata_extractor.py)
- [x] All deprecated HTML parsing code removed (6 items)
- [x] All deprecated imports removed (re, urljoin, urlparse, BeautifulSoup)
- [x] Resource dict format matches existing contract (url, filename, board, source_page_url)
- [x] 12 acceptance criteria from spec Section 15 each have a verification task
- [x] Existing valid tests preserved (metadata extraction, board info)
- [x] Live integration tests marked with `@pytest.mark.integration`
- [x] Tests precede implementation within each phase (TDD)
- [x] File paths specified for every task
- [x] Parallel tasks are truly independent (different methods, no shared state mutations)

---

## Files Modified Summary

| File | Change Type | Tasks |
|------|------------|-------|
| `scripts/probe_aqa_filestore.py` | **New** | T001, T002, T003 |
| `app/services/crawler/aqa_adapter.py` | **Heavy rewrite** | T008, T009, T010, T011, T012, T013, T017, T018, T019, T020, T025, T026, T027, T028 |
| `app/services/crawler/metadata_extractor.py` | **Minor fix** | T023 |
| `tests/__init__.py` | **New** (if missing) | T004 |
| `tests/integration/__init__.py` | **New** (if missing) | T004 |
| `tests/integration/test_aqa_adapter.py` | **Full rewrite** | T004, T005, T006, T007, T015, T016, T022, T029, T030, T031, T032 |
