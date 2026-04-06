"""
tests/integration/test_aqa_adapter.py — Test suite for the rebuilt AQABoardAdapter.

Tests the URL enumeration strategy, skip-combination heuristics, HEAD-based
verification, strategy selection, resource dict format, and metadata extraction.

Unit tests use mocked HTTP calls. Live integration tests (marked
@pytest.mark.integration) make real HTTP requests to the AQA search API
and Sanity CDN.

Run mocked tests only:
    pytest tests/integration/test_aqa_adapter.py -m "not integration" -v

Run all tests including live:
    pytest tests/integration/test_aqa_adapter.py -v
"""

from __future__ import annotations

import random
from unittest.mock import MagicMock, patch

import pytest

from app.services.crawler.aqa_adapter import (
    AQA_FILESTORE_BASE,
    AQA_SPEC_REGISTRY,
    AQABoardAdapter,
)
from app.services.crawler.base_adapter import (  # noqa: F401
    CrawlerError,
    RateLimitError,
    ServerError,
)
from app.services.crawler.metadata_extractor import extract_from_filename

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def mock_head_response(status_code: int, url: str | None = None, headers: dict | None = None):
    """Factory: return a mock httpx.Response with the given status code."""
    mock = MagicMock()
    mock.status_code = status_code
    mock.url = url or "https://cdn.sanity.io/files/p28bar15/green/dummy.pdf"
    mock.headers = headers or {"content-type": "application/pdf"}
    return mock


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def adapter():
    """AQABoardAdapter with robots.txt bypassed and enumerate strategy forced."""
    return AQABoardAdapter(skip_robots_check=True, strategy="enumerate")


# ---------------------------------------------------------------------------
# Phase 2: TestCandidateUrlGeneration
# ---------------------------------------------------------------------------

class TestCandidateUrlGeneration:
    """Pure logic tests — no HTTP calls. Verifies _generate_candidate_urls()."""

    def test_total_count(self, adapter):
        """Exactly 648 candidates are generated before skip filtering."""
        candidates = adapter._generate_candidate_urls()
        assert len(candidates) == 648

    def test_gcse_filename_includes_tier(self, adapter):
        """All GCSE 8300 filenames include a tier suffix (F or H) in the code."""
        candidates = adapter._generate_candidate_urls()
        gcse_candidates = [c for c in candidates if c["spec_code"] == "8300"]
        for c in gcse_candidates:
            filename = c["filename"]
            # e.g. AQA-83001F-QP-JUN23.PDF — component code must include F or H
            code_part = filename.split("-")[1]  # e.g. 83001F
            assert code_part[-1] in ("F", "H"), (
                f"GCSE filename {filename!r} missing tier suffix"
            )

    def test_alevel_filename_no_tier(self, adapter):
        """A-Level 7357 filenames have no F/H tier suffix in the code."""
        candidates = adapter._generate_candidate_urls()
        alevel_candidates = [c for c in candidates if c["spec_code"] == "7357"]
        for c in alevel_candidates:
            filename = c["filename"]
            code_part = filename.split("-")[1]  # e.g. 73571
            assert code_part[-1] not in ("F", "H"), (
                f"A-Level filename {filename!r} has unexpected tier suffix"
            )

    def test_all_sessions_present(self, adapter):
        """Both JUN and NOV sessions appear in the candidate set."""
        candidates = adapter._generate_candidate_urls()
        sessions = {c["session"] for c in candidates}
        assert "JUN" in sessions
        assert "NOV" in sessions

    def test_all_doc_types_present(self, adapter):
        """QP, MS, WRE, and INS all appear in the candidate set."""
        candidates = adapter._generate_candidate_urls()
        doc_types = {c["doc_type"] for c in candidates}
        assert "QP" in doc_types
        assert "MS" in doc_types
        assert "WRE" in doc_types
        assert "INS" in doc_types

    def test_all_years_present(self, adapter):
        """Years 17 through 25 all appear in the candidate set."""
        candidates = adapter._generate_candidate_urls()
        years = {c["year"] for c in candidates}
        for yr in ["17", "18", "19", "20", "21", "22", "23", "24", "25"]:
            assert yr in years, f"Year {yr!r} missing from candidates"

    def test_url_format(self, adapter):
        """Each URL starts with AQA_FILESTORE_BASE and ends with .PDF."""
        candidates = adapter._generate_candidate_urls()
        for c in candidates:
            assert c["url"].startswith(AQA_FILESTORE_BASE), (
                f"URL {c['url']!r} does not start with {AQA_FILESTORE_BASE!r}"
            )
            assert c["url"].endswith(".PDF"), (
                f"URL {c['url']!r} does not end with .PDF"
            )

    def test_resource_dict_keys(self, adapter):
        """Each candidate dict has all required keys."""
        required = {"url", "filename", "board", "source_page_url",
                    "spec_code", "component", "doc_type", "session", "year"}
        candidates = adapter._generate_candidate_urls()
        for c in candidates:
            missing = required - set(c.keys())
            assert not missing, f"Candidate missing keys {missing}: {c}"


