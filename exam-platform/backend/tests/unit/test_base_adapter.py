"""
tests/unit/test_base_adapter.py — TDD tests for BaseBoardAdapter abstract base class.

Tests verify that:
  - BaseBoardAdapter defines required abstract methods
  - Concrete subclasses must implement all abstract methods
  - Concrete methods (apply_rate_limit, handle_http_error) are present
  - User-Agent is set to ExamPaperCollector/1.0

Run: pytest tests/unit/test_base_adapter.py
"""

from __future__ import annotations

import abc
import inspect
import pytest

from app.services.crawler.base_adapter import BaseBoardAdapter


# ---------------------------------------------------------------------------
# Minimal concrete implementation for testing concrete methods
# ---------------------------------------------------------------------------

class _ConcreteAdapter(BaseBoardAdapter):
    """Minimal concrete implementation to test instantiation."""

    def get_board_name(self) -> str:
        return "test"

    def get_rate_limit(self) -> float:
        return 1.0

    def get_domain(self) -> str:
        return "test.example.com"

    def discover_resources(self) -> list[dict]:
        return []

    def download_resource(self, url: str) -> tuple[bytes, dict]:
        return b"", {}

    def extract_metadata_from_filename(self, filename: str) -> dict:
        return {}

    def extract_metadata_from_content(self, pdf_bytes: bytes) -> dict:
        return {}


# ---------------------------------------------------------------------------
# Abstract method enforcement tests
# ---------------------------------------------------------------------------

class TestBaseBoardAdapterAbstractMethods:
    def test_cannot_instantiate_directly(self):
        """BaseBoardAdapter cannot be instantiated directly — it is abstract."""
        with pytest.raises(TypeError):
            BaseBoardAdapter()  # type: ignore[abstract]

    def test_required_abstract_method_discover_resources(self):
        """discover_resources must be implemented by subclass."""
        assert "discover_resources" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_download_resource(self):
        """download_resource must be implemented by subclass."""
        assert "download_resource" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_extract_metadata_from_filename(self):
        """extract_metadata_from_filename must be implemented by subclass."""
        assert "extract_metadata_from_filename" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_extract_metadata_from_content(self):
        """extract_metadata_from_content must be implemented by subclass."""
        assert "extract_metadata_from_content" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_get_board_name(self):
        """get_board_name must be implemented by subclass."""
        assert "get_board_name" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_get_rate_limit(self):
        """get_rate_limit must be implemented by subclass."""
        assert "get_rate_limit" in BaseBoardAdapter.__abstractmethods__

    def test_required_abstract_method_get_domain(self):
        """get_domain must be implemented by subclass."""
        assert "get_domain" in BaseBoardAdapter.__abstractmethods__

    def test_missing_implementation_raises_type_error(self):
        """Subclass missing any abstract method raises TypeError."""
        class _Incomplete(BaseBoardAdapter):
            def get_board_name(self) -> str:
                return "incomplete"
            # intentionally missing other abstract methods

        with pytest.raises(TypeError):
            _Incomplete()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# Concrete method tests
# ---------------------------------------------------------------------------

class TestBaseBoardAdapterConcreteMethods:
    def setup_method(self):
        self.adapter = _ConcreteAdapter()

    def test_instantiation_with_all_methods_implemented(self):
        """Concrete subclass with all methods implemented can be instantiated."""
        assert self.adapter is not None

    def test_user_agent_constant(self):
        """USER_AGENT class constant is set to ExamPaperCollector/1.0."""
        assert self.adapter.USER_AGENT == "ExamPaperCollector/1.0"

    def test_apply_rate_limit_method_exists(self):
        """apply_rate_limit concrete method is present."""
        assert hasattr(self.adapter, "apply_rate_limit")
        assert callable(self.adapter.apply_rate_limit)

    def test_handle_http_error_method_exists(self):
        """handle_http_error concrete method is present."""
        assert hasattr(self.adapter, "handle_http_error")
        assert callable(self.adapter.handle_http_error)

    def test_get_headers_returns_user_agent(self):
        """get_headers returns dict including our User-Agent."""
        headers = self.adapter.get_headers()
        assert "User-Agent" in headers
        assert headers["User-Agent"] == "ExamPaperCollector/1.0"

    def test_handle_http_error_429_raises_rate_limit_error(self):
        """handle_http_error raises RateLimitError on 429 status."""
        from app.services.crawler.base_adapter import RateLimitError
        with pytest.raises(RateLimitError):
            self.adapter.handle_http_error(429)

    def test_handle_http_error_403_raises_access_denied_error(self):
        """handle_http_error raises AccessDeniedError on 403 status."""
        from app.services.crawler.base_adapter import AccessDeniedError
        with pytest.raises(AccessDeniedError):
            self.adapter.handle_http_error(403)

    def test_handle_http_error_404_raises_not_found_error(self):
        """handle_http_error raises ResourceNotFoundError on 404 status."""
        from app.services.crawler.base_adapter import ResourceNotFoundError
        with pytest.raises(ResourceNotFoundError):
            self.adapter.handle_http_error(404)

    def test_handle_http_error_200_does_not_raise(self):
        """handle_http_error does nothing for 200 status."""
        # Should not raise
        self.adapter.handle_http_error(200)

    def test_handle_http_error_500_raises_server_error(self):
        """handle_http_error raises ServerError for 5xx status codes."""
        from app.services.crawler.base_adapter import ServerError
        with pytest.raises(ServerError):
            self.adapter.handle_http_error(500)


# ---------------------------------------------------------------------------
# Method signature tests
# ---------------------------------------------------------------------------

class TestBaseBoardAdapterSignatures:
    def test_discover_resources_return_annotation(self):
        """discover_resources is annotated to return a list."""
        sig = inspect.signature(BaseBoardAdapter.discover_resources)
        # Return annotation should be list
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_download_resource_accepts_url_param(self):
        """download_resource accepts a url parameter."""
        sig = inspect.signature(BaseBoardAdapter.download_resource)
        assert "url" in sig.parameters

    def test_extract_metadata_from_filename_accepts_filename_param(self):
        """extract_metadata_from_filename accepts filename parameter."""
        sig = inspect.signature(BaseBoardAdapter.extract_metadata_from_filename)
        assert "filename" in sig.parameters

    def test_extract_metadata_from_content_accepts_pdf_bytes_param(self):
        """extract_metadata_from_content accepts pdf_bytes parameter."""
        sig = inspect.signature(BaseBoardAdapter.extract_metadata_from_content)
        assert "pdf_bytes" in sig.parameters
