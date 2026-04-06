"""
app/services/crawler/aqa_adapter.py — AQA board-specific web crawler adapter.

Discovery strategy (as of 2026):
  AQA migrated from a self-hosted filestore to Sanity CMS + Sanity CDN in 2024.
  The old filestore.aqa.org.uk domain is dead (all paths return 302 -> 404).
  PDF documents are now served from cdn.sanity.io/files/p28bar15/green/{hash}.pdf
  and discovered via the AQA public search API at www.aqa.org.uk/api/search.

URL Enumeration Strategy (default):
  1. Build candidate filenames from the spec registry (Cartesian product of
     spec codes x components x doc types x sessions x years).
  2. Filter impossible combinations (_should_skip_combination).
  3. For each candidate filename, query the AQA search API with the stem.
  4. If the API response references contain an exact filename match, collect
     the Sanity CDN URL as the verified resource URL.

Strategy parameter:
  "auto"      -- Try search API stub first; fall back to URL enumeration (default).
  "api"       -- Use search API only. Raise CrawlerError if unavailable.
  "enumerate" -- Use URL enumeration only. Skip API stub entirely.

Spec Registry (Phase 1):
  GCSE Mathematics 8300: components 1F, 1H, 2F, 2H, 3F, 3H
  A-Level Mathematics 7357: components 1, 2, 3

Document types: QP (question paper), MS (mark scheme), WRE (examiner report),
                INS (insert/stimulus booklet)

Sessions: JUN (main), NOV (resit, GCSE only from 2020+)
Years: 17-25 (two-digit)

Performance: ~468 filtered candidates at 1 req/sec ≈ 8 minutes total.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.services.crawler.base_adapter import (
    BaseBoardAdapter,
    CrawlerError,
    RateLimitError,
    ServerError,
)
from app.services.crawler.metadata_extractor import (
    compute_confidence,
    detect_pre_reform,
    extract_from_content,
    extract_from_filename,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

#: Spec registry defining the enumeration space for URL candidate generation.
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

#: Document type abbreviations used in AQA filenames.
#: NOTE: AQA uses "WRE" for examiner reports (not "ER" as assumed in some docs).
AQA_DOC_TYPES: list[str] = ["QP", "MS", "WRE", "INS"]

#: Exam session codes.
AQA_SESSIONS: list[str] = ["JUN", "NOV"]

#: Two-digit year strings for the enumeration range.
AQA_YEARS: list[str] = ["17", "18", "19", "20", "21", "22", "23", "24", "25"]

#: Sanity CDN base URL — resolved via Phase 1 probe (2026-04-04).
#: Old filestore.aqa.org.uk is dead; all PDFs are now served from Sanity CDN.
#: CDN URL format: {AQA_FILESTORE_BASE}/{sha1hash}.pdf
AQA_FILESTORE_BASE: str = "https://cdn.sanity.io/files/p28bar15/green"

#: AQA search API endpoint — used to resolve filenames to Sanity CDN URLs.
AQA_SEARCH_API_URL: str = "https://www.aqa.org.uk/api/search"

#: Probe filename used by _resolve_filestore_base() for base-URL verification.
AQA_PROBE_FILENAME: str = "AQA-83001H-QP-JUN23.PDF"

#: Minimum plausible PDF size (bytes) — used for soft-auth detection.
MIN_PDF_SIZE_BYTES: int = 5_120  # 5 KB


# ---------------------------------------------------------------------------
# Adapter
# ---------------------------------------------------------------------------

class AQABoardAdapter(BaseBoardAdapter):
    """Crawler adapter for the AQA exam board.

    Discovers AQA past paper PDFs using a URL enumeration strategy backed by
    the AQA search API (which resolves constructed filenames to Sanity CDN URLs).

    The old HTML-scraping approach is removed: AQA removed static past-papers
    pages in 2024 and migrated entirely to a JavaScript search tool backed by
    Sanity CMS.

    Args:
        base_urls:          Retained for backward compatibility. Unused.
        skip_robots_check:  Set True in tests to bypass robots.txt fetching.
        rate_limit:         Requests per second. Default 1.0.
        strategy:           Discovery strategy: "auto" (default), "api", or
                            "enumerate". See module docstring for details.
    """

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

        # State for enumeration
        self._resolved_base: str | None = None
        self._consecutive_5xx: int = 0
        self._abort_enumeration: bool = False

    # ---------------------------------------------------------------------------
    # Abstract method implementations
    # ---------------------------------------------------------------------------

    def get_board_name(self) -> str:
        return "aqa"

    def get_domain(self) -> str:
        return "aqa.org.uk"

    def get_rate_limit(self) -> float:
        return self._rate_limit

    def discover_resources(self) -> list[dict[str, Any]]:
        """Discover AQA past paper PDFs via search API or URL enumeration.

        Strategy dispatch:
          1. If strategy is "auto" or "api": call _discover_via_search_api().
             - If it returns results, return them immediately.
             - If strategy is "api" and results are empty, raise CrawlerError.
          2. For strategy "auto" or "enumerate": call _discover_via_url_enumeration().

        Returns:
            List of resource dicts: {url, filename, board, source_page_url, ...}
        """
        if self._strategy in ("auto", "api"):
            resources = self._discover_via_search_api()
            if resources:
                logger.info(
                    "AQA: discovered %d resources via search API.", len(resources)
                )
                return resources
            if self._strategy == "api":
                raise CrawlerError(
                    "AQA search API returned empty results and strategy='api'"
                )

        logger.info("AQA: using URL enumeration strategy.")
        resources = self._discover_via_url_enumeration()
        logger.info(
            "AQA: discovered %d resources via URL enumeration.", len(resources)
        )
        return resources

    def download_resource(self, url: str) -> tuple[bytes, dict[str, Any]]:
        """Download a PDF from the AQA Sanity CDN.

        Applies rate limiting and checks response for soft-auth indicators.

        Args:
            url: Absolute URL to the PDF (Sanity CDN or other).

        Returns:
            (pdf_bytes, response_headers_dict)
        """
        self.apply_rate_limit()

        response = httpx.get(url, headers=self.get_headers(), timeout=60, follow_redirects=True)
        self.handle_http_error(response.status_code)

        # Soft-auth detection: check for redirect to login page
        if "/login" in str(response.url) or "/signin" in str(response.url):
            logger.warning("Soft-auth redirect detected for URL: %s", url)
            return b"", dict(response.headers)

        # Content-type mismatch detection
        content_type = response.headers.get("content-type", "")
        if "application/pdf" not in content_type and "octet-stream" not in content_type:
            logger.warning(
                "Unexpected content-type '%s' for PDF URL: %s", content_type, url
            )

        # File size check (< 5KB is suspicious for a claimed PDF)
        if len(response.content) < MIN_PDF_SIZE_BYTES:
            logger.warning(
                "Suspiciously small file (%d bytes) for URL: %s",
                len(response.content),
                url,
            )

        return response.content, dict(response.headers)

    def extract_metadata_from_filename(self, filename: str) -> dict[str, Any]:
        """Extract metadata from an AQA PDF filename.

        Args:
            filename: Original filename, e.g. "AQA-83001H-QP-JUN23.PDF"

        Returns:
            Metadata dict including exam_board, subject_code, document_type,
            session, year, tier (if applicable), metadata_confidence.
        """
        meta = extract_from_filename(filename, board="aqa")
        meta["metadata_confidence"] = compute_confidence(meta)
        if "year" in meta and meta["year"]:
            meta["is_pre_reform"] = detect_pre_reform(meta["year"])
        return meta

    def extract_metadata_from_content(self, pdf_bytes: bytes) -> dict[str, Any]:
        """Extract metadata from the first two pages of a PDF.

        Args:
            pdf_bytes: Raw bytes of the PDF.

        Returns:
            Metadata dict with board, subject, copyright_year.
        """
        return extract_from_content(pdf_bytes)

    # ---------------------------------------------------------------------------
    # Strategy: Search API (stubbed)
    # ---------------------------------------------------------------------------

    def _discover_via_search_api(self) -> list[dict[str, Any]]:
        """Query the AQA search API for past papers.

        Currently a stub — the full API integration is deferred.
        Returns an empty list, causing discover_resources() to fall through to
        URL enumeration in "auto" mode.

        Returns:
            Empty list (API integration not yet implemented).
        """
        logger.debug("AQA search API: not yet implemented, returning empty.")
        return []

    # ---------------------------------------------------------------------------
    # Strategy: URL Enumeration
    # ---------------------------------------------------------------------------

    def _discover_via_url_enumeration(self) -> list[dict[str, Any]]:
        """Orchestrate URL enumeration: generate candidates, filter, verify.

        Calls _generate_candidate_urls(), filters with _should_skip_combination(),
        then queries the AQA search API for each remaining candidate to obtain
        the verified Sanity CDN URL. Short-circuits if _abort_enumeration is set.

        Returns:
            List of verified resource dicts.
        """
        candidates = self._generate_candidate_urls()

        # Filter impossible combinations to reduce API calls
        filtered = [
            c for c in candidates
            if not self._should_skip_combination(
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
        logger.info(
            "AQA: %d candidates after skip-combination filter (from %d).",
            len(filtered),
            len(candidates),
        )

        verified: list[dict[str, Any]] = []

        for candidate in filtered:
            if self._abort_enumeration:
                logger.warning(
                    "AQA: aborting enumeration early due to consecutive server errors."
                )
                break

            resource = self._lookup_filename_via_api(candidate)
            if resource is not None:
                verified.append(resource)
                logger.debug("AQA: verified %s", resource["filename"])

        logger.info("AQA: enumeration complete — %d resources verified.", len(verified))
        return verified

    def _generate_candidate_urls(self) -> list[dict[str, Any]]:
        """Generate all candidate PDF resource dicts from the spec registry.

        Produces the Cartesian product of:
            specs x components x doc_types x sessions x years

        Each candidate is a dict with keys: url, filename, board, source_page_url,
        spec_code, component, doc_type, session, year.

        Filename pattern: AQA-{spec_code}{component_code}-{doc_type}-{session}{year}.PDF

        Returns:
            648 candidate dicts (432 GCSE + 216 A-Level) before skip filtering.
        """
        candidates: list[dict[str, Any]] = []

        for spec in AQA_SPEC_REGISTRY.values():
            for component in spec["components"]:
                for doc_type in AQA_DOC_TYPES:
                    for session in AQA_SESSIONS:
                        for year in AQA_YEARS:
                            code = f"{spec['spec_code']}{component['code']}"
                            filename = f"AQA-{code}-{doc_type}-{session}{year}.PDF"
                            # URL is a placeholder; resolved to CDN URL during verification
                            url = f"{AQA_FILESTORE_BASE}/{filename}"
                            candidates.append(
                                {
                                    "url": url,
                                    "filename": filename,
                                    "board": "AQA",
                                    "source_page_url": AQA_FILESTORE_BASE,
                                    "spec_code": spec["spec_code"],
                                    "component": component["code"],
                                    "doc_type": doc_type,
                                    "session": session,
                                    "year": year,
                                }
                            )

        return candidates

    def _should_skip_combination(
        self,
        spec: dict,
        component: dict,  # noqa: ARG002
        doc_type: str,    # noqa: ARG002
        session: str,
        year: str,
    ) -> bool:
        """Return True if this spec+session+year combination is known to not exist.

        Rules:
          - A-Level papers are JUN-only (NOV session does not exist for A-Level).
          - GCSE 8300 NOV papers did not exist before 2020.

        Args:
            spec:       Spec dict from AQA_SPEC_REGISTRY.
            component:  Component dict (unused, reserved for future rules).
            doc_type:   Document type string (unused, reserved for future rules).
            session:    "JUN" or "NOV".
            year:       Two-digit year string, e.g. "18".

        Returns:
            True if the combination should be skipped, False otherwise.
        """
        # A-Level Mathematics exams are sat only in May/June
        if spec["qualification"] == "A-Level" and session == "NOV":
            return True

        # GCSE 8300 November resit papers started in 2020
        if (
            spec["spec_code"] == "8300"
            and session == "NOV"
            and int(year) < 20
        ):
            return True

        return False

    def _resolve_filestore_base(self) -> str:
        """Probe the AQA search API to confirm it is reachable.

        Queries the known-good probe filename via the search API. Caches the
        result in self._resolved_base.

        Returns:
            AQA_FILESTORE_BASE (Sanity CDN base URL) if probe succeeds.

        Raises:
            CrawlerError: If the API does not return the expected result.
        """
        if self._resolved_base is not None:
            return self._resolved_base

        self.apply_rate_limit()
        probe_stem = AQA_PROBE_FILENAME.replace(".PDF", "")

        try:
            response = httpx.get(
                AQA_SEARCH_API_URL,
                params={"query": probe_stem},
                headers=self.get_headers(),
                timeout=15,
                follow_redirects=True,
            )
        except Exception as exc:
            raise CrawlerError(
                f"Could not reach AQA search API: {exc}"
            ) from exc

        if response.status_code != 200:
            raise CrawlerError(
                f"AQA search API returned {response.status_code} for probe request."
            )

        refs = response.json().get("references", {})
        for ref in refs.values():
            orig = ref.get("file", {}).get("asset", {}).get("originalFilename", "")
            if AQA_PROBE_FILENAME.upper() in orig.upper():
                cdn_url = ref.get("file", {}).get("asset", {}).get("url", "")
                if cdn_url:
                    self._resolved_base = AQA_FILESTORE_BASE
                    logger.info(
                        "AQA: probe confirmed — filestore base resolved: %s",
                        self._resolved_base,
                    )
                    return self._resolved_base

        raise CrawlerError(
            f"Could not resolve AQA filestore base URL — probe file "
            f"{AQA_PROBE_FILENAME!r} not found via search API."
        )

    def _lookup_filename_via_api(
        self, candidate: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Query the AQA search API for a candidate filename.

        Sends one GET request per candidate. If the response references contain
        an exact filename match, returns a resource dict with the Sanity CDN URL.
        Returns None for missing/404 (paper does not exist for that combination).

        Args:
            candidate: Candidate dict from _generate_candidate_urls().

        Returns:
            Resource dict with verified Sanity CDN URL, or None if not found.
        """
        filename = candidate["filename"]
        query_stem = filename.replace(".PDF", "").replace(".pdf", "")

        self.apply_rate_limit()

        for attempt in range(3):
            try:
                response = httpx.get(
                    AQA_SEARCH_API_URL,
                    params={"query": query_stem},
                    headers=self.get_headers(),
                    timeout=15,
                    follow_redirects=True,
                )
            except httpx.TimeoutException:
                logger.warning("AQA API timeout for %s (attempt %d)", filename, attempt + 1)
                continue
            except Exception as exc:
                logger.warning("AQA API error for %s: %s", filename, exc)
                return None

            if response.status_code == 200:
                self._consecutive_5xx = 0
                refs = response.json().get("references", {})
                for ref in refs.values():
                    orig = ref.get("file", {}).get("asset", {}).get("originalFilename", "")
                    if orig.upper() == filename.upper():
                        cdn_url = ref.get("file", {}).get("asset", {}).get("url", "")
                        if cdn_url:
                            # Build resource dict with verified CDN URL
                            return {
                                **candidate,
                                "url": cdn_url,
                                "source_page_url": AQA_FILESTORE_BASE,
                            }
                # No exact match in references -> paper does not exist
                return None

            if response.status_code == 404:
                return None

            if response.status_code == 429:
                wait = min(2 ** attempt, 60)
                logger.warning(
                    "AQA API rate-limited (429) for %s, waiting %ds (attempt %d)",
                    filename, wait, attempt + 1,
                )
                time.sleep(wait)
                continue

            if response.status_code >= 500:
                self._consecutive_5xx += 1
                logger.warning(
                    "AQA API server error %d for %s (consecutive: %d)",
                    response.status_code, filename, self._consecutive_5xx,
                )
                if self._consecutive_5xx >= 3:
                    self._abort_enumeration = True
                    logger.error(
                        "AQA: 3 consecutive server errors — aborting enumeration."
                    )
                return None

            # Unexpected status code
            logger.debug("AQA API unexpected status %d for %s", response.status_code, filename)
            return None

        # All retries exhausted
        logger.warning("AQA: all retries exhausted for %s", filename)
        return None

    def _verify_url_exists(self, url: str) -> bool:
        """Send HEAD request to check if a PDF exists at the given URL.

        Used for direct Sanity CDN URL verification. Handles soft-auth detection.

        Args:
            url: Absolute URL to check via HEAD request.

        Returns:
            True if HTTP 200 and URL is not a login redirect, False for 404.

        Raises:
            RateLimitError: On HTTP 429.
            ServerError: On HTTP 5xx (also increments _consecutive_5xx counter).
        """
        self.apply_rate_limit()

        for attempt in range(3):
            try:
                response = httpx.head(
                    url,
                    headers=self.get_headers(),
                    timeout=15,
                    follow_redirects=True,
                )
            except httpx.TimeoutException:
                logger.warning("HEAD timeout for %s (attempt %d)", url, attempt + 1)
                return False

            if response.status_code == 200:
                # Soft-auth detection: login redirects appear as 200 on the login page
                final_url = str(response.url)
                if "/login" in final_url or "/signin" in final_url:
                    logger.warning("Soft-auth redirect detected for HEAD %s", url)
                    return False
                return True

            if response.status_code == 404:
                return False

            if response.status_code == 429:
                wait = min(2 ** attempt, 60)
                logger.warning("HEAD rate-limited (429) for %s, waiting %ds", url, wait)
                time.sleep(wait)
                raise RateLimitError(f"Rate limit exceeded (429) on URL: {url}")

            if response.status_code >= 500:
                self._consecutive_5xx += 1
                if self._consecutive_5xx >= 3:
                    self._abort_enumeration = True
                raise ServerError(
                    f"Server error ({response.status_code}) for HEAD {url}"
                )

            # Other non-200 codes treated as "not found"
            return False

        return False
