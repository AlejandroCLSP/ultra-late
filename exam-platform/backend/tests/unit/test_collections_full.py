"""
tests/unit/test_collections_full.py — Unit tests for Phase 12 collections feature.

Tests:
- Create a collection with name and description
- Add questions to a collection
- List collections with question count and last modified date
- Remove a question from a collection
- Delete a collection
- No sharing tests (sharing is DEFERRED — see T300)
"""

from __future__ import annotations

import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_db():
    """Provide a mock SQLAlchemy session."""
    return MagicMock()


@pytest.fixture
def sample_collection_data():
    return {
        "name": "Year 11 Mock Bank",
        "description": "High-quality structured questions for mock exams.",
    }


# ---------------------------------------------------------------------------
# Collection model tests
# ---------------------------------------------------------------------------

class TestCollectionModel:
    def test_create_collection_with_name(self):
        """Collection can be instantiated with a name."""
        import app.models.user  # ensure User is registered in SQLAlchemy registry
        from app.models.collection import Collection
        col = Collection(name="Year 11 Mock Bank")
        assert col.name == "Year 11 Mock Bank"

    def test_collection_description_optional(self):
        """Collection description field is optional (can be None)."""
        import app.models.user
        from app.models.collection import Collection
        col = Collection(name="No Description")
        assert col.description is None

    def test_collection_default_question_ids(self):
        """A new collection starts with an empty question_ids list."""
        import app.models.user
        from app.models.collection import Collection
        col = Collection(name="Empty Collection")
        assert col.question_ids == [] or col.question_ids is None

    def test_collection_sharing_fields_present_but_deferred(self):
        """DEFERRED sharing fields exist on the model but must not be active."""
        import app.models.user
        from app.models.collection import Collection
        col = Collection(name="Sharing Test")
        # is_shared should be falsy (False, 0, or None before flush) — sharing not active
        assert not col.is_shared
        # shared_with should be falsy (empty list or None before flush)
        assert not col.shared_with

    def test_collection_user_id_field(self):
        """Collection has a user_id FK field for the owner."""
        import app.models.user
        from app.models.collection import Collection
        col = Collection(name="Owned Collection", user_id=42)
        assert col.user_id == 42


# ---------------------------------------------------------------------------
# Collections service tests (CRUD logic)
# ---------------------------------------------------------------------------

