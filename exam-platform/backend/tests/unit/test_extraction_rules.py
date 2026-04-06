"""
T064 — Tests for extraction rule versioning.

Rules load from versioned JSON config files. The pipeline records which
version was used. Re-running on an already-processed PDF does not duplicate
approved records.
"""

import pytest
from pathlib import Path


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------

def test_rule_loader_importable():
    from app.services.extraction.rule_loader import RuleLoader
    assert RuleLoader is not None


def test_get_current_rules_importable():
    from app.services.extraction.rule_loader import get_current_rules
    assert callable(get_current_rules)


def test_extraction_rule_set_importable():
    from app.services.extraction.rule_loader import ExtractionRuleSet
    assert ExtractionRuleSet is not None


# ---------------------------------------------------------------------------
# RuleLoader / ExtractionRuleSet shape
# ---------------------------------------------------------------------------

def test_extraction_rule_set_fields():
    from app.services.extraction.rule_loader import ExtractionRuleSet
    rules = ExtractionRuleSet(
        version="v1",
        board="AQA",
        question_number_patterns=["^\\d{1,2}$"],
        marks_patterns=["\\[\\d+ marks?\\]"],
        section_header_patterns=["^Section [A-Z]$"],
        min_question_gap_points=10.0,
    )
    for field_name in ("version", "board", "question_number_patterns",
                       "marks_patterns", "section_header_patterns"):
        assert hasattr(rules, field_name)


# ---------------------------------------------------------------------------
# Loading rules from files
# ---------------------------------------------------------------------------

def test_get_current_rules_returns_rule_set():
    from app.services.extraction.rule_loader import get_current_rules
    rules = get_current_rules("AQA")
    assert rules is not None


def test_get_current_rules_aqa():
    from app.services.extraction.rule_loader import get_current_rules, ExtractionRuleSet
    rules = get_current_rules("AQA")
    assert isinstance(rules, ExtractionRuleSet)
    assert rules.board == "AQA"


def test_get_current_rules_ocr():
    from app.services.extraction.rule_loader import get_current_rules, ExtractionRuleSet
    rules = get_current_rules("OCR")
    assert isinstance(rules, ExtractionRuleSet)
    assert rules.board == "OCR"


def test_get_current_rules_unknown_board_raises_or_defaults():
    """Unknown board should raise ValueError or return a default."""
    from app.services.extraction.rule_loader import get_current_rules
    try:
        rules = get_current_rules("UNKNOWN_BOARD")
        # Default returned — must be ExtractionRuleSet
        from app.services.extraction.rule_loader import ExtractionRuleSet
        assert isinstance(rules, ExtractionRuleSet)
    except ValueError:
        pass  # Also acceptable


def test_rules_have_version_string():
    from app.services.extraction.rule_loader import get_current_rules
    rules = get_current_rules("AQA")
    assert isinstance(rules.version, str)
    assert len(rules.version) > 0


def test_rules_have_question_number_patterns():
    from app.services.extraction.rule_loader import get_current_rules
    rules = get_current_rules("AQA")
    assert isinstance(rules.question_number_patterns, list)
    assert len(rules.question_number_patterns) > 0


def test_rules_have_marks_patterns():
    from app.services.extraction.rule_loader import get_current_rules
    rules = get_current_rules("AQA")
    assert isinstance(rules.marks_patterns, list)
    assert len(rules.marks_patterns) > 0


# ---------------------------------------------------------------------------
# Rule file existence
# ---------------------------------------------------------------------------

def test_aqa_rule_file_exists():
    """aqa_v1.json must exist in extraction_rules/."""
    from app.services.extraction.rule_loader import RULES_DIR
    aqa_file = RULES_DIR / "aqa_v1.json"
    assert aqa_file.exists(), f"Missing rule file: {aqa_file}"


def test_ocr_rule_file_exists():
    from app.services.extraction.rule_loader import RULES_DIR
    ocr_file = RULES_DIR / "ocr_v1.json"
    assert ocr_file.exists(), f"Missing rule file: {ocr_file}"


def test_rule_file_is_valid_json():
    """Rule files must be valid JSON."""
    import json
    from app.services.extraction.rule_loader import RULES_DIR
    for json_file in RULES_DIR.glob("*.json"):
        content = json_file.read_text()
        data = json.loads(content)  # raises on invalid JSON
        assert isinstance(data, dict)


# ---------------------------------------------------------------------------
# Rule version recorded
# ---------------------------------------------------------------------------

def test_get_version_for_board():
    from app.services.extraction.rule_loader import get_current_version
    version = get_current_version("AQA")
    assert isinstance(version, str)
    assert version.startswith("v")


# ---------------------------------------------------------------------------
# RuleLoader class
# ---------------------------------------------------------------------------

def test_rule_loader_instantiation():
    from app.services.extraction.rule_loader import RuleLoader
    loader = RuleLoader()
    assert loader is not None


def test_rule_loader_load_rules_method():
    from app.services.extraction.rule_loader import RuleLoader
    loader = RuleLoader()
    rules = loader.load_rules("AQA")
    assert rules is not None


def test_rule_loader_caches_rules():
    """Loading the same board twice returns the same object (caching)."""
    from app.services.extraction.rule_loader import RuleLoader
    loader = RuleLoader()
    rules1 = loader.load_rules("AQA")
    rules2 = loader.load_rules("AQA")
    assert rules1 is rules2
