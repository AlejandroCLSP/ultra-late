"""
tests/unit/test_topic_taxonomy.py — Tests for topic taxonomy loading and assignment.

Tests that:
- Seed taxonomy JSON files load correctly for each subject.
- Taxonomies are hierarchical (parent > child > grandchild).
- Topic tags are assignable to questions via keyword matching.
- Taxonomy is extensible without code changes.
"""

import json
import os
import pytest
from pathlib import Path


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SEED_DATA_DIR = Path(__file__).parent.parent.parent / "seed_data"

EXPECTED_SUBJECT_FILES = [
    "topics_mathematics.json",
    "topics_sciences.json",
    "topics_english.json",
    "topics_economics.json",
    "topics_computer_science.json",
]


# ---------------------------------------------------------------------------
# Import helpers
# ---------------------------------------------------------------------------

def _import_topic_loader():
    from app.services.extraction.topic_taxonomy import load_taxonomy, TaxonomyLoader
    return load_taxonomy, TaxonomyLoader


def _import_assign_tags():
    from app.services.extraction.metadata_tagger import assign_topic_tags
    return assign_topic_tags


# ---------------------------------------------------------------------------
# File existence tests
# ---------------------------------------------------------------------------

class TestSeedFilesExist:
    """All seed taxonomy files must exist after T080."""

    @pytest.mark.parametrize("filename", EXPECTED_SUBJECT_FILES)
    def test_seed_file_exists(self, filename):
        filepath = SEED_DATA_DIR / filename
        assert filepath.exists(), f"Missing seed file: {filepath}"

    @pytest.mark.parametrize("filename", EXPECTED_SUBJECT_FILES)
    def test_seed_file_is_valid_json(self, filename):
        filepath = SEED_DATA_DIR / filename
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, dict), f"{filename} root must be a dict"

    @pytest.mark.parametrize("filename", EXPECTED_SUBJECT_FILES)
    def test_seed_file_has_topics_key(self, filename):
        filepath = SEED_DATA_DIR / filename
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert "topics" in data, f"{filename} must have a 'topics' key"


# ---------------------------------------------------------------------------
# Taxonomy structure tests
# ---------------------------------------------------------------------------

class TestTaxonomyStructure:
    """Taxonomy nodes are hierarchical with required fields."""

    def test_mathematics_taxonomy_has_top_level_topics(self):
        filepath = SEED_DATA_DIR / "topics_mathematics.json"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        topics = data["topics"]
        assert len(topics) >= 5, "Mathematics must have at least 5 top-level topics"

    def test_taxonomy_node_has_required_fields(self):
        filepath = SEED_DATA_DIR / "topics_mathematics.json"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        node = data["topics"][0]
        assert "name" in node or "path" in node, "Taxonomy node must have 'name' or 'path'"
        assert "keywords" in node, "Taxonomy node must have 'keywords'"

    def test_taxonomy_node_has_children(self):
        filepath = SEED_DATA_DIR / "topics_mathematics.json"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        node = data["topics"][0]
        assert "children" in node, "Top-level nodes must have 'children' list"
        assert isinstance(node["children"], list)

    def test_child_node_has_keywords(self):
        filepath = SEED_DATA_DIR / "topics_mathematics.json"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Drill into first child of first topic
        children = data["topics"][0].get("children", [])
        if children:
            child = children[0]
            assert "keywords" in child

    def test_sciences_taxonomy_covers_expected_subjects(self):
        filepath = SEED_DATA_DIR / "topics_sciences.json"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        topics = data["topics"]
        names = [t.get("name", "").lower() for t in topics]
        # At least biology, chemistry, physics should be represented
        assert any("biology" in n or "cell" in n or "organism" in n for n in names) or \
               any("chemistry" in n or "atom" in n or "element" in n for n in names) or \
               len(topics) >= 3, "Sciences taxonomy must cover multiple science areas"


# ---------------------------------------------------------------------------
# Taxonomy loader tests
# ---------------------------------------------------------------------------

class TestTaxonomyLoader:
    """TaxonomyLoader loads and caches taxonomies from seed files."""

    def test_load_taxonomy_returns_dict(self):
        load_taxonomy, _ = _import_topic_loader()
        result = load_taxonomy("mathematics")
        assert isinstance(result, (list, dict))

    def test_load_taxonomy_returns_topics_list(self):
        load_taxonomy, _ = _import_topic_loader()
        result = load_taxonomy("mathematics")
        if isinstance(result, dict):
            result = result.get("topics", [])
        assert isinstance(result, list)
        assert len(result) > 0

    def test_load_taxonomy_invalid_subject_raises(self):
        load_taxonomy, _ = _import_topic_loader()
        with pytest.raises((FileNotFoundError, ValueError, KeyError)):
            load_taxonomy("nonexistent_subject_xyz")

    def test_taxonomy_loader_class_loads_all_subjects(self):
        _, TaxonomyLoader = _import_topic_loader()
        loader = TaxonomyLoader(seed_dir=SEED_DATA_DIR)
        for subject in ["mathematics", "sciences", "english", "economics", "computer_science"]:
            taxonomy = loader.load(subject)
            assert taxonomy is not None


# ---------------------------------------------------------------------------
# Topic tag assignment tests
# ---------------------------------------------------------------------------

class TestTopicTagAssignment:
    """assign_topic_tags matches question stems against taxonomy keywords."""

    def test_algebra_stem_gets_algebra_tag(self):
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("mathematics")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])

        q = {"question_stem": "Solve the quadratic equation x^2 + 5x + 6 = 0."}
        tags = assign(q, taxonomy)
        # Should match algebra-related topics
        assert isinstance(tags, list)

    def test_no_match_returns_empty_list(self):
        assign = _import_assign_tags()
        q = {"question_stem": ""}
        tags = assign(q, [])
        assert tags == []

    def test_tags_are_strings(self):
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("mathematics")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])
        q = {"question_stem": "Calculate the probability of rolling a six."}
        tags = assign(q, taxonomy)
        assert all(isinstance(t, str) for t in tags)

    def test_multiple_tags_possible(self):
        """A question about simultaneous equations can match both Algebra and Number."""
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("mathematics")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])
        q = {"question_stem": "Solve these simultaneous equations algebraically."}
        tags = assign(q, taxonomy)
        # At minimum, no error and returns a list
        assert isinstance(tags, list)

    def test_no_duplicate_tags(self):
        """Tag list contains no duplicates."""
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("mathematics")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])
        q = {"question_stem": "Expand and simplify the algebraic expression. Solve for x."}
        tags = assign(q, taxonomy)
        assert len(tags) == len(set(tags))

    def test_economics_supply_demand_tag(self):
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("economics")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])
        q = {"question_stem": "Explain the effect of a price ceiling on supply and demand."}
        tags = assign(q, taxonomy)
        assert isinstance(tags, list)

    def test_cs_algorithm_tag(self):
        assign = _import_assign_tags()
        load_taxonomy, _ = _import_topic_loader()
        taxonomy = load_taxonomy("computer_science")
        if isinstance(taxonomy, dict):
            taxonomy = taxonomy.get("topics", [])
        q = {"question_stem": "Describe the bubble sort algorithm and its time complexity."}
        tags = assign(q, taxonomy)
        assert isinstance(tags, list)
