"""
app/services/crawler/robots_handler.py — robots.txt fetching, parsing, caching.

Responsibilities:
  - Parse robots.txt content for a given domain
  - Cache parsed results per domain (in-memory, TTL-based via last_fetched)
  - Check whether a URL path is allowed for our User-Agent
  - Support operator override per board (set in config) to bypass robots.txt
    for boards where the operator has obtained explicit permission
  - Extract Crawl-delay directives

Design notes:
  - We always honour robots.txt by default (NFR-004, polite crawling)
  - Operator override is explicitly opt-in and must be documented per board
  - Our User-Agent identifier: ExamPaperCollector/1.0
  - Caching is per-domain string key (e.g. "aqa.org.uk")
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# The User-Agent we present to web servers
OUR_USER_AGENT = "ExamPaperCollector/1.0"


class _ParsedRobots:
    """Internal representation of a parsed robots.txt file for one domain."""

    def __init__(self, raw_text: str) -> None:
        self.crawl_delay: int | None = None
        # List of (pattern, allowed) tuples in priority order
        # pattern is a string prefix (robots.txt uses prefix matching)
        self._rules: list[tuple[str, bool]] = []
        self._parse(raw_text)

    def _parse(self, raw_text: str) -> None:
        """Parse robots.txt content, extracting rules relevant to all agents
        and to ExamPaperCollector/1.0 specifically.

        We apply the most specific matching agent block. If a block for
        ExamPaperCollector/1.0 exists, it takes precedence over wildcard (*).
        """
        lines = raw_text.splitlines()

        # Collect all agent blocks as {agent_lower: [(pattern, is_allow)]}
        blocks: dict[str, list[tuple[str, bool]]] = {}
        crawl_delays: dict[str, int] = {}

        current_agents: list[str] = []
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            # Strip inline comments
            if "#" in line:
                line = line[: line.index("#")].strip()

            if not line:
                # Blank line ends an agent block
                current_agents = []
                i += 1
                continue

            lower = line.lower()
            if lower.startswith("user-agent:"):
                agent = line[len("user-agent:") :].strip().lower()
                current_agents.append(agent)
                if agent not in blocks:
                    blocks[agent] = []
            elif lower.startswith("disallow:") and current_agents:
                path = line[len("disallow:") :].strip()
                for agent in current_agents:
                    if path:  # Empty Disallow means allow all
                        blocks[agent].append((path, False))
            elif lower.startswith("allow:") and current_agents:
                path = line[len("allow:") :].strip()
                for agent in current_agents:
                    if path:
                        blocks[agent].append((path, True))
            elif lower.startswith("crawl-delay:") and current_agents:
                try:
                    delay = int(line[len("crawl-delay:") :].strip())
                    for agent in current_agents:
                        crawl_delays[agent] = delay
                except ValueError:
                    pass

            i += 1

        # Determine which rule set to use: specific agent > wildcard
        our_agent_lower = OUR_USER_AGENT.lower()
        if our_agent_lower in blocks:
            self._rules = blocks[our_agent_lower]
        elif "*" in blocks:
            self._rules = blocks["*"]
        else:
            self._rules = []

        # Crawl delay: prefer specific agent, fall back to wildcard
        if our_agent_lower in crawl_delays:
            self.crawl_delay = crawl_delays[our_agent_lower]
        elif "*" in crawl_delays:
            self.crawl_delay = crawl_delays["*"]

    def is_allowed(self, path: str) -> bool:
        """Return True if the path is allowed by robots.txt rules.

        robots.txt uses longest-match-wins semantics. We walk all rules
        and take the one whose pattern is longest (most specific).
        """
        if not self._rules:
            return True

        best_match_len = -1
        best_allowed = True  # default: allow

        for pattern, allowed in self._rules:
            # robots.txt prefix matching
            if path.startswith(pattern):
                match_len = len(pattern)
                if match_len > best_match_len:
                    best_match_len = match_len
                    best_allowed = allowed

        return best_allowed


class RobotsHandler:
    """Per-domain robots.txt cache and path checker.

    Usage:
        handler = RobotsHandler(operator_overrides={"aqa": True})
        handler.parse("aqa.org.uk", robots_txt_text)
        if handler.is_allowed("aqa.org.uk", "/subjects/past-papers/", "ExamPaperCollector/1.0"):
            # proceed with crawl
    """

    def __init__(self, operator_overrides: dict[str, bool] | None = None) -> None:
        """Initialise handler.

        Args:
            operator_overrides: Map of board name (lowercase) -> bool.
                If True, robots.txt disallow rules are bypassed for that board.
                This requires the operator to have explicit authorisation.
        """
        self._cache: dict[str, _ParsedRobots] = {}
        self._overrides: dict[str, bool] = operator_overrides or {}

    def parse(self, domain: str, raw_text: str) -> None:
        """Parse and cache robots.txt content for a domain.

        Args:
            domain: Hostname string, e.g. "aqa.org.uk"
            raw_text: Full text content of robots.txt
        """
        logger.debug("Parsing robots.txt for domain=%s (%d chars)", domain, len(raw_text))
        self._cache[domain] = _ParsedRobots(raw_text)

    def is_cached(self, domain: str) -> bool:
        """Return True if robots.txt for this domain has been parsed."""
        return domain in self._cache

    def clear_cache(self, domain: str) -> None:
        """Remove cached robots.txt data for a domain."""
        self._cache.pop(domain, None)

    def is_allowed(
        self,
        domain: str,
        path: str,
        user_agent: str,
        board: str | None = None,
    ) -> bool:
        """Check whether crawling a URL path is permitted.

        Args:
            domain: Hostname, e.g. "aqa.org.uk"
            path: URL path component, e.g. "/subjects/past-papers/"
            user_agent: The User-Agent string being used
            board: Board identifier for operator override lookup (e.g. "aqa")

        Returns:
            True if the path may be crawled, False if robots.txt disallows it.
        """
        # Check operator override first
        if board and self._overrides.get(board.lower(), False):
            logger.info(
                "Operator override active for board=%s — bypassing robots.txt check for %s",
                board,
                path,
            )
            return True

        if domain not in self._cache:
            # If we haven't fetched robots.txt yet, assume allowed but log warning
            logger.warning(
                "robots.txt not cached for domain=%s — allowing path=%s by default",
                domain,
                path,
            )
            return True

        allowed = self._cache[domain].is_allowed(path)
        if not allowed:
            logger.info(
                "robots.txt disallows domain=%s path=%s for agent=%s",
                domain,
                path,
                user_agent,
            )
        return allowed

    def get_crawl_delay(self, domain: str) -> int | None:
        """Return the Crawl-delay directive for this domain, or None if not set.

        Args:
            domain: Hostname, e.g. "aqa.org.uk"

        Returns:
            Integer delay in seconds, or None if no Crawl-delay directive.
        """
        if domain not in self._cache:
            return None
        return self._cache[domain].crawl_delay
