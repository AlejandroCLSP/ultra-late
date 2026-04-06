"""
tests/unit/test_time_estimation.py — Unit tests for time estimation service.

Tests:
  - auto_estimate_duration returns total_marks * 1.0 minutes
  - user can override the estimate
  - QA warning when override differs >20% from auto-estimate
  - duration stored on PaperBuild on save

TDD: imports builder_service.estimate_duration (extended in Phase 10).
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from app.services.paper_builder.builder_service import estimate_duration


class TestAutoEstimate:
    def test_estimate_equals_total_marks(self):
        """1 minute per mark is the auto-estimate rule."""
        assert estimate_duration(total_marks=60) == 60

    def test_estimate_zero_marks(self):
        assert estimate_duration(total_marks=0) == 0

    def test_estimate_large_paper(self):
        assert estimate_duration(total_marks=120) == 120

    def test_estimate_single_mark(self):
        assert estimate_duration(total_marks=1) == 1


class TestOverrideValidation:
    """Tests for QA-level deviation check: user override vs auto-estimate."""

    def test_override_within_20_percent_no_warning(self):
        """70 min vs 60 auto = +16.7%; within 20% -> no warning."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=60, override_minutes=70)
        assert result["warn"] is False

    def test_override_at_exactly_20_percent_no_warning(self):
        """72 min vs 60 auto = +20.0%; boundary -> no warning."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=60, override_minutes=72)
        assert result["warn"] is False

    def test_override_above_20_percent_warns(self):
        """90 min vs 60 auto = +50%; exceeds 20% -> warning."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=60, override_minutes=90)
        assert result["warn"] is True
        assert "deviation" in result

    def test_override_too_short_warns(self):
        """5 min vs 60 auto = -91.7%; exceeds 20% -> warning."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=60, override_minutes=5)
        assert result["warn"] is True

    def test_override_none_no_warning(self):
        """No override provided — no warning."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=60, override_minutes=None)
        assert result["warn"] is False

    def test_zero_marks_no_division_error(self):
        """Edge case: 0 marks means 0 auto-estimate; override can't be checked."""
        from app.services.paper_builder.builder_service import check_duration_override
        result = check_duration_override(total_marks=0, override_minutes=30)
        assert result["warn"] is False  # can't measure deviation against 0


class TestDurationPersistence:
    def test_update_paper_metadata_stores_duration(self):
        """update_paper_metadata should accept duration_minutes and persist it."""
        from app.services.paper_builder import builder_service
        db = MagicMock()

        mock_paper = MagicMock()
        mock_paper.id = 1
        mock_paper.duration_minutes = None

        db.get.return_value = mock_paper
        db.commit.return_value = None
        db.refresh.return_value = None

        with patch.object(builder_service, "get_paper", return_value=mock_paper):
            result = builder_service.update_paper_metadata(
                db, paper_id=1, duration_minutes=75
            )
        assert mock_paper.duration_minutes == 75
