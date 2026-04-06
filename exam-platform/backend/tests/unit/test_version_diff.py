"""
tests/unit/test_version_diff.py — Unit tests for version diff service.

Tests:
  - comparing identical versions shows no changes
  - added questions shown
  - removed questions shown
  - reordered questions shown (same IDs, different positions)
  - metadata changes detected (title, marks, etc.)
  - returns None for missing version IDs
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from app.services.paper_builder.version_service import diff_versions


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _snap(
    *,
    paper_id: int = 10,
    title: str = "Test Paper",
    total_marks: int = 30,
    question_ids: list[int] | None = None,
    sections_override: list | None = None,
) -> dict:
    """Build a minimal snapshot dict."""
    if sections_override is not None:
        sections = sections_override
    elif question_ids is not None:
        sections = [
            {
                "section_id": 1,
                "title": "Section A",
                "order_index": 0,
                "marks": total_marks,
                "questions": [
                    {"question_id": qid, "order_index": i}
                    for i, qid in enumerate(question_ids)
                ],
            }
        ]
    else:
        sections = []

    return {
        "paper_id": paper_id,
        "title": title,
        "total_marks": total_marks,
        "duration_minutes": total_marks,
        "sections": sections,
    }


def _make_version(vid: int, snapshot: dict) -> MagicMock:
    v = MagicMock()
    v.id = vid
    v.snapshot = snapshot
    return v


# ---------------------------------------------------------------------------
# Diff tests
# ---------------------------------------------------------------------------

class TestDiffVersionsIdentical:
    def test_identical_snapshots_no_changes(self):
        snap = _snap(question_ids=[1, 2, 3])
        ver_a = _make_version(1, snap)
        ver_b = _make_version(2, snap)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert result is not None
        assert result.added == []
        assert result.removed == []
        assert result.reordered == []
        assert result.metadata_changes == {}


class TestDiffVersionsAdded:
    def test_question_added_in_b(self):
        snap_a = _snap(question_ids=[1, 2])
        snap_b = _snap(question_ids=[1, 2, 3])  # q3 added

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert len(result.added) == 1
        assert result.added[0].question_id == 3
        assert result.added[0].change_type == "added"

    def test_multiple_questions_added(self):
        snap_a = _snap(question_ids=[1])
        snap_b = _snap(question_ids=[1, 2, 3, 4])

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert len(result.added) == 3
        added_ids = {item.question_id for item in result.added}
        assert added_ids == {2, 3, 4}


class TestDiffVersionsRemoved:
    def test_question_removed_in_b(self):
        snap_a = _snap(question_ids=[1, 2, 3])
        snap_b = _snap(question_ids=[1, 3])  # q2 removed

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert len(result.removed) == 1
        assert result.removed[0].question_id == 2
        assert result.removed[0].change_type == "removed"
        assert result.removed[0].from_position == 1  # was at position 1 (0-indexed)


class TestDiffVersionsReordered:
    def test_questions_reordered(self):
        snap_a = _snap(question_ids=[1, 2, 3])
        snap_b = _snap(question_ids=[3, 1, 2])  # shifted

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert result.added == []
        assert result.removed == []
        # All 3 are reordered
        reordered_ids = {r.question_id for r in result.reordered}
        assert reordered_ids == {1, 2, 3}

    def test_partial_reorder(self):
        snap_a = _snap(question_ids=[1, 2, 3, 4])
        snap_b = _snap(question_ids=[1, 3, 2, 4])  # q2 and q3 swapped

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        reordered_ids = {r.question_id for r in result.reordered}
        assert 2 in reordered_ids
        assert 3 in reordered_ids
        assert 1 not in reordered_ids
        assert 4 not in reordered_ids


class TestDiffVersionsMetadata:
    def test_title_change_detected(self):
        snap_a = _snap(title="Old Title", question_ids=[1])
        snap_b = _snap(title="New Title", question_ids=[1])

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert "title" in result.metadata_changes
        assert result.metadata_changes["title"]["from"] == "Old Title"
        assert result.metadata_changes["title"]["to"] == "New Title"

    def test_marks_change_detected(self):
        snap_a = _snap(total_marks=30, question_ids=[1])
        snap_b = _snap(total_marks=45, question_ids=[1])

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert "total_marks" in result.metadata_changes

    def test_no_metadata_change_when_identical(self):
        snap = _snap(title="Same", total_marks=30, question_ids=[1])
        ver_a = _make_version(1, snap)
        ver_b = _make_version(2, snap)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        assert result.metadata_changes == {}


class TestDiffVersionsMissing:
    def test_missing_version_a_returns_none(self):
        ver_b = _make_version(2, _snap())

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 9999, 2)

        assert result is None

    def test_missing_version_b_returns_none(self):
        ver_a = _make_version(1, _snap())

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 9999)

        assert result is None


class TestDiffVersionsMultipleSections:
    def test_questions_across_sections(self):
        """Diff works correctly when questions span multiple sections."""
        snap_a = _snap(
            sections_override=[
                {
                    "section_id": 1, "title": "Sec A", "order_index": 0, "marks": 10,
                    "questions": [{"question_id": 1, "order_index": 0}, {"question_id": 2, "order_index": 1}],
                },
                {
                    "section_id": 2, "title": "Sec B", "order_index": 1, "marks": 10,
                    "questions": [{"question_id": 3, "order_index": 0}],
                },
            ]
        )
        snap_b = _snap(
            sections_override=[
                {
                    "section_id": 1, "title": "Sec A", "order_index": 0, "marks": 10,
                    "questions": [{"question_id": 1, "order_index": 0}, {"question_id": 4, "order_index": 1}],
                },
                {
                    "section_id": 2, "title": "Sec B", "order_index": 1, "marks": 10,
                    "questions": [{"question_id": 3, "order_index": 0}],
                },
            ]
        )

        ver_a = _make_version(1, snap_a)
        ver_b = _make_version(2, snap_b)

        with patch("app.services.paper_builder.version_service.get_version") as mock_get:
            mock_get.side_effect = lambda db, vid: {1: ver_a, 2: ver_b}.get(vid)
            db = MagicMock()
            result = diff_versions(db, 1, 2)

        added_ids = {a.question_id for a in result.added}
        removed_ids = {r.question_id for r in result.removed}
        assert 4 in added_ids
        assert 2 in removed_ids
