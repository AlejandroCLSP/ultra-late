"""
Unit tests for app/config.py (Settings class).

Tests validate:
  - Default values are correct
  - Environment variable overrides work
  - Validators reject invalid values
  - get_settings() caching works correctly
"""

import os
import pytest
from unittest.mock import patch

from app.config import Settings, get_settings


# ---------------------------------------------------------------------------
# Default value tests
# ---------------------------------------------------------------------------

class TestSettingsDefaults:
    def _make_settings(self, **overrides) -> Settings:
        """Create a fresh Settings instance with optional overrides,
        bypassing any .env file on disk."""
        env_defaults = {
            "DATA_ROOT": "/exam-platform-data",
            "DATABASE_URL": "sqlite:///./exam-platform.db",
            "REDIS_URL": "redis://localhost:6379/0",
        }
        env_defaults.update(overrides)
        with patch.dict(os.environ, env_defaults, clear=False):
            return Settings(
                _env_file=None,  # disable .env file loading in tests
            )

    def test_data_root_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.DATA_ROOT == "/exam-platform-data"

    def test_database_url_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert "sqlite" in s.DATABASE_URL

    def test_crawl_rate_limit_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.CRAWL_RATE_LIMIT_PER_SECOND == 1.0

    def test_metadata_confidence_threshold_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.METADATA_CONFIDENCE_THRESHOLD == 0.7

    def test_extraction_confidence_threshold_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.EXTRACTION_CONFIDENCE_THRESHOLD == 0.7

    def test_spec_mapping_auto_approve_threshold_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.SPEC_MAPPING_AUTO_APPROVE_THRESHOLD == 0.85

    def test_environment_default(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.ENVIRONMENT == "development"

    def test_cors_origins_default_includes_vite_port(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert "http://localhost:5173" in s.CORS_ORIGINS

    def test_crawl_schedule_aqa_default_is_cron_string(self):
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        # Should be a non-empty cron string
        assert s.CRAWL_SCHEDULE_AQA
        assert len(s.CRAWL_SCHEDULE_AQA.split()) == 5  # 5 cron fields


# ---------------------------------------------------------------------------
# Environment variable override tests
# ---------------------------------------------------------------------------

class TestSettingsEnvOverrides:
    def test_data_root_overridable(self):
        with patch.dict(os.environ, {"DATA_ROOT": "/custom/path"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.DATA_ROOT == "/custom/path"

    def test_database_url_overridable(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost/examdb"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert "postgresql" in s.DATABASE_URL

    def test_rate_limit_overridable(self):
        with patch.dict(os.environ, {"CRAWL_RATE_LIMIT_PER_SECOND": "0.5"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.CRAWL_RATE_LIMIT_PER_SECOND == 0.5

    def test_environment_overridable(self):
        with patch.dict(os.environ, {"ENVIRONMENT": "production"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.ENVIRONMENT == "production"


# ---------------------------------------------------------------------------
# Validator rejection tests
# ---------------------------------------------------------------------------

class TestSettingsValidation:
    def test_rate_limit_zero_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"CRAWL_RATE_LIMIT_PER_SECOND": "0"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_rate_limit_negative_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"CRAWL_RATE_LIMIT_PER_SECOND": "-1"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_rate_limit_too_high_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"CRAWL_RATE_LIMIT_PER_SECOND": "11"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_metadata_threshold_out_of_range_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"METADATA_CONFIDENCE_THRESHOLD": "1.5"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_extraction_threshold_negative_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"EXTRACTION_CONFIDENCE_THRESHOLD": "-0.1"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_spec_mapping_threshold_above_one_raises(self):
        with pytest.raises(Exception):
            with patch.dict(os.environ, {"SPEC_MAPPING_AUTO_APPROVE_THRESHOLD": "2.0"}):
                Settings(_env_file=None)  # type: ignore[call-arg]

    def test_valid_boundary_rate_limit_zero_point_one(self):
        with patch.dict(os.environ, {"CRAWL_RATE_LIMIT_PER_SECOND": "0.1"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.CRAWL_RATE_LIMIT_PER_SECOND == 0.1

    def test_valid_boundary_threshold_zero(self):
        with patch.dict(os.environ, {"METADATA_CONFIDENCE_THRESHOLD": "0.0"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.METADATA_CONFIDENCE_THRESHOLD == 0.0

    def test_valid_boundary_threshold_one(self):
        with patch.dict(os.environ, {"METADATA_CONFIDENCE_THRESHOLD": "1.0"}):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
            assert s.METADATA_CONFIDENCE_THRESHOLD == 1.0


# ---------------------------------------------------------------------------
# Threshold sensible range assertions
# ---------------------------------------------------------------------------

class TestThresholdSensibleRanges:
    """Validate that default thresholds are within sensible ranges for
    production use without requiring manual review of every record."""

    def _settings(self) -> Settings:
        return Settings(_env_file=None)  # type: ignore[call-arg]

    def test_metadata_confidence_threshold_in_sensible_range(self):
        s = self._settings()
        assert 0.5 <= s.METADATA_CONFIDENCE_THRESHOLD <= 0.95, (
            f"METADATA_CONFIDENCE_THRESHOLD {s.METADATA_CONFIDENCE_THRESHOLD} "
            "is outside the expected 0.5–0.95 range"
        )

    def test_extraction_confidence_threshold_in_sensible_range(self):
        s = self._settings()
        assert 0.5 <= s.EXTRACTION_CONFIDENCE_THRESHOLD <= 0.95

    def test_spec_mapping_auto_approve_threshold_in_sensible_range(self):
        s = self._settings()
        # Auto-approve should be higher than the basic thresholds
        assert 0.7 <= s.SPEC_MAPPING_AUTO_APPROVE_THRESHOLD <= 1.0


# ---------------------------------------------------------------------------
# get_settings() caching
# ---------------------------------------------------------------------------

class TestGetSettingsCaching:
    def test_get_settings_returns_same_instance(self):
        """get_settings() uses @lru_cache so it must return the same object."""
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_get_settings_is_settings_instance(self):
        assert isinstance(get_settings(), Settings)
