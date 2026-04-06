"""
Alembic environment configuration for exam-platform.

Configured to:
  - Read DATABASE_URL from app.config (Settings), not from alembic.ini
  - Import Base.metadata from app.database so autogenerate detects all models
  - Support both offline (script) and online (live DB) migration modes
"""

import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context

# ---------------------------------------------------------------------------
# Ensure the backend/ directory is on sys.path so we can import app.*
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings  # noqa: E402
from app.database import Base  # noqa: E402

# Import all models here so that autogenerate detects them.
# Add new model imports as each phase introduces them.
# Phase 0: no models yet (Base only)
# Phase 1: Resource and CrawlLog models
from app.models import resource, crawl_log  # noqa: F401

# Phase 2: Question, Equation, ImageAsset, QuestionGroup, ReferenceDocument, FormulaLibraryEntry
from app.models import question, question_group, reference_document  # noqa: F401

# Phase 4: SpecificationPoint
from app.models import specification  # noqa: F401

# Phase 5: ExaminerInsight
from app.models import examiner_insight  # noqa: F401

# Phase 6: User, UserPreference, StudentProfile, UserSession
from app.models import user  # noqa: F401

# ---------------------------------------------------------------------------
# Alembic config object
# ---------------------------------------------------------------------------
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override the sqlalchemy.url from settings (ignores alembic.ini value)
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

target_metadata = Base.metadata


# ---------------------------------------------------------------------------
# Offline migration (generates SQL script without connecting to DB)
# ---------------------------------------------------------------------------

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (SQL script output only)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # Required for SQLite ALTER TABLE support
    )

    with context.begin_transaction():
        context.run_migrations()


# ---------------------------------------------------------------------------
# Online migration (connects to DB and runs migrations directly)
# ---------------------------------------------------------------------------

def run_migrations_online() -> None:
    """Run migrations in 'online' mode (direct DB connection)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # Required for SQLite ALTER TABLE support
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