# ---------------------------------------------------------------------------
# Phase 2: TestSkipCombination
# ---------------------------------------------------------------------------

class TestSkipCombination:
    """Pure logic tests for _should_skip_combination()."""

    def _spec(self, qual: str, spec_code: str) -> dict:
        return {"qualification": qual, "spec_code": spec_code}

    def test_alevel_nov_skipped(self, adapter):
        """A-Level + NOV is always skipped."""
        spec = self._spec("A-Level", "7357")
        result = adapter._should_skip_combination(spec, {}, "QP", "NOV", "23")
        assert result is True

    def test_gcse_nov_pre2020_skipped(self, adapter):
        """GCSE 8300 + NOV + year < 20 is skipped."""
        spec = self._spec("GCSE", "8300")
        result = adapter._should_skip_combination(spec, {}, "QP", "NOV", "18")
        assert result is True

    def test_gcse_jun_not_skipped(self, adapter):
        """GCSE + JUN + any year is not skipped."""
        spec = self._spec("GCSE", "8300")
        result = adapter._should_skip_combination(spec, {}, "QP", "JUN", "17")
        assert result is False

    def test_gcse_nov_2020_not_skipped(self, adapter):
        """GCSE + NOV + year == 20 is not skipped (boundary)."""
        spec = self._spec("GCSE", "8300")
        result = adapter._should_skip_combination(spec, {}, "QP", "NOV", "20")
        assert result is False

    def test_filtered_count_less_than_648(self, adapter):
        """After skip filtering, candidate count is < 648 and approximately 468."""
        candidates = adapter._generate_candidate_urls()
        filtered = [
            c for c in candidates
            if not adapter._should_skip_combination(
                next(
                    s for s in AQA_SPEC_REGISTRY.values()
                    if s["spec_code"] == c["spec_code"]
                ),
                {},
                c["doc_type"],
                c["session"],
                c["year"],
            )
        ]
        assert len(filtered) < 648
        # Should be approximately 468 (within ±20 for tolerance)
        assert 440 <= len(filtered) <= 500, (
            f"Expected ~468 filtered candidates, got {len(filtered)}"
        )


# ---------------------------------------------------------------------------
# Phase 2: TestVerifyUrlExists
# ---------------------------------------------------------------------------

