"""
rule_loader.py — Versioned extraction rule loading.

Loads board-specific extraction rules from JSON config files under
exam-platform/backend/extraction_rules/.

Each rule file is named {board_lower}_{version}.json, e.g. aqa_v1.json.
The loader returns an ExtractionRuleSet dataclass with compiled patterns.

Rules are cached in-process to avoid repeated disk reads.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Path to the extraction_rules/ directory relative to this file
RULES_DIR = Path(__file__).parent.parent.parent.parent / "extraction_rules"

# Current rule versions per board (bump when updating JSON files)
_CURRENT_VERSIONS: dict[str, str] = {
    "AQA": "v1",
    "OCR": "v1",
}

# Default fallback board
_DEFAULT_BOARD = "AQA"


@dataclass
class ExtractionRuleSet:
    """A complete set of extraction rules for a single board.

    Attributes:
        version: Version string (e.g. "v1").
        board: Board name (e.g. "AQA").
        question_number_patterns: List of regex strings for question numbers.
        marks_patterns: List of regex strings for marks annotations.
        section_header_patterns: List of regex strings for section headers.
        ignore_patterns: List of regex strings for text to ignore.
        min_question_gap_points: Minimum vertical gap (pt) before a new question.
        left_margin_threshold_points: Maximum x (pt) for left-margin items.
        mcq_option_patterns: Regex strings for MCQ option labels.
        compiled_question_patterns: Compiled regex objects (built from question_number_patterns).
        compiled_marks_patterns: Compiled regex objects.
    """

    version: str
    board: str
    question_number_patterns: list[str]
    marks_patterns: list[str]
    section_header_patterns: list[str]
    ignore_patterns: list[str] = field(default_factory=list)
    min_question_gap_points: float = 10.0
    left_margin_threshold_points: float = 50.0
    mcq_option_patterns: list[str] = field(default_factory=list)

    # Compiled patterns — populated post-init
    compiled_question_patterns: list[re.Pattern] = field(default_factory=list, repr=False)
    compiled_marks_patterns: list[re.Pattern] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self.compiled_question_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.question_number_patterns
        ]
        self.compiled_marks_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.marks_patterns
        ]


class RuleLoader:
    """Loads and caches ExtractionRuleSet objects from JSON files.

    Usage:
        loader = RuleLoader()
        rules = loader.load_rules("AQA")
    """

    def __init__(self, rules_dir: Optional[Path] = None) -> None:
        self._rules_dir = rules_dir or RULES_DIR
        self._cache: dict[str, ExtractionRuleSet] = {}

    def load_rules(self, board: str) -> ExtractionRuleSet:
        """Load and cache rules for a given board.

        Uses the current version from _CURRENT_VERSIONS.
        Falls back to default board if board not found.
        """
        board_upper = board.upper()
        if board_upper in self._cache:
            return self._cache[board_upper]

        version = _CURRENT_VERSIONS.get(board_upper, _CURRENT_VERSIONS[_DEFAULT_BOARD])
        rule_set = _load_rule_file(self._rules_dir, board_upper, version)
        self._cache[board_upper] = rule_set
        return rule_set

    def invalidate_cache(self) -> None:
        """Clear the in-process rule cache (used in tests)."""
        self._cache.clear()


# Module-level singleton loader
_default_loader = RuleLoader()


def get_current_rules(board: str) -> ExtractionRuleSet:
    """Return the current ExtractionRuleSet for a board.

    Convenience function using the module-level singleton loader.
    Raises ValueError if board is completely unknown and no fallback exists.
    """
    board_upper = board.upper()
    if board_upper not in _CURRENT_VERSIONS:
        # Try loading anyway — may work if a JSON file exists
        version = "v1"
        try:
            rule_set = _load_rule_file(RULES_DIR, board_upper, version)
            return rule_set
        except FileNotFoundError:
            raise ValueError(
                f"No extraction rules found for board '{board}'. "
                f"Create extraction_rules/{board.lower()}_{version}.json."
            )
    return _default_loader.load_rules(board)


def get_current_version(board: str) -> str:
    """Return the current rule version string for a board."""
    board_upper = board.upper()
    return _CURRENT_VERSIONS.get(board_upper, "v1")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_rule_file(rules_dir: Path, board: str, version: str) -> ExtractionRuleSet:
    """Load a JSON rule file and return an ExtractionRuleSet.

    Raises FileNotFoundError if the file does not exist.
    """
    filename = f"{board.lower()}_{version}.json"
    filepath = rules_dir / filename

    if not filepath.exists():
        raise FileNotFoundError(
            f"Extraction rule file not found: {filepath}"
        )

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in rule file {filepath}: {exc}") from exc

    return ExtractionRuleSet(
        version=data.get("version", version),
        board=data.get("board", board),
        question_number_patterns=data.get("question_number_patterns", []),
        marks_patterns=data.get("marks_patterns", []),
        section_header_patterns=data.get("section_header_patterns", []),
        ignore_patterns=data.get("ignore_patterns", []),
        min_question_gap_points=float(data.get("min_question_gap_points", 10.0)),
        left_margin_threshold_points=float(data.get("left_margin_threshold_points", 50.0)),
        mcq_option_patterns=data.get("mcq_option_patterns", []),
    )
