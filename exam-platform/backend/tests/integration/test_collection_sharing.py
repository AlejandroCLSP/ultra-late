"""
tests/integration/test_collection_sharing.py — Placeholder for collection sharing tests.

DEFERRED FEATURE: Collection sharing is intentionally not implemented in Phase 12.

The Collection model has ``is_shared`` and ``shared_with`` fields reserved for
this future feature. When sharing is later enabled, this file becomes the
entry point for the sharing integration tests.

See tasks.md T300 for the deferred sharing task.
See app/api/collections.py for the # DEFERRED: sharing comment in the API router.
"""

import pytest


@pytest.mark.skip(reason="Collection sharing is a DEFERRED feature — not implemented in Phase 12")
def test_share_collection_with_another_user():
    """
    DEFERRED: When sharing is implemented, a collection owner should be able
    to share a collection with another user by user ID or email.

    This test is a stub only — no sharing implementation exists yet.
    The Collection model has is_shared (bool) and shared_with (list[int]) fields
    that will be used by the future sharing implementation.
    """
    pass


@pytest.mark.skip(reason="Collection sharing is a DEFERRED feature — not implemented in Phase 12")
def test_shared_collection_visible_to_recipient():
    """
    DEFERRED: When sharing is implemented, the recipient user should be able
    to view (read-only) a shared collection.

    No sharing API endpoints exist in Phase 12.
    """
    pass


@pytest.mark.skip(reason="Collection sharing is a DEFERRED feature — not implemented in Phase 12")
def test_collection_sharing_does_not_allow_edit_by_recipient():
    """
    DEFERRED: When sharing is implemented, recipients should have read-only
    access — they cannot rename, delete, or modify the collection.
    """
    pass
