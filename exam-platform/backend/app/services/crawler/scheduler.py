"""
app/services/crawler/scheduler.py — Crawl scheduling logic.

Scheduling rules:
  - Full crawl: weekly (every 7 days) for all boards
  - Incremental crawl:
      - During exam season (Apr-Jun, Oct-Nov): daily
      - Off-season: weekly

Exam seasons:
  - Apr-Jun: Main exam series (A-level, GCSE)
  - Oct-Nov: Autumn/retake series

Per-board schedule overrides can be set in config:
  board_config = {"aqa": {"incremental_interval_days": 2}}

Celery beat integration: the Celery tasks module (crawl_tasks.py) uses
get_next_crawl_time() to schedule the periodic_task beat schedule.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exam season months (1-indexed)
# ---------------------------------------------------------------------------

EXAM_SEASON_MONTHS: frozenset[int] = frozenset([4, 5, 6, 10, 11])

DEFAULT_INCREMENTAL_INTERVAL_EXAM_SEASON = 1    # daily
DEFAULT_INCREMENTAL_INTERVAL_OFF_SEASON = 7     # weekly
DEFAULT_FULL_CRAWL_INTERVAL = 7                 # always weekly


def is_exam_season(check_date: date) -> bool:
    """Determine whether a date falls within an exam season.

    Exam seasons are April–June (main series) and October–November (retake series).

    Args:
        check_date: The date to check.

    Returns:
        True if the date is within an exam season month.
    """
    return check_date.month in EXAM_SEASON_MONTHS


class CrawlScheduler:
    """Determines when crawls should run for each board.

    Encapsulates the scheduling rules:
      - Full crawls: every 7 days
      - Incremental: daily during exam season, weekly off-season
      - Per-board config overrides the defaults

    Args:
        board_config: Optional dict mapping board names to their specific
                      schedule configuration. Example:
                      {"aqa": {"incremental_interval_days": 2}}
    """

    def __init__(self, board_config: dict[str, dict[str, Any]] | None = None) -> None:
        self._board_config = board_config or {}

    # ---------------------------------------------------------------------------
    # Interval queries
    # ---------------------------------------------------------------------------

    def get_full_crawl_interval_days(self) -> int:
        """Return the full crawl interval in days (always 7)."""
        return DEFAULT_FULL_CRAWL_INTERVAL

    def get_incremental_interval_days(
        self,
        check_date: date,
        board: str | None = None,
    ) -> int:
        """Return the incremental crawl interval in days for a given date.

        If a board-specific override is set in board_config, that takes
        precedence over the season-based default.

        Args:
            check_date: The date to evaluate season for.
            board: Optional board name to check for per-board override.

        Returns:
            Number of days between incremental crawls.
        """
        # Check per-board override
        if board:
            board_cfg = self._board_config.get(board.lower(), {})
            if "incremental_interval_days" in board_cfg:
                return board_cfg["incremental_interval_days"]

        # Season-based default
        if is_exam_season(check_date):
            return DEFAULT_INCREMENTAL_INTERVAL_EXAM_SEASON
        return DEFAULT_INCREMENTAL_INTERVAL_OFF_SEASON

    # ---------------------------------------------------------------------------
    # Scheduling
    # ---------------------------------------------------------------------------

    def schedule_crawl(self, board: str, crawl_type: str) -> dict[str, Any]:
        """Create a schedule entry for a board crawl.

        Args:
            board: Board identifier (e.g. "aqa", "ocr").
            crawl_type: "full" or "incremental".

        Returns:
            Schedule entry dict with board, crawl_type, and next_run_at.
        """
        next_run = self.get_next_crawl_time(board=board, crawl_type=crawl_type)
        entry = {
            "board": board,
            "crawl_type": crawl_type,
            "next_run_at": next_run.isoformat(),
        }
        logger.info(
            "Scheduled %s crawl for board=%s at %s",
            crawl_type,
            board,
            next_run.isoformat(),
        )
        return entry

    def get_next_crawl_time(
        self,
        board: str,
        crawl_type: str,
        from_time: datetime | None = None,
    ) -> datetime:
        """Calculate the next crawl time from a reference time.

        Args:
            board: Board identifier.
            crawl_type: "full" or "incremental".
            from_time: Reference datetime (defaults to now UTC).

        Returns:
            Datetime when the next crawl should run.
        """
        now = from_time or datetime.now(tz=timezone.utc)
        today = now.date()

        if crawl_type == "full":
            interval_days = self.get_full_crawl_interval_days()
        else:
            interval_days = self.get_incremental_interval_days(today, board=board)

        return now + timedelta(days=interval_days)

    def is_due(
        self,
        board: str,
        crawl_type: str,
        last_run: datetime,
        reference_time: datetime | None = None,
    ) -> bool:
        """Check whether a crawl is due based on the last run time.

        Args:
            board: Board identifier.
            crawl_type: "full" or "incremental".
            last_run: When the last crawl of this type ran.
            reference_time: Time to compare against (defaults to now UTC).

        Returns:
            True if sufficient time has passed since last_run.
        """
        now = reference_time or datetime.now(tz=timezone.utc)
        today = now.date()

        if crawl_type == "full":
            interval_days = self.get_full_crawl_interval_days()
        else:
            interval_days = self.get_incremental_interval_days(today, board=board)

        # Make last_run timezone-aware if necessary for comparison
        if last_run.tzinfo is None:
            last_run = last_run.replace(tzinfo=timezone.utc)

        elapsed = now - last_run
        return elapsed >= timedelta(days=interval_days)

    def trigger_manual_crawl(self, board: str, crawl_type: str) -> dict[str, Any]:
        """Trigger an immediate manual crawl (bypasses schedule).

        Args:
            board: Board identifier.
            crawl_type: "full" or "incremental".

        Returns:
            Crawl spec dict describing the triggered crawl.
        """
        now = datetime.now(tz=timezone.utc)
        spec = {
            "board": board,
            "crawl_type": crawl_type,
            "triggered_at": now.isoformat(),
            "manual": True,
        }
        logger.info(
            "Manual crawl triggered: board=%s type=%s at %s",
            board,
            crawl_type,
            now.isoformat(),
        )
        return spec
