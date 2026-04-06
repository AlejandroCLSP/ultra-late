"""
tests/unit/test_version_service.py — Unit tests for the version history service.

Tests:
  - create_version creates a PaperVersion with correct snapshot
  - auto-save trigger label reflects trigger type
  - explicit save creates named version
  - export trigger creates version
  - mark-as-final trigger creates version
  - list_versions returns reverse-chronological order
  - get_version returns correct record
  - restore_version snapshots current state first, then applies the restored version
"""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch, call
import pytest

from app.services.paper_builder.version_service import (
    create_version,
    get_version,
    list_versions,
    restore_version,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_version(
    *,
    vid: int = 1,
    paper_id: int = 10,
    number: int = 1,
    label: str | None = "v1",
    trigger: str | None = "manual",
    snapshot: dict | None = None,
) -> MagicMock:
    v = MagicMock()
    v.id = vid
    v.paper_build_id = paper_id
    v.version_number = number
    v.version_label = label
    v.trigger = trigger
    v.snapshot = snapshot or {"paper_id": paper_id, "title": "Test Paper", "sections": []}
    v.created_at = datetime.now(timezone.utc)
    return v


def _make_db_with_versions(versions: list) -> MagicMock:
    db = MagicMock()
    return db


# ---------------------------------------------------------------------------
# create_version
# ---------------------------------------------------------------------------

class TestCreateVersion:
    def test_create_manual_version(self):
        """create_version with trigger='manual' calls save_version correctly."""
        with patch(
            "app.services.paper_builder.version_service._save_version_record"
        ) as mock_save:
            mock_version = _make_version(vid=1, label="First draft", trigger="manual")
            mock_save.return_value = mock_version

            db = MagicMock()
            result = create_version(db, paper_build_id=10, label="First draft", trigger="manual")

            mock_save.assert_called_once_with(
                db, paper_build_id=10, label="First draft", trigger="manual", created_by=None
            )
            assert result.version_label == "First draft"

    def test_create_auto_save_version(self):
        """Auto-save trigger creates version with auto label."""
        with patch(
            "app.services.paper_builder.version_service._save_version_record"
        ) as mock_save:
            mock_version = _make_version(vid=2, label="Auto-save", trigger="auto")
            mock_save.return_value = mock_version

            db = MagicMock()
            result = create_version(db, paper_build_id=10, label="Auto-save", trigger="auto")

            assert result.trigger == "auto"

    def test_create_export_version(self):
        """Export trigger creates version."""
        with patch(
            "app.services.paper_builder.version_service._save_version_record"
        ) as mock_save:
            mock_version = _make_version(vid=3, label="Exported", trigger="export")
            mock_save.return_value = mock_version

            db = MagicMock()
            result = create_version(db, paper_build_id=10, label="Exported", trigger="export")
            assert result.trigger == "export"

    def test_create_final_version(self):
        """Mark-as-final trigger creates version."""
        with patch(
            "app.services.paper_builder.version_service._save_version_record"
        ) as mock_save:
            mock_version = _make_version(vid=4, label="Marked Final", trigger="final")
            mock_save.return_value = mock_version

            db = MagicMock()
            result = create_version(db, paper_build_id=10, label="Marked Final", trigger="final")
            assert result.trigger == "final"


# ---------------------------------------------------------------------------
# list_versions
# ---------------------------------------------------------------------------

class TestListVersions:
    def test_list_returns_reverse_chronological(self):
        """list_versions should return versions newest-first."""
        v1 = _make_version(vid=1, number=1)
        v2 = _make_version(vid=2, number=2)
        v3 = _make_version(vid=3, number=3)

        with patch(
            "app.services.paper_builder.version_service._query_versions",
            return_value=[v3, v2, v1],
        ):
            db = MagicMock()
            result = list_versions(db, paper_build_id=10)

        assert result[0].version_number == 3
        assert result[1].version_number == 2
        assert result[2].version_number == 1

    def test_list_empty_paper(self):
        """Returns empty list when no versions exist."""
        with patch(
            "app.services.paper_builder.version_service._query_versions",
            return_value=[],
        ):
            db = MagicMock()
            result = list_versions(db, paper_build_id=99)
        assert result == []


# ---------------------------------------------------------------------------
# get_version
# ---------------------------------------------------------------------------

class TestGetVersion:
    def test_get_existing_version(self):
        mock_v = _make_version(vid=5, number=2)
        db = MagicMock()
        db.get.return_value = mock_v

        result = get_version(db, version_id=5)
        assert result.id == 5

    def test_get_nonexistent_version_returns_none(self):
        db = MagicMock()
        db.get.return_value = None

        result = get_version(db, version_id=9999)
        assert result is None


# ---------------------------------------------------------------------------
# restore_version
# ---------------------------------------------------------------------------

class TestRestoreVersion:
    def test_restore_saves_current_state_first(self):
        """Restoring a version should first snapshot the current paper state."""
        mock_saved_current = _make_version(vid=10, label="Before restore", trigger="restore_checkpoint")

        with patch(
            "app.services.paper_builder.version_service._save_version_record",
            return_value=mock_saved_current,
        ) as mock_save, patch(
            "app.services.paper_builder.version_service._apply_snapshot"
        ) as mock_apply, patch(
            "app.services.paper_builder.version_service.get_version",
            return_value=_make_version(vid=3, number=1, snapshot={"paper_id": 10, "sections": []}),
        ):
            db = MagicMock()
            result = restore_version(db, paper_build_id=10, version_id=3)

        # Should have saved current state first
        mock_save.assert_called_once()
        call_kwargs = mock_save.call_args
        assert "restore_checkpoint" in str(call_kwargs) or "restore" in str(call_kwargs)

        # Should have applied the snapshot
        mock_apply.assert_called_once()

    def test_restore_applies_snapshot(self):
        """After saving checkpoint, the old snapshot should be applied."""
        old_snapshot = {
            "paper_id": 10,
            "title": "Original paper",
            "sections": [
                {"section_id": 1, "title": "Section A", "questions": [
                    {"question_id": 42, "order_index": 0}
                ]}
            ],
        }
        mock_old_version = _make_version(vid=3, snapshot=old_snapshot)
        mock_checkpoint = _make_version(vid=10, trigger="restore_checkpoint")

        with patch(
            "app.services.paper_builder.version_service._save_version_record",
            return_value=mock_checkpoint,
        ), patch(
            "app.services.paper_builder.version_service._apply_snapshot"
        ) as mock_apply, patch(
            "app.services.paper_builder.version_service.get_version",
            return_value=mock_old_version,
        ):
            db = MagicMock()
            restore_version(db, paper_build_id=10, version_id=3)

        mock_apply.assert_called_once_with(db, 10, old_snapshot)

    def test_restore_returns_none_for_missing_version(self):
        """Returns None when the version to restore does not exist."""
        with patch(
            "app.services.paper_builder.version_service.get_version",
            return_value=None,
        ):
            db = MagicMock()
            result = restore_version(db, paper_build_id=10, version_id=9999)

        assert result is None
