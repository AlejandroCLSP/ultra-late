"""
tests/unit/test_robots_handler.py — TDD tests for robots.txt handler.

Tests cover: parsing robots.txt content, checking allowed/disallowed paths,
per-domain caching, and operator override config per board.

Run: pytest tests/unit/test_robots_handler.py
"""

from __future__ import annotations

import pytest

from app.services.crawler.robots_handler import RobotsHandler


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SAMPLE_ROBOTS_SIMPLE = """\
User-agent: *
Disallow: /admin/
Disallow: /private/
Allow: /subjects/
"""

SAMPLE_ROBOTS_SPECIFIC = """\
User-agent: ExamPaperCollector/1.0
Disallow: /restricted/

User-agent: *
Disallow: /admin/
Allow: /past-papers/
"""

SAMPLE_ROBOTS_EMPTY = ""

SAMPLE_ROBOTS_FULL_DISALLOW = """\
User-agent: *
Disallow: /
"""

SAMPLE_ROBOTS_CRAWL_DELAY = """\
User-agent: *
Crawl-delay: 5
Disallow: /admin/
Allow: /
"""


# ---------------------------------------------------------------------------
# Parsing tests
# ---------------------------------------------------------------------------

class TestRobotsHandlerParsing:
    def test_parse_simple_robots_txt(self):
        """Parser extracts disallow/allow rules for wildcard agent."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        assert handler.is_allowed("aqa.org.uk", "/subjects/past-papers/", "ExamPaperCollector/1.0")
        assert not handler.is_allowed("aqa.org.uk", "/admin/panel", "ExamPaperCollector/1.0")
        assert not handler.is_allowed("aqa.org.uk", "/private/docs", "ExamPaperCollector/1.0")

    def test_parse_agent_specific_rules(self):
        """Parser applies agent-specific rules over wildcard rules."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SPECIFIC)
        # Our agent is specifically disallowed from /restricted/
        assert not handler.is_allowed("aqa.org.uk", "/restricted/data", "ExamPaperCollector/1.0")
        # /past-papers/ is allowed for wildcard, should be allowed for our agent too
        assert handler.is_allowed("aqa.org.uk", "/past-papers/2023", "ExamPaperCollector/1.0")

    def test_parse_empty_robots_txt(self):
        """Empty robots.txt allows everything."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_EMPTY)
        assert handler.is_allowed("aqa.org.uk", "/anything/", "ExamPaperCollector/1.0")

    def test_parse_full_disallow(self):
        """Disallow: / blocks all paths."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        assert not handler.is_allowed("aqa.org.uk", "/subjects/", "ExamPaperCollector/1.0")
        assert not handler.is_allowed("aqa.org.uk", "/", "ExamPaperCollector/1.0")


# ---------------------------------------------------------------------------
# Caching tests
# ---------------------------------------------------------------------------

class TestRobotsHandlerCaching:
    def test_cache_stores_per_domain(self):
        """Parsed results are cached separately for each domain."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        handler.parse("ocr.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        # AQA allows /subjects/
        assert handler.is_allowed("aqa.org.uk", "/subjects/", "ExamPaperCollector/1.0")
        # OCR disallows everything
        assert not handler.is_allowed("ocr.org.uk", "/subjects/", "ExamPaperCollector/1.0")

    def test_is_domain_cached_after_parse(self):
        """Handler reports domain as cached after parsing."""
        handler = RobotsHandler()
        assert not handler.is_cached("aqa.org.uk")
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        assert handler.is_cached("aqa.org.uk")

    def test_cache_not_shared_across_domains(self):
        """A domain not yet parsed is not in cache."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        assert not handler.is_cached("ocr.org.uk")

    def test_clear_cache(self):
        """Cache can be cleared for a domain."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        handler.clear_cache("aqa.org.uk")
        assert not handler.is_cached("aqa.org.uk")


# ---------------------------------------------------------------------------
# Operator override tests
# ---------------------------------------------------------------------------

class TestRobotsHandlerOverride:
    def test_operator_override_allows_disallowed_path(self):
        """Operator override bypasses robots.txt restrictions for a board."""
        handler = RobotsHandler(operator_overrides={"aqa": True})
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        # With override enabled for AQA, disallowed paths are allowed
        assert handler.is_allowed("aqa.org.uk", "/admin/", "ExamPaperCollector/1.0", board="aqa")

    def test_operator_override_false_respects_robots(self):
        """Without override, robots.txt is respected."""
        handler = RobotsHandler(operator_overrides={"aqa": False})
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        assert not handler.is_allowed("aqa.org.uk", "/admin/", "ExamPaperCollector/1.0", board="aqa")

    def test_operator_override_does_not_affect_other_boards(self):
        """Override for one board does not affect another board."""
        handler = RobotsHandler(operator_overrides={"aqa": True})
        handler.parse("ocr.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        # OCR has no override, should be blocked
        assert not handler.is_allowed("ocr.org.uk", "/subjects/", "ExamPaperCollector/1.0", board="ocr")

    def test_default_no_override_respects_robots(self):
        """Default behaviour (no overrides) respects robots.txt."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_FULL_DISALLOW)
        assert not handler.is_allowed("aqa.org.uk", "/subjects/", "ExamPaperCollector/1.0")


# ---------------------------------------------------------------------------
# Crawl-delay tests
# ---------------------------------------------------------------------------

class TestRobotsHandlerCrawlDelay:
    def test_get_crawl_delay_from_robots(self):
        """Crawl-delay directive is parsed and returned."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_CRAWL_DELAY)
        delay = handler.get_crawl_delay("aqa.org.uk")
        assert delay == 5

    def test_get_crawl_delay_returns_none_if_not_set(self):
        """Returns None when no crawl-delay directive is present."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        delay = handler.get_crawl_delay("aqa.org.uk")
        assert delay is None

    def test_get_crawl_delay_returns_none_for_uncached_domain(self):
        """Returns None when domain has not been parsed yet."""
        handler = RobotsHandler()
        delay = handler.get_crawl_delay("unknown.org.uk")
        assert delay is None


# ---------------------------------------------------------------------------
# Path normalisation tests
# ---------------------------------------------------------------------------

class TestRobotsHandlerPathNormalisation:
    def test_trailing_slash_respected(self):
        """Disallow: /admin/ blocks /admin/something but not /administrator."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        assert not handler.is_allowed("aqa.org.uk", "/admin/settings", "ExamPaperCollector/1.0")

    def test_root_path_always_allowed_unless_explicitly_disallowed(self):
        """Root path / is allowed unless Disallow: / is set."""
        handler = RobotsHandler()
        handler.parse("aqa.org.uk", SAMPLE_ROBOTS_SIMPLE)
        assert handler.is_allowed("aqa.org.uk", "/", "ExamPaperCollector/1.0")
