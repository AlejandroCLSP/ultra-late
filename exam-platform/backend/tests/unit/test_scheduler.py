"""
tests/unit/test_scheduler.py — TDD tests for crawl scheduler.

Tests cover:
  - Weekly full crawl schedule
  - Daily incremental crawl during exam seasons (Apr-Jun, Oct-Nov)
  - Weekly incremental crawl off-season
  - Manual trigger
  - Per-board configurable schedule
  - Exam season detection

Run: pytest tests/unit/test_scheduler.py
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from app.services.crawler.scheduler import CrawlScheduler, is_exam_season


# ---------------------------------------------------------------------------
# Exam season detection tests
# ---------------------------------------------------------------------------

class TestIsExamSeason:
    def test_april_is_exam_season(self):
        assert is_exam_season(date(2023, 4, 15)) is True

    def test_may_is_exam_season(self):
        assert is_exam_season(date(2023, 5, 1)) is True

    def test_june_is_exam_season(self):
        assert is_exam_season(date(2023, 6, 30)) is True

    def test_october_is_exam_season(self):
        assert is_exam_season(date(2023, 10, 15)) is True

    def test_november_is_exam_season(self):
        assert is_exam_season(date(2023, 11, 1)) is True

    def test_january_is_not_exam_season(self):
        assert is_exam_season(date(2023, 1, 15)) is False

    def test_february_is_not_exam_season(self):
        assert is_exam_season(date(2023, 2, 15)) is False

    def test_march_is_not_exam_season(self):
        assert is_exam_season(date(2023, 3, 15)) is False

    def test_july_is_not_exam_season(self):
        assert is_exam_season(date(2023, 7, 15)) is False

    def test_august_is_not_exam_season(self):
        assert is_exam_season(date(2023, 8, 15)) is False

    def test_september_is_not_exam_season(self):
        assert is_exam_season(date(2023, 9, 15)) is False

    def test_december_is_not_exam_season(self):
        assert is_exam_season(date(2023, 12, 25)) is False


# ---------------------------------------------------------------------------
# CrawlScheduler tests
# ---------------------------------------------------------------------------

class TestCrawlScheduler:
    def test_scheduler_instantiates(self):
        """CrawlScheduler can be instantiated."""
        scheduler = CrawlScheduler()
        assert scheduler is not None

    def test_get_incremental_interval_during_exam_season(self):
        """Incremental interval is 1 day during exam season."""
        scheduler = CrawlScheduler()
        interval = scheduler.get_incremental_interval_days(date(2023, 5, 15))
        assert interval == 1

    def test_get_incremental_interval_off_season(self):
        """Incremental interval is 7 days off-season."""
        scheduler = CrawlScheduler()
        interval = scheduler.get_incremental_interval_days(date(2023, 8, 15))
        assert interval == 7

    def test_get_full_crawl_interval_is_always_7_days(self):
        """Full crawl always runs weekly regardless of season."""
        scheduler = CrawlScheduler()
        assert scheduler.get_full_crawl_interval_days() == 7

    def test_manual_trigger_returns_crawl_spec(self):
        """Manual trigger returns a crawl spec dict."""
        scheduler = CrawlScheduler()
        spec = scheduler.trigger_manual_crawl(board="aqa", crawl_type="incremental")
        assert spec["board"] == "aqa"
        assert spec["crawl_type"] == "incremental"
        assert "triggered_at" in spec

    def test_manual_trigger_full_crawl(self):
        """Manual full crawl trigger returns correct type."""
        scheduler = CrawlScheduler()
        spec = scheduler.trigger_manual_crawl(board="ocr", crawl_type="full")
        assert spec["crawl_type"] == "full"

    def test_get_next_crawl_time_returns_datetime(self):
        """get_next_crawl_time returns a datetime object."""
        scheduler = CrawlScheduler()
        next_time = scheduler.get_next_crawl_time(board="aqa", crawl_type="incremental")
        assert isinstance(next_time, datetime)

    def test_per_board_schedule_override(self):
        """Per-board schedule configuration is respected."""
        board_config = {"aqa": {"incremental_interval_days": 2}}
        scheduler = CrawlScheduler(board_config=board_config)
        interval = scheduler.get_incremental_interval_days(
            date(2023, 8, 15), board="aqa"
        )
        # Board-specific config overrides default
        assert interval == 2

    def test_boards_without_config_use_default_schedule(self):
        """Boards without specific config use the default schedule."""
        board_config = {"aqa": {"incremental_interval_days": 2}}
        scheduler = CrawlScheduler(board_config=board_config)
        interval = scheduler.get_incremental_interval_days(
            date(2023, 8, 15), board="ocr"
        )
        assert interval == 7  # default off-season

    def test_schedule_crawl_returns_schedule_entry(self):
        """schedule_crawl returns a schedule entry dict."""
        scheduler = CrawlScheduler()
        entry = scheduler.schedule_crawl(board="aqa", crawl_type="full")
        assert "board" in entry
        assert "crawl_type" in entry
        assert "next_run_at" in entry

    def test_is_due_checks_if_crawl_should_run(self):
        """is_due returns True when next scheduled crawl time has passed."""
        scheduler = CrawlScheduler()
        # A crawl last run in 2020 is definitely due
        last_run = datetime(2020, 1, 1, 0, 0, 0)
        assert scheduler.is_due(board="aqa", crawl_type="full", last_run=last_run) is True

    def test_is_due_returns_false_when_recently_run(self):
        """is_due returns False when crawl was run very recently."""
        scheduler = CrawlScheduler()
        # A crawl run now is not yet due
        last_run = datetime.utcnow()
        assert scheduler.is_due(board="aqa", crawl_type="full", last_run=last_run) is False
