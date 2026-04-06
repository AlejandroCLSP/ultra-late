"""
storage_init.py — Local disk store directory initialisation.

Creates the full directory tree expected under DATA_ROOT at startup.
Idempotent: safe to call on every application startup.

Directory layout:
  <data_root>/
    public/
      <board>/           # e.g. aqa/, ocr/, edexcel/, ...
        <subject>/
          <year>/        # e.g. 2023/, 2024/, ...
    private/             # login-gated content (stored separately)
    questions/
      images/            # extracted question images (PNG/SVG)
      equations/         # extracted equation images before LaTeX conversion
      tables/            # extracted table images
    mark_schemes/
      extracted/         # per-question mark scheme text extracted from paired MS PDFs
    examiner_insights/   # extracted insight text from examiner reports
    exports/             # generated custom paper PDFs / DOCX
    logs/                # crawl logs, extraction logs
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Boards for which we create pre-seeded subject/year placeholders
_BOARDS = ["aqa", "ocr", "edexcel", "wjec", "ccea", "caie"]


def initialise_storage(data_root: str) -> None:
    """Create the full local disk directory tree under ``data_root``.

    All directories are created with ``parents=True, exist_ok=True`` so this
    function is safe to call on every application startup.

    Args:
        data_root: Absolute path to the storage root (e.g. '/exam-platform-data').
    """
    root = Path(data_root)

    # ----------------------------------------------------------------
    # Top-level segments
    # ----------------------------------------------------------------
    directories = [
        # Public segment — one directory per board (subjects added dynamically)
        *[root / "public" / board for board in _BOARDS],
        # Private segment — login-gated materials
        root / "private",
        # Question asset extracts
        root / "questions" / "images",
        root / "questions" / "equations",
        root / "questions" / "tables",
        # Mark scheme extracts
        root / "mark_schemes" / "extracted",
        # Examiner report insight extracts
        root / "examiner_insights",
        # Export output
        root / "exports",
        # Operational logs
        root / "logs",
    ]

    created_count = 0
    for directory in directories:
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug("Created storage directory: %s", directory)
            created_count += 1
        else:
            logger.debug("Storage directory already exists: %s", directory)

    if created_count > 0:
        logger.info(
            "Initialised %d storage director%s under %s",
            created_count,
            "y" if created_count == 1 else "ies",
            root,
        )
    else:
        logger.debug("Storage already fully initialised under %s", root)