class TestVerifyUrlExists:
    """Mocked httpx.head tests for _verify_url_exists()."""

    def test_returns_true_on_200(self, adapter):
        """HTTP 200 -> True."""
        mock_resp = mock_head_response(200)
        with patch("httpx.head", return_value=mock_resp):
            with patch.object(adapter, "apply_rate_limit"):
                result = adapter._verify_url_exists("https://cdn.sanity.io/test.pdf")
        assert result is True

    def test_returns_false_on_404(self, adapter):
        """HTTP 404 -> False (no exception)."""
        mock_resp = mock_head_response(404)
        with patch("httpx.head", return_value=mock_resp):
            with patch.object(adapter, "apply_rate_limit"):
                result = adapter._verify_url_exists("https://cdn.sanity.io/test.pdf")
        assert result is False

    def test_raises_rate_limit_on_429(self, adapter):
        """HTTP 429 -> RateLimitError raised."""
        mock_resp = mock_head_response(429)
        with patch("httpx.head", return_value=mock_resp):
            with patch.object(adapter, "apply_rate_limit"):
                with pytest.raises(RateLimitError):
                    adapter._verify_url_exists("https://cdn.sanity.io/test.pdf")

    def test_raises_server_error_on_500(self, adapter):
        """HTTP 500 -> ServerError raised or consecutive_5xx incremented."""
        mock_resp = mock_head_response(500)
        with patch("httpx.head", return_value=mock_resp):
            with patch.object(adapter, "apply_rate_limit"):
                # Either raises ServerError or increments counter and returns False
                try:
                    result = adapter._verify_url_exists("https://cdn.sanity.io/test.pdf")
                    # If it doesn't raise, should return False and increment counter
                    assert result is False
                    assert adapter._consecutive_5xx >= 1
                except ServerError:
                    pass  # Also acceptable

    def test_redirect_to_login_returns_false(self, adapter):
        """HTTP 200 but final URL contains /login -> False (soft-auth detection)."""
        mock_resp = mock_head_response(
            200, url="https://www.aqa.org.uk/login?next=test.pdf"
        )
        with patch("httpx.head", return_value=mock_resp):
            with patch.object(adapter, "apply_rate_limit"):
                result = adapter._verify_url_exists("https://cdn.sanity.io/test.pdf")
        assert result is False


# ---------------------------------------------------------------------------
# Phase 3: TestStrategySelection
# ---------------------------------------------------------------------------

class TestStrategySelection:
    """Tests for discover_resources() strategy dispatch."""

    def test_auto_uses_enumeration_when_api_empty(self):
        """strategy='auto': API returns [] -> enumeration is called and results returned."""
        adapter = AQABoardAdapter(skip_robots_check=True, strategy="auto")
        mock_resource = {
            "url": "https://cdn.sanity.io/test.pdf",
            "filename": "AQA-83001H-QP-JUN23.PDF",
            "board": "AQA",
            "source_page_url": AQA_FILESTORE_BASE,
        }
        with patch.object(adapter, "_discover_via_search_api", return_value=[]):
            with patch.object(
                adapter, "_discover_via_url_enumeration", return_value=[mock_resource]
            ) as mock_enum:
                result = adapter.discover_resources()
        mock_enum.assert_called_once()
        assert result == [mock_resource]

    def test_enumerate_skips_api(self):
        """strategy='enumerate': _discover_via_search_api is NOT called."""
        adapter = AQABoardAdapter(skip_robots_check=True, strategy="enumerate")
        mock_resource = {
            "url": "https://cdn.sanity.io/test.pdf",
            "filename": "AQA-83001H-QP-JUN23.PDF",
            "board": "AQA",
            "source_page_url": AQA_FILESTORE_BASE,
        }
        with patch.object(adapter, "_discover_via_search_api") as mock_api:
            with patch.object(
                adapter, "_discover_via_url_enumeration", return_value=[mock_resource]
            ):
                adapter.discover_resources()
        mock_api.assert_not_called()

    def test_api_raises_when_forced_and_unavailable(self):
        """strategy='api': API returns [] -> CrawlerError raised."""
        adapter = AQABoardAdapter(skip_robots_check=True, strategy="api")
        with patch.object(adapter, "_discover_via_search_api", return_value=[]):
            with pytest.raises(CrawlerError):
                adapter.discover_resources()


