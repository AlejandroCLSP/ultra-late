"""
app/services/crawler/base_adapter.py — Abstract base class for all board adapters.

Every exam board adapter (AQA, OCR, etc.) must subclass BaseBoardAdapter and
implement all abstract methods. Concrete utility methods provide shared
behaviour: rate limiting, error handling, and HTTP header construction.

Design principles:
  - Honest User-Agent: ExamPaperCollector/1.0 (NFR-004)
  - Polite crawling: adapters must call apply_rate_limit() between requests
  - Public URLs only: no credential injection in base class
  - Exponential backoff on 429 (Too Many Requests)
"""

from __future__ import annotations

import abc
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom exception types
# ---------------------------------------------------------------------------

class CrawlerError(Exception):
    """Base class for all crawler-related errors."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class RateLimitError(CrawlerError):
    """Raised when the server returns 429 Too Many Requests."""


class AccessDeniedError(CrawlerError):
    """Raised when the server returns 403 Forbidden."""


class ResourceNotFoundError(CrawlerError):
    """Raised when the server returns 404 Not Found."""


class ServerError(CrawlerError):
    """Raised when the server returns a 5xx error."""


# ---------------------------------------------------------------------------
# Abstract base adapter
# ---------------------------------------------------------------------------

class BaseBoardAdapter(abc.ABC):
    """Abstract base class for all exam board web crawlers.

    Subclasses must implement:
      - get_board_name() -> str
      - get_domain() -> str
      - get_rate_limit() -> float  (requests per second)
      - discover_resources() -> list[dict]
      - download_resource(url) -> tuple[bytes, dict]
      - extract_metadata_from_filename(filename) -> dict
      - extract_metadata_from_content(pdf_bytes) -> dict

    Inherited concrete methods:
      - get_headers() -> dict
      - apply_rate_limit() -> None
      - handle_http_error(status_code) -> None
    """

    USER_AGENT: str = "ExamPaperCollector/1.0"

    # Track last request time per instance for rate limiting
    _last_request_time: float = 0.0

    # ---------------------------------------------------------------------------
    # Abstract interface
    # ---------------------------------------------------------------------------

    @abc.abstractmethod
    def get_board_name(self) -> str:
        """Return the canonical board name, e.g. "aqa" or "ocr"."""

    @abc.abstractmethod
    def get_domain(self) -> str:
        """Return the primary domain for this board, e.g. "aqa.org.uk"."""

    @abc.abstractmethod
    def get_rate_limit(self) -> float:
        """Return the maximum request rate in requests-per-second.

        The polite default is 1.0 (one request per second). Some boards
        may require a lower rate. Never exceed 2.0 without explicit permission.
        """

    @abc.abstractmethod
    def discover_resources(self) -> list[dict[str, Any]]:
        """Crawl the board website and return a list of discovered resource dicts.

        Each dict should contain at minimum:
          - url: str  — direct URL to the PDF
          - filename: str  — original filename
          - board: str  — board name

        Additional fields are populated by extract_metadata_from_filename()
        and extract_metadata_from_content() downstream.

        Returns:
            List of resource metadata dicts.
        """

    @abc.abstractmethod
    def download_resource(self, url: str) -> tuple[bytes, dict[str, Any]]:
        """Download a resource from the given URL.

        Must call apply_rate_limit() before making the HTTP request.
        Must call handle_http_error() with the response status code.

        Args:
            url: Absolute URL to the PDF document.

        Returns:
            Tuple of (pdf_bytes, response_headers_dict).

        Raises:
            RateLimitError: on 429 response
            AccessDeniedError: on 403 response
            ResourceNotFoundError: on 404 response
            ServerError: on 5xx response
        """

    @abc.abstractmethod
    def extract_metadata_from_filename(self, filename: str) -> dict[str, Any]:
        """Extract document metadata from the PDF filename.

        Args:
            filename: The original filename, e.g. "AQA-74071-QP-JUN23.PDF"

        Returns:
            Dict of metadata fields. May be partial if filename is ambiguous.
            Expected keys: board, subject_code, document_type, session, year,
                           tier, component. Missing fields should be omitted
                           (not set to None) so confidence can be scored.
        """

    @abc.abstractmethod
    def extract_metadata_from_content(self, pdf_bytes: bytes) -> dict[str, Any]:
        """Extract document metadata from the first two pages of PDF content.

        Args:
            pdf_bytes: Raw PDF file bytes.

        Returns:
            Dict of metadata fields extracted from content.
            Expected keys: subject, board, copyright_year, is_reference_supplement.
        """

    # ---------------------------------------------------------------------------
    # Concrete utility methods
    # ---------------------------------------------------------------------------

    def get_headers(self) -> dict[str, str]:
        """Return HTTP headers to use for all requests.

        Always includes our honest User-Agent identifier.
        """
        return {
            "User-Agent": self.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
        }

    def apply_rate_limit(self) -> None:
        """Sleep if necessary to respect the adapter's rate limit.

        Computes the minimum inter-request delay from get_rate_limit() and
        sleeps for the remaining time since the last request.
        """
        rate = self.get_rate_limit()
        if rate <= 0:
            return

        min_interval = 1.0 / rate
        elapsed = time.monotonic() - self._last_request_time
        sleep_for = min_interval - elapsed

        if sleep_for > 0:
            logger.debug(
                "Rate limiting: sleeping %.2fs (board=%s, rate=%.1f rps)",
                sleep_for,
                self.get_board_name(),
                rate,
            )
            time.sleep(sleep_for)

        self._last_request_time = time.monotonic()

    def handle_http_error(self, status_code: int) -> None:
        """Raise an appropriate exception for non-2xx HTTP status codes.

        For 429 (Too Many Requests), raises RateLimitError — the caller
        should implement exponential backoff before retrying.

        Args:
            status_code: HTTP response status code.

        Raises:
            RateLimitError: on 429
            AccessDeniedError: on 403
            ResourceNotFoundError: on 404
            ServerError: on 5xx codes
        """
        if status_code == 429:
            raise RateLimitError(
                f"Rate limit exceeded (429) on board={self.get_board_name()}",
                status_code=status_code,
            )
        if status_code == 403:
            raise AccessDeniedError(
                f"Access denied (403) on board={self.get_board_name()}",
                status_code=status_code,
            )
        if status_code == 404:
            raise ResourceNotFoundError(
                f"Resource not found (404) on board={self.get_board_name()}",
                status_code=status_code,
            )
        if status_code >= 500:
            raise ServerError(
                f"Server error ({status_code}) on board={self.get_board_name()}",
                status_code=status_code,
            )
        # 2xx/3xx codes are not errors; log unusual codes
        if status_code >= 300:
            logger.warning(
                "Unexpected status_code=%d for board=%s",
                status_code,
                self.get_board_name(),
            )
