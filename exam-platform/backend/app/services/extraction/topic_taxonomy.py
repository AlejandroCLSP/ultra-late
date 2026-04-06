"""
topic_taxonomy.py — Topic taxonomy loader and assignment utilities.

Provides:
  - load_taxonomy(subject) -> list[dict]
      Loads the seed JSON taxonomy for the given subject name and returns
      the ``topics`` list. Results are cached after first load.

  - TaxonomyLoader
      Class-based interface that wraps load_taxonomy() with a configurable
      seed directory. Suitable for dependency injection in tests.

Design decisions:
- Algorithmic only — no ML.
- JSON files live in backend/seed_data/topics_<subject>.json.
- Subject names are normalised: spaces/hyphens -> underscores, lowercase.
- The topics list structure mirrors the seed JSON schema:
    [
      {
        "name": str,
        "path": str,
        "keywords": [str, ...],
        "children": [<same structure>, ...]
      },
      ...
    ]
- Both ``name`` and ``path`` are optional at the top level; nodes should have
  at least one of them.
- load_taxonomy() raises FileNotFoundError for unknown subjects (after
  normalisation) so callers can handle missing taxonomies explicitly.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Default seed data directory: sibling of backend/app/ -> backend/seed_data/
_DEFAULT_SEED_DIR: Path = Path(__file__).parent.parent.parent.parent / "seed_data"

# Mapping from common subject aliases to canonical filename stems.
# Normalisation is applied first (lower, strip, spaces->underscores) so
# "Computer Science" -> "computer_science" -> canonical key match.
_SUBJECT_ALIASES: dict[str, str] = {
    "maths": "mathematics",
    "math": "mathematics",
    "biology": "sciences",
    "chemistry": "sciences",
    "physics": "sciences",
    "science": "sciences",
    "combined science": "sciences",
    "english language": "english",
    "english literature": "english",
    "cs": "computer_science",
    "computing": "computer_science",
    "comp sci": "computer_science",
    "econ": "economics",
}


def _normalise_subject(subject: str) -> str:
    """Normalise a subject string to a seed-file stem.

    Applies: strip whitespace, lowercase, replace spaces/hyphens with
    underscores, then apply the alias table.
    """
    normalised = subject.strip().lower().replace(" ", "_").replace("-", "_")
    return _SUBJECT_ALIASES.get(normalised, normalised)


@lru_cache(maxsize=None)
def _load_from_disk(filepath: str) -> list[dict[str, Any]]:
    """Load and cache a taxonomy JSON file from disk.

    The filepath is the string representation of an absolute Path, so that
    lru_cache can use it as a hashable cache key.

    Returns the ``topics`` list from the JSON root dict.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file does not contain a valid ``topics`` list.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Taxonomy file not found: {path}")

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, dict):
        raise ValueError(f"Taxonomy file must be a JSON object, got {type(data).__name__}: {path}")
    if "topics" not in data:
        raise ValueError(f"Taxonomy file missing 'topics' key: {path}")
    topics = data["topics"]
    if not isinstance(topics, list):
        raise ValueError(f"'topics' must be a list in {path}")

    logger.debug("Loaded %d top-level topics from %s", len(topics), path)
    return topics


def load_taxonomy(subject: str, seed_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load the topic taxonomy for a given subject.

    The taxonomy is loaded from a JSON seed file named
    ``topics_<normalised_subject>.json`` inside *seed_dir* (defaulting to
    the backend's seed_data/ directory).

    Results are cached per unique (filepath) key — subsequent calls for the
    same subject are served from memory.

    Args:
        subject: Subject name. Normalised before lookup (case-insensitive,
                 spaces/hyphens -> underscores). Known aliases resolved.
        seed_dir: Override the seed data directory (primarily for testing).

    Returns:
        List of taxonomy topic dicts, each with ``name``/``path``,
        ``keywords``, and ``children``.

    Raises:
        FileNotFoundError: If no taxonomy file exists for the subject.
        ValueError: If the JSON file is malformed.
    """
    resolved_dir = Path(seed_dir) if seed_dir is not None else _DEFAULT_SEED_DIR
    canonical = _normalise_subject(subject)
    filepath = resolved_dir / f"topics_{canonical}.json"
    return _load_from_disk(str(filepath))


class TaxonomyLoader:
    """Class-based taxonomy loader with configurable seed directory.

    Preferred for use in application services where the seed directory
    may be injected (e.g. from Settings.DATA_ROOT or from tests).

    Example::

        loader = TaxonomyLoader(seed_dir=Path("/exam-platform-data/seed"))
        maths_taxonomy = loader.load("mathematics")
        econ_taxonomy = loader.load("economics")
    """

    def __init__(self, seed_dir: Path | str | None = None) -> None:
        self._seed_dir: Path = Path(seed_dir) if seed_dir is not None else _DEFAULT_SEED_DIR

    def load(self, subject: str) -> list[dict[str, Any]]:
        """Load the taxonomy for *subject* using this loader's seed directory.

        Delegates to :func:`load_taxonomy` with the configured seed directory.

        Args:
            subject: Subject name (normalised internally).

        Returns:
            List of taxonomy topic dicts.

        Raises:
            FileNotFoundError: If the taxonomy file does not exist.
            ValueError: If the file is structurally invalid.
        """
        return load_taxonomy(subject, seed_dir=self._seed_dir)

    def subjects_available(self) -> list[str]:
        """Return a list of subjects for which seed taxonomy files exist.

        Subject names are returned as canonical stems (e.g. ``"mathematics"``,
        ``"economics"``) derived from filenames matching ``topics_*.json``.
        """
        stems = [
            f.stem.removeprefix("topics_")
            for f in self._seed_dir.glob("topics_*.json")
        ]
        return sorted(stems)