# ---------------------------------------------------------------------------
# Phase 3: TestResourceDictFormat
# ---------------------------------------------------------------------------

class TestResourceDictFormat:
    """Tests for resource dict format from enumeration."""

    def _make_adapter_with_mock_enum(self):
        adapter = AQABoardAdapter(skip_robots_check=True, strategy="enumerate")
        resources = [
            {
                "url": f"https://cdn.sanity.io/files/p28bar15/green/hash{i}.pdf",
                "filename": f"AQA-83001H-QP-JUN{20 + i}.PDF",
                "board": "AQA",
                "source_page_url": AQA_FILESTORE_BASE,
                "spec_code": "8300",
                "component": "1H",
                "doc_type": "QP",
                "session": "JUN",
                "year": str(20 + i),
            }
            for i in range(3)
        ]
        return adapter, resources

    def test_required_keys_present(self):
        """url, filename, board, source_page_url all present in every dict."""
        adapter, resources = self._make_adapter_with_mock_enum()
        with patch.object(adapter, "_discover_via_url_enumeration", return_value=resources):
            result = adapter.discover_resources()
        for r in result:
            assert "url" in r
            assert "filename" in r
            assert "board" in r
            assert "source_page_url" in r

    def test_board_is_aqa(self):
        """board == 'AQA' for all resources."""
        adapter, resources = self._make_adapter_with_mock_enum()
        with patch.object(adapter, "_discover_via_url_enumeration", return_value=resources):
            result = adapter.discover_resources()
        assert all(r["board"] == "AQA" for r in result)

    def test_filename_is_aqa_naming_convention(self):
        """filename follows AQA naming convention (AQA-...-.PDF) independently of URL.

        On the Sanity CDN the URL basename is a SHA1 hash, not the original filename.
        The 'filename' field preserves the original AQA filename for metadata extraction.
        """
        adapter, resources = self._make_adapter_with_mock_enum()
        with patch.object(adapter, "_discover_via_url_enumeration", return_value=resources):
            result = adapter.discover_resources()
        for r in result:
            assert r["filename"].startswith("AQA-"), (
                f"filename {r['filename']!r} does not follow AQA naming convention"
            )
            assert r["filename"].upper().endswith(".PDF"), (
                f"filename {r['filename']!r} does not end with .PDF"
            )


# ---------------------------------------------------------------------------
# Phase 4: TestMetadataExtractorER
# ---------------------------------------------------------------------------

class TestMetadataExtractorWRE:
    """Tests for metadata extraction with WRE (examiner report) doc type."""

    def test_wre_maps_to_examiner_report(self):
        """AQA-83001H-WRE-JUN23.PDF should map document_type to ExaminerReport."""
        result = extract_from_filename("AQA-83001H-WRE-JUN23.PDF", "aqa")
        assert result["document_type"] == "ExaminerReport", (
            f"Expected ExaminerReport, got {result.get('document_type')!r}"
        )

    def test_er_maps_to_examiner_report(self):
        """AQA-83001H-ER-JUN23.PDF should also map to ExaminerReport (legacy)."""
        result = extract_from_filename("AQA-83001H-ER-JUN23.PDF", "aqa")
        assert result["document_type"] == "ExaminerReport", (
            f"Expected ExaminerReport, got {result.get('document_type')!r}"
        )


# ---------------------------------------------------------------------------
# Phase 5: TestAQAMetadataExtraction (migrated from old test file)
# ---------------------------------------------------------------------------

