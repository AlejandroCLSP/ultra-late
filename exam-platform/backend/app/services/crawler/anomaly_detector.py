"""
app/services/crawler/anomaly_detector.py — Structural anomaly detector for crawl cycles.

Compares resource counts and URL sets between crawl cycles to detect:
  1. Count deviation: >N% change in resource count for a board
  2. Missing URLs: previously discovered URLs no longer found

Anomalies are recorded in CrawlLog.anomalies_detected (JSON field).

Default threshold: 20% deviation triggers an anomaly report.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class AnomalyReport:
    """Describes a single detected anomaly in a crawl cycle.

    Attributes:
        board: Board identifier (e.g. "aqa", "ocr")
        anomaly_type: Type of anomaly ("count_deviation" or "missing_urls")
        deviation: Fractional deviation (0.0–1.0+). 0.0 for non-count anomalies.
        description: Human-readable description of the anomaly.
        affected_urls: List of specific URLs involved in the anomaly.
    """

    board: str
    anomaly_type: str
    deviation: float
    description: str
    affected_urls: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialise to a dict suitable for JSON storage in CrawlLog."""
        return {
            "board": self.board,
            "anomaly_type": self.anomaly_type,
            "deviation": round(self.deviation, 4),
            "description": self.description,
            "affected_urls": self.affected_urls,
        }


class AnomalyDetector:
    """Detects structural anomalies between consecutive crawl cycles.

    Usage:
        detector = AnomalyDetector(deviation_threshold=0.20)
        previous = {"counts": {"aqa": 100}, "urls": {"https://..."}}
        current  = {"counts": {"aqa": 60},  "urls": set()}
        reports = detector.check_all(previous, current)

    Args:
        deviation_threshold: Fractional deviation that triggers a count anomaly.
                             Default 0.20 (20%).
    """

    def __init__(self, deviation_threshold: float = 0.20) -> None:
        self._threshold = deviation_threshold

    # ---------------------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------------------

    def check_all(
        self,
        previous: dict[str, Any],
        current: dict[str, Any],
    ) -> list[AnomalyReport]:
        """Run all anomaly checks and return combined report list.

        Args:
            previous: Dict with keys "counts" (board -> int) and "urls" (set of str).
            current: Same structure as previous but for the current crawl.

        Returns:
            List of AnomalyReport objects, one per detected anomaly.
        """
        reports: list[AnomalyReport] = []

        prev_counts = previous.get("counts", {})
        curr_counts = current.get("counts", {})
        reports.extend(self.check_count_deviation(prev_counts, curr_counts))

        prev_urls = previous.get("urls", set())
        curr_urls = current.get("urls", set())
        missing = self.find_missing_urls(prev_urls, curr_urls)
        if missing:
            report = AnomalyReport(
                board="all",
                anomaly_type="missing_urls",
                deviation=0.0,
                description=f"{len(missing)} previously discovered URLs not found in current crawl",
                affected_urls=list(missing),
            )
            reports.append(report)

        if reports:
            logger.warning(
                "Anomaly detector found %d anomalies across all boards", len(reports)
            )
        return reports

    def check_count_deviation(
        self,
        previous_counts: dict[str, int],
        current_counts: dict[str, int],
    ) -> list[AnomalyReport]:
        """Check for significant count deviations per board.

        Args:
            previous_counts: Map of board -> resource count from last crawl.
            current_counts: Map of board -> resource count from current crawl.

        Returns:
            List of AnomalyReport objects for boards with deviation > threshold.
        """
        reports: list[AnomalyReport] = []

        all_boards = set(previous_counts) | set(current_counts)
        for board in all_boards:
            prev = previous_counts.get(board, 0)
            curr = current_counts.get(board, 0)

            if prev == 0:
                # Cannot compute meaningful deviation without a baseline
                logger.debug(
                    "No baseline count for board=%s; skipping deviation check", board
                )
                continue

            deviation = abs(curr - prev) / prev

            if deviation > self._threshold:
                direction = "dropped" if curr < prev else "increased"
                description = (
                    f"Resource count for board={board} {direction} by "
                    f"{deviation * 100:.1f}% "
                    f"(previous={prev}, current={curr})"
                )
                report = AnomalyReport(
                    board=board,
                    anomaly_type="count_deviation",
                    deviation=deviation,
                    description=description,
                    affected_urls=[],
                )
                reports.append(report)
                logger.warning(
                    "Count anomaly: board=%s deviation=%.1f%% (prev=%d curr=%d)",
                    board,
                    deviation * 100,
                    prev,
                    curr,
                )

        return reports

    def find_missing_urls(
        self,
        previous_urls: set[str],
        current_urls: set[str],
    ) -> set[str]:
        """Find URLs that were present in the previous crawl but absent now.

        Args:
            previous_urls: Set of URLs found in the last crawl cycle.
            current_urls: Set of URLs found in the current crawl cycle.

        Returns:
            Set of URLs that are missing from the current crawl.
        """
        if not previous_urls:
            return set()

        missing = previous_urls - current_urls

        if missing:
            logger.info(
                "Missing URLs detected: %d URLs present in previous crawl but not current",
                len(missing),
            )

        return missing
