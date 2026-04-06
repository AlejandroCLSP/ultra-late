"""
app/services/crawler/ocr_adapter.py — OCR board-specific web crawler adapter.

OCR website structure (as of 2022–2025):
  - Past papers pages per qualification:
      https://www.ocr.org.uk/qualifications/{qualification-name}-{code}/
  - PDFs hosted at:
      https://www.ocr.org.uk/Images/{path}/{FILENAME}.pdf
  - No numbered pagination — OCR uses category/series sections on a single page
    or separate series pages linked from the qualification page
  - PDF links: <a href="..."> elements with .pdf extension

Filename convention:
  {QUALCODE}-{COMPONENT}-{TYPE}-{Session}{Year}.pdf
  e.g. H557-01-QP-Jun23.pdf

Edge cases handled:
  - Specimen papers (no year in filename)
  - Examiner reports (ER document type)
  - Case-insensitive matching
  - Soft-auth detection (redirect to login, file size < 5KB)

See also: url_patterns.py for compiled regex constants.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.services.crawler.base_adapter import BaseBoardAdapter
from app.services.crawler.metadata_extractor import (
    extract_from_filename,
    extract_from_content,
    compute_confidence,
    detect_pre_reform,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OCR-specific URL patterns
# ---------------------------------------------------------------------------

# Qualification landing page pattern
OCR_QUALIFICATION_PATTERN = re.compile(
    r"https?://(?:www\.)?ocr\.org\.uk/qualifications/",
    re.IGNORECASE,
)

# PDF URL pattern
OCR_PDF_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?ocr\.org\.uk/(?:Images|documents)/.*\.pdf",
    re.IGNORECASE,
)

MIN_PDF_SIZE_BYTES = 5_120  # 5 KB


class OCRBoardAdapter(BaseBoardAdapter):
    """Concrete crawler adapter for the OCR exam board.

    Args:
        base_urls: List of OCR qualification page URLs to crawl.
        skip_robots_check: Set True in tests to bypass robots.txt fetching.
        rate_limit: Requests per second. Default 1.0.
    """

    def __init__(
        self,
        base_urls: list[str] | None = None,
        skip_robots_check: bool = False,
        rate_limit: float = 1.0,
    ) -> None:
        self._base_urls = base_urls or []
        self._skip_robots_check = skip_robots_check
        self._rate_limit = rate_limit

    # ---------------------------------------------------------------------------
    # Abstract method implementations
    # ---------------------------------------------------------------------------

    def get_board_name(self) -> str:
        return "ocr"

    def get_domain(self) -> str:
        return "ocr.org.uk"

    def get_rate_limit(self) -> float:
        return self._rate_limit

    def discover_resources(self) -> list[dict[str, Any]]:
        """Crawl configured OCR qualification pages and return discovered PDF resources.

        OCR does not use numbered pagination — all past papers for a qualification
        are typically listed on a single page (or a small number of sub-pages).
        """
        import httpx

        all_resources: list[dict[str, Any]] = []

        for landing_url in self._base_urls:
            current_url: str | None = landing_url
            while current_url:
                self.apply_rate_limit()
                try:
                    response = httpx.get(current_url, headers=self.get_headers(), timeout=30)
                    self.handle_http_error(response.status_code)
                    html = response.text
                except Exception as exc:
                    logger.error("Failed to fetch OCR page %s: %s", current_url, exc)
                    break

                page_resources = self._parse_html_for_resources(html, current_url)
                all_resources.extend(page_resources)

                # OCR: look for a "next series" or "load more" link
                current_url = self._extract_next_page_url(html, current_url)

        return all_resources

    def download_resource(self, url: str) -> tuple[bytes, dict[str, Any]]:
        """Download a PDF from OCR's image/document store.

        Args:
            url: Absolute URL to the PDF.

        Returns:
            (pdf_bytes, response_headers_dict)
        """
        import httpx

        self.apply_rate_limit()

        response = httpx.get(url, headers=self.get_headers(), timeout=60, follow_redirects=True)
        self.handle_http_error(response.status_code)

        # Soft-auth detection
        if "/login" in str(response.url) or "/signin" in str(response.url):
            logger.warning("Soft-auth redirect detected for URL: %s", url)
            return b"", dict(response.headers)

        content_type = response.headers.get("content-type", "")
        if "application/pdf" not in content_type and "octet-stream" not in content_type:
            logger.warning(
                "Unexpected content-type '%s' for PDF URL: %s", content_type, url
            )

        if len(response.content) < MIN_PDF_SIZE_BYTES:
            logger.warning(
                "Suspiciously small file (%d bytes) for URL: %s",
                len(response.content),
                url,
            )

        return response.content, dict(response.headers)

    def extract_metadata_from_filename(self, filename: str) -> dict[str, Any]:
        """Extract metadata from an OCR PDF filename.

        Args:
            filename: Original filename, e.g. "H557-01-QP-Jun23.pdf"

        Returns:
            Metadata dict.
        """
        meta = extract_from_filename(filename, board="ocr")
        meta["metadata_confidence"] = compute_confidence(meta)
        if "year" in meta and meta["year"]:
            meta["is_pre_reform"] = detect_pre_reform(meta["year"])
        return meta

    def extract_metadata_from_content(self, pdf_bytes: bytes) -> dict[str, Any]:
        return extract_from_content(pdf_bytes)

    # ---------------------------------------------------------------------------
    # OCR-specific parsing helpers
    # ---------------------------------------------------------------------------

    def _parse_html_for_resources(
        self, html: str, page_url: str
    ) -> list[dict[str, Any]]:
        """Extract PDF resource dicts from an OCR HTML page.

        Args:
            html: HTML content of the qualification/past-papers page.
            page_url: URL of the page (for relative URL resolution).

        Returns:
            List of resource dicts.
        """
        soup = BeautifulSoup(html, "html.parser")
        resources: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        for tag in soup.find_all("a", href=True):
            href = tag["href"]
            absolute_url = urljoin(page_url, href)

            if not absolute_url.lower().endswith(".pdf"):
                continue

            if absolute_url in seen_urls:
                continue
            seen_urls.add(absolute_url)

            parsed = urlparse(absolute_url)
            filename = parsed.path.rstrip("/").split("/")[-1]

            resources.append(
                {
                    "url": absolute_url,
                    "filename": filename,
                    "board": "OCR",
                    "source_page_url": page_url,
                }
            )

        logger.debug(
            "OCR: found %d PDF resources on page %s", len(resources), page_url
        )
        return resources

    def _extract_next_page_url(self, html: str, current_url: str) -> str | None:
        """Extract next page URL from OCR HTML, if any.

        OCR does not typically use numbered pagination, so this returns None
        in most cases. Override if a specific OCR section uses pagination.
        """
        soup = BeautifulSoup(html, "html.parser")

        # Check for explicit next/load-more links
        for selector in ["a.next-page", "a[rel='next']", "a.load-more"]:
            next_tag = soup.select_one(selector)
            if next_tag and next_tag.get("href"):
                return urljoin(current_url, next_tag["href"])

        return None