class TestAQAMetadataExtraction:
    """Metadata extraction tests — unchanged from original adapter."""

    @pytest.fixture
    def adapter(self):
        return AQABoardAdapter(skip_robots_check=True)

    def test_parse_question_paper_filename(self, adapter):
        """AQA-74081-QP-JUN23.PDF parsed correctly."""
        meta = adapter.extract_metadata_from_filename("AQA-74081-QP-JUN23.PDF")
        assert meta["exam_board"] == "AQA"
        assert meta["subject_code"] == "7408/1"
        assert meta["document_type"] == "PastPaper"
        assert meta["session"] == "MayJune"
        assert meta["year"] == 2023

    def test_parse_mark_scheme_filename(self, adapter):
        """AQA-74081-MS-JUN23.PDF parsed as MarkScheme."""
        meta = adapter.extract_metadata_from_filename("AQA-74081-MS-JUN23.PDF")
        assert meta["document_type"] == "MarkScheme"

    def test_parse_22_year(self, adapter):
        """Year 22 maps to 2022."""
        meta = adapter.extract_metadata_from_filename("AQA-74081-QP-JUN22.PDF")
        assert meta["year"] == 2022

    def test_parse_21_year(self, adapter):
        """Year 21 maps to 2021."""
        meta = adapter.extract_metadata_from_filename("AQA-74081-QP-JUN21.PDF")
        assert meta["year"] == 2021

    def test_parse_foundation_tier(self, adapter):
        """F suffix in code maps to Foundation tier."""
        meta = adapter.extract_metadata_from_filename("AQA-84611F-QP-JUN23.PDF")
        assert meta.get("tier") == "Foundation"

    def test_parse_higher_tier(self, adapter):
        """H suffix in code maps to Higher tier."""
        meta = adapter.extract_metadata_from_filename("AQA-84611H-QP-JUN23.PDF")
        assert meta.get("tier") == "Higher"


# ---------------------------------------------------------------------------
# Phase 5: TestAQAAdapterBoardInfo (migrated from old test file)
# ---------------------------------------------------------------------------

class TestAQAAdapterBoardInfo:
    """Board metadata tests — unchanged from original adapter."""

    @pytest.fixture
    def adapter(self):
        return AQABoardAdapter(skip_robots_check=True)

    def test_get_board_name(self, adapter):
        """get_board_name() returns 'aqa'."""
        assert adapter.get_board_name() == "aqa"

    def test_get_domain(self, adapter):
        """get_domain() returns AQA domain."""
        assert "aqa.org.uk" in adapter.get_domain()

    def test_get_rate_limit(self, adapter):
        """get_rate_limit() returns <= 1.0 (polite crawl)."""
        assert adapter.get_rate_limit() <= 1.0

    def test_user_agent_is_exam_paper_collector(self, adapter):
        """USER_AGENT is ExamPaperCollector/1.0."""
        assert adapter.USER_AGENT == "ExamPaperCollector/1.0"


# ---------------------------------------------------------------------------
# Phase 5: TestLiveFilestoreProbe (real HTTP — @pytest.mark.integration)
# ---------------------------------------------------------------------------