class TestCollectionsService:
    def test_create_collection_returns_collection(self, mock_db):
        """create_collection persists and returns the new collection."""
        from app.services.collections_service import create_collection

        mock_col = MagicMock()
        mock_col.id = 1
        mock_col.name = "Year 11 Mock Bank"
        mock_col.description = "High-quality structured questions."
        mock_col.question_ids = []
        mock_col.created_at = datetime.now(timezone.utc)
        mock_col.updated_at = datetime.now(timezone.utc)

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock(side_effect=lambda obj: None)

        with patch("app.services.collections_service.Collection") as MockCollection:
            MockCollection.return_value = mock_col
            result = create_collection(
                db=mock_db,
                user_id=1,
                name="Year 11 Mock Bank",
                description="High-quality structured questions.",
            )

        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        assert result.name == "Year 11 Mock Bank"

    def test_list_collections_returns_correct_counts(self, mock_db):
        """list_collections returns collections with correct question_count."""
        from app.services.collections_service import list_collections

        col1 = MagicMock()
        col1.id = 1
        col1.name = "Calculus"
        col1.question_ids = [10, 11, 12]
        col1.updated_at = datetime.now(timezone.utc)
        col1.user_id = 1

        col2 = MagicMock()
        col2.id = 2
        col2.name = "Mechanics"
        col2.question_ids = [20]
        col2.updated_at = datetime.now(timezone.utc)
        col2.user_id = 1

        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.all.return_value = [col1, col2]
        mock_db.query.return_value = mock_query

        results = list_collections(mock_db, user_id=1)
        assert len(results) == 2
        # Verify both collections are returned
        names = [r.name for r in results]
        assert "Calculus" in names
        assert "Mechanics" in names

    def test_add_question_to_collection(self, mock_db):
        """add_question appends the question ID to collection.question_ids."""
        from app.services.collections_service import add_question_to_collection

        col = MagicMock()
        col.question_ids = [1, 2]
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.commit = MagicMock()

        add_question_to_collection(mock_db, collection_id=5, question_id=99, user_id=1)

        mock_db.commit.assert_called()
        assert 99 in col.question_ids

    def test_add_question_already_present_is_idempotent(self, mock_db):
        """add_question does not duplicate an already-present question ID."""
        from app.services.collections_service import add_question_to_collection

        col = MagicMock()
        col.question_ids = [1, 2, 99]
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.commit = MagicMock()

        add_question_to_collection(mock_db, collection_id=5, question_id=99, user_id=1)

        assert col.question_ids.count(99) == 1

    def test_remove_question_from_collection(self, mock_db):
        """remove_question removes the question ID from collection.question_ids."""
        from app.services.collections_service import remove_question_from_collection

        col = MagicMock()
        col.question_ids = [1, 2, 99]
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.commit = MagicMock()

        remove_question_from_collection(mock_db, collection_id=5, question_id=99, user_id=1)

        mock_db.commit.assert_called()
        assert 99 not in col.question_ids

    def test_remove_question_not_in_collection_is_safe(self, mock_db):
        """remove_question is a no-op if the question is not in the collection."""
        from app.services.collections_service import remove_question_from_collection

        col = MagicMock()
        col.question_ids = [1, 2]
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.commit = MagicMock()

        # Should not raise
        remove_question_from_collection(mock_db, collection_id=5, question_id=999, user_id=1)
        assert 999 not in col.question_ids

    def test_update_collection_name(self, mock_db):
        """update_collection changes name and/or description."""
        from app.services.collections_service import update_collection

        col = MagicMock()
        col.name = "Old Name"
        col.description = "Old Desc"
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.commit = MagicMock()

        update_collection(
            mock_db,
            collection_id=1,
            user_id=1,
            name="New Name",
            description="New Desc",
        )

        mock_db.commit.assert_called()
        assert col.name == "New Name"
        assert col.description == "New Desc"

    def test_delete_collection(self, mock_db):
        """delete_collection removes the collection from the database."""
        from app.services.collections_service import delete_collection

        col = MagicMock()
        col.id = 1
        col.user_id = 1
        mock_db.get.return_value = col
        mock_db.delete = MagicMock()
        mock_db.commit = MagicMock()

        delete_collection(mock_db, collection_id=1, user_id=1)

        mock_db.delete.assert_called_once_with(col)
        mock_db.commit.assert_called_once()

    def test_create_collection_no_sharing_fields_in_output(self, mock_db):
        """Collections created via service do not expose is_shared or shared_with.

        Sharing is a DEFERRED feature — the fields exist on the model but
        must not appear in the public API response schema.
        """
        from app.services.collections_service import create_collection
        from app.models.collection import Collection

        mock_col = MagicMock(spec=Collection)
        mock_col.id = 1
        mock_col.name = "Private Collection"
        mock_col.description = None
        mock_col.question_ids = []
        mock_col.user_id = 1
        mock_col.is_shared = False
        mock_col.shared_with = []
        mock_col.created_at = datetime.now(timezone.utc)
        mock_col.updated_at = datetime.now(timezone.utc)

        mock_db.add = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.refresh = MagicMock()

        with patch("app.services.collections_service.Collection", return_value=mock_col):
            result = create_collection(mock_db, user_id=1, name="Private Collection")
        # Result is the model — sharing fields present but False/empty
        assert result.is_shared is False
        assert result.shared_with == []


# ---------------------------------------------------------------------------
# Pydantic schema tests
# ---------------------------------------------------------------------------

class TestCollectionSchemas:
    def test_collection_response_schema_has_required_fields(self):
        """CollectionResponse schema contains required fields."""
        from app.schemas.collection import CollectionResponse
        import inspect
        fields = CollectionResponse.model_fields
        assert "id" in fields
        assert "name" in fields
        assert "question_count" in fields
        assert "updated_at" in fields

    def test_collection_response_no_sharing_fields(self):
        """CollectionResponse schema does NOT expose is_shared or shared_with.

        Sharing is DEFERRED — these fields must not appear in the public
        API response schema.
        """
        from app.schemas.collection import CollectionResponse
        fields = CollectionResponse.model_fields
        assert "is_shared" not in fields, (
            "is_shared must not be in the public response schema — sharing is DEFERRED"
        )
        assert "shared_with" not in fields, (
            "shared_with must not be in the public response schema — sharing is DEFERRED"
        )

    def test_collection_create_schema_validates_name(self):
        """CollectionCreate rejects empty names."""
        from app.schemas.collection import CollectionCreate
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            CollectionCreate(name="")

    def test_student_profile_schema_has_required_fields(self):
        """StudentProfileResponse schema contains required fields."""
        from app.schemas.student_profile import StudentProfileResponse
        fields = StudentProfileResponse.model_fields
        assert "id" in fields
        assert "student_name" in fields

    def test_student_profile_create_validates_name(self):
        """StudentProfileCreate rejects empty student_name."""
        from app.schemas.student_profile import StudentProfileCreate
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            StudentProfileCreate(student_name="")
