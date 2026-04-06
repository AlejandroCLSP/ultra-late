"""
exam-platform — application configuration.

Uses Pydantic BaseSettings so all values can be overridden via environment
variables or a .env file at the project root.

Usage:
    from app.config import get_settings
    settings = get_settings()
"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Environment
    # ------------------------------------------------------------------
    ENVIRONMENT: str = "development"

    # ------------------------------------------------------------------
    # Storage
    # ------------------------------------------------------------------
    DATA_ROOT: str = str(Path.home() / "exam-platform-data")
    """Root directory for all crawled PDFs, extracted assets, and exports."""

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    DATABASE_URL: str = "sqlite:///./exam-platform.db"
    """SQLAlchemy database URL.
    SQLite for development; swap to postgresql+asyncpg://... for production."""

    # ------------------------------------------------------------------
    # Redis / Celery
    # ------------------------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"

    # ------------------------------------------------------------------
    # Crawl
    # ------------------------------------------------------------------
    CRAWL_RATE_LIMIT_PER_SECOND: float = 1.0
    """Global default maximum HTTP requests per second per board domain."""

    # Per-board schedule overrides (cron-style strings, empty = use global default)
    CRAWL_SCHEDULE_AQA: str = "0 2 * * 1"     # Mondays at 02:00
    CRAWL_SCHEDULE_OCR: str = "0 3 * * 2"     # Tuesdays at 03:00
    CRAWL_SCHEDULE_EDEXCEL: str = "0 4 * * 3" # Wednesdays at 04:00
    CRAWL_SCHEDULE_WJEC: str = "0 2 * * 4"    # Thursdays at 02:00
    CRAWL_SCHEDULE_CCEA: str = "0 3 * * 5"    # Fridays at 03:00
    CRAWL_SCHEDULE_CAIE: str = "0 4 * * 6"    # Saturdays at 04:00

    # ------------------------------------------------------------------
    # Board landing page URLs (comma-separated; overrideable via env)
    # ------------------------------------------------------------------
    AQA_LANDING_URLS: List[str] = [
        "https://www.aqa.org.uk/find-past-papers-and-mark-schemes",
    ]
    """AQA past-papers finder URL. AQA uses a centralised search tool
    rather than per-subject pages (subject-specific URLs return 404)."""

    OCR_LANDING_URLS: List[str] = [
        "https://www.ocr.org.uk/qualifications/gcse/economics-j205-from-2017/assessment/",
        "https://www.ocr.org.uk/qualifications/as-and-a-level/economics-h060-h460-from-2019/assessment/",
        "https://www.ocr.org.uk/qualifications/gcse/computer-science-j277-from-2020/assessment/",
        "https://www.ocr.org.uk/qualifications/as-and-a-level/computer-science-h046-h446-from-2015/assessment/",
    ]
    """OCR past-papers assessment page URLs for Phase 1 subjects."""

    # Operator robots.txt overrides: boards where the operator has explicit
    # permission to bypass robots.txt restrictions (must be documented).
    # Set via environment: CRAWL_ROBOTS_OVERRIDES=aqa,ocr
    CRAWL_ROBOTS_OVERRIDES: List[str] = []

    # ------------------------------------------------------------------
    # Metadata / extraction thresholds
    # ------------------------------------------------------------------
    METADATA_CONFIDENCE_THRESHOLD: float = 0.7
    """Minimum confidence score for auto-accepting extracted metadata.
    Records below this threshold are flagged for manual review."""

    EXTRACTION_CONFIDENCE_THRESHOLD: float = 0.7
    """Minimum confidence score for auto-accepting question extraction results."""

    SPEC_MAPPING_AUTO_APPROVE_THRESHOLD: float = 0.85
    """Minimum semantic similarity score for automatically approving a
    specification point mapping without human review."""

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",   # Vite dev server
        "http://localhost:3000",   # Alternative dev port
        "http://localhost:8080",
    ]

    @field_validator("CRAWL_RATE_LIMIT_PER_SECOND")
    @classmethod
    def validate_rate_limit(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("CRAWL_RATE_LIMIT_PER_SECOND must be positive")
        if v > 10:
            raise ValueError(
                "CRAWL_RATE_LIMIT_PER_SECOND > 10 risks violating board rate limits"
            )
        return v

    @field_validator("METADATA_CONFIDENCE_THRESHOLD", "EXTRACTION_CONFIDENCE_THRESHOLD",
                     "SPEC_MAPPING_AUTO_APPROVE_THRESHOLD")
    @classmethod
    def validate_threshold(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Threshold values must be between 0.0 and 1.0")
        return v


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (loaded once per process)."""
    return Settings()