@pytest.mark.integration
class TestLiveFilestoreProbe:
    """Live integration tests against AQA search API and Sanity CDN."""

    def test_known_good_gcse_url_resolves(self):
        """AQA search API finds GCSE Paper 1 Higher Jun 2023 and CDN URL returns 200."""
        import httpx

        r = httpx.get(
            "https://www.aqa.org.uk/api/search",
            params={"query": "AQA-83001H-QP-JUN23"},
            headers={"User-Agent": "ExamPaperCollector/1.0"},
            follow_redirects=True,
            timeout=15,
        )
        assert r.status_code == 200
        refs = r.json().get("references", {})
        cdn_url = None
        for ref in refs.values():
            orig = ref.get("file", {}).get("asset", {}).get("originalFilename", "")
            if "AQA-83001H-QP-JUN23" in orig.upper():
                cdn_url = ref.get("file", {}).get("asset", {}).get("url")
                break
        assert cdn_url is not None, "GCSE paper not found in search results"

        head = httpx.head(cdn_url, follow_redirects=True, timeout=15)
        assert head.status_code == 200

    def test_known_good_alevel_url_resolves(self):
        """AQA search API finds A-Level Paper 1 Jun 2023 and CDN URL returns 200."""
        import httpx

        r = httpx.get(
            "https://www.aqa.org.uk/api/search",
            params={"query": "AQA-73571-QP-JUN23"},
            headers={"User-Agent": "ExamPaperCollector/1.0"},
            follow_redirects=True,
            timeout=15,
        )
        assert r.status_code == 200
        refs = r.json().get("references", {})
        cdn_url = None
        for ref in refs.values():
            orig = ref.get("file", {}).get("asset", {}).get("originalFilename", "")
            if "AQA-73571-QP-JUN23" in orig.upper():
                cdn_url = ref.get("file", {}).get("asset", {}).get("url")
                break
        assert cdn_url is not None, "A-Level paper not found in search results"

        head = httpx.head(cdn_url, follow_redirects=True, timeout=15)
        assert head.status_code == 200

    def test_known_bad_url_returns_no_results(self):
        """Querying a non-existent paper filename returns no matching references."""
        import httpx

        r = httpx.get(
            "https://www.aqa.org.uk/api/search",
            params={"query": "AQA-99999X-QP-JUN23"},
            headers={"User-Agent": "ExamPaperCollector/1.0"},
            follow_redirects=True,
            timeout=15,
        )
        assert r.status_code == 200
        refs = r.json().get("references", {})
        # No reference should have this non-existent filename
        for ref in refs.values():
            orig = ref.get("file", {}).get("asset", {}).get("originalFilename", "")
            assert "99999X" not in orig.upper()

    def test_sanity_cdn_returns_pdf_content_type(self):
        """A confirmed Sanity CDN URL returns Content-Type: application/pdf."""
        import httpx

        # Known-good CDN URL for AQA-83001H-QP-JUN23.PDF
        cdn_url = (
            "https://cdn.sanity.io/files/p28bar15/green/"
            "fc9ef8262b581fcc2228663a1afda68985a45db0.pdf"
        )
        r = httpx.head(cdn_url, follow_redirects=True, timeout=15)
        assert r.status_code == 200
        assert "application/pdf" in r.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# Phase 5: TestLiveDiscovery (real HTTP — @pytest.mark.integration)
# ---------------------------------------------------------------------------

@pytest.mark.integration
class TestLiveDiscovery:
    """Live end-to-end discovery tests using real AQA search API."""

    @pytest.fixture(scope="class")
    def discovered(self):
        """Run discovery once and cache results for the test class."""
        adapter = AQABoardAdapter(strategy="enumerate", rate_limit=1.0)
        return adapter.discover_resources()

    def test_discover_returns_nonempty(self, discovered):
        """discover_resources() returns a non-empty list."""
        assert len(discovered) > 0

    def test_discover_includes_gcse_and_alevel(self, discovered):
        """Results contain both 8300 (GCSE) and 7357 (A-Level) filenames."""
        filenames = [r["filename"] for r in discovered]
        has_gcse = any("8300" in f for f in filenames)
        has_alevel = any("7357" in f for f in filenames)
        assert has_gcse, "No GCSE 8300 papers in results"
        assert has_alevel, "No A-Level 7357 papers in results"

    def test_discover_includes_multiple_doc_types(self, discovered):
        """Results include at least QP and MS document types."""
        filenames = [r["filename"] for r in discovered]
        has_qp = any("-QP-" in f for f in filenames)
        has_ms = any("-MS-" in f for f in filenames)
        assert has_qp, "No QP (question papers) in results"
        assert has_ms, "No MS (mark schemes) in results"

    def test_all_urls_are_valid(self, discovered):
        """Spot-check 5 random URLs from results — all should be accessible."""
        import httpx

        sample = random.sample(discovered, min(5, len(discovered)))
        for resource in sample:
            r = httpx.head(
                resource["url"],
                follow_redirects=True,
                timeout=15,
                headers={"User-Agent": "ExamPaperCollector/1.0"},
            )
            assert r.status_code == 200, (
                f"URL {resource['url']} returned {r.status_code}"
            )
