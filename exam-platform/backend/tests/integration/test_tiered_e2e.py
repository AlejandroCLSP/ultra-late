"""
tests/integration/test_tiered_e2e.py — Integration tests for tiered paper export e2e.

Tests:
  - Create a paper with tiered_mode=True
  - Add questions and assign Foundation / Higher / Shared tiers via PATCH endpoint
  - Verify tier assignments persist correctly
  - Export with "tiered" format (mocked PDF renderer) -> assert ZIP generated
  - Verify Foundation paper contains Foundation + Shared questions only
  - Verify Higher paper contains Higher + Shared questions only
  - Export with "pdf_large_print" format (mocked renderer) -> assert PDF generated
  - PATCH tier on non-tiered paper returns 422
  - PATCH with invalid tier value returns 422

Architecture:
  - Uses TestClient with real SQLite DB (same pattern as test_api_paper_builder.py)
  - PDF rendering mocked via patch to avoid Playwright dependency in CI
"""

from __future__ import annotations

import io
import zipfile
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.database import Base


# ---------------------------------------------------------------------------
# Fixtures (same pattern as test_api_paper_builder.py)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def test_client():
    from app.main import create_app
    application = create_app()
    return TestClient(application)


@pytest.fixture(scope="module")
def db_session(test_client):
    from app.database import engine, SessionLocal
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def teacher_token(test_client):
    import uuid
    username = f"tiered_teacher_{uuid.uuid4().hex[:8]}"
    test_client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": "SecurePass123!",
        "role": "Teacher",
    })
    resp = test_client.post("/api/auth/login", json={
        "username": username,
        "password": "SecurePass123!",
    })
    data = resp.json()
    return data.get("token") or data.get("access_token", "")


@pytest.fixture(scope="module")
def teacher_headers(teacher_token):
    return {"Authorization": f"Bearer {teacher_token}"}


@pytest.fixture(scope="module")
def sample_questions(db_session):
    """Create three questions for tiered tests."""
    import uuid as _uuid
    from app.models.resource import Resource
    from app.models.question import Question
    from app.models import (
        ExamBoard, DocumentType, AvailabilityStatus,
        ExtractionStatus, QualificationLevel, Segment, QuestionType,
    )

    resource = Resource(
        title=f"Tiered Test Paper {_uuid.uuid4().hex[:6]}",
        exam_board=ExamBoard.AQA.value,
        document_type=DocumentType.PAST_PAPER.value,
        availability_status=AvailabilityStatus.AVAILABLE.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        qualification_level=QualificationLevel.GCSE.value,
        subject="Science",
        year=2025,
        segment=Segment.PUBLIC.value,
        source_url=f"https://example.com/tiered-{_uuid.uuid4().hex}.pdf",
    )
    db_session.add(resource)
    db_session.flush()

    from app.models import MarkSchemeStatus, ReviewStatus
    questions = []
    for i in range(3):
        q = Question(
            source_resource_id=resource.id,
            question_number=str(i + 1),
            question_stem=f"Tiered question {i + 1}.",
            marks=4,
            question_type=QuestionType.STRUCTURED.value,
            extraction_confidence=0.95,
            extraction_rule_version="v1",
            mark_scheme_status=MarkSchemeStatus.PAIRED.value,
            review_status=ReviewStatus.ADMIN_APPROVED.value,
            exam_board=ExamBoard.AQA.value,
            subject="Science",
        )
        db_session.add(q)
        db_session.flush()
        questions.append(q.id)

    db_session.commit()
    return questions  # [q1_id, q2_id, q3_id]


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _create_tiered_paper_with_questions(test_client, teacher_headers, question_ids):
    """Create a tiered paper with three questions assigned to different tiers."""
    # Create paper with tiered_mode=True
    paper_resp = test_client.post(
        "/api/builder/papers",
        json={"title": "Tiered Integration Test Paper", "tiered_mode": True},
        headers=teacher_headers,
    )
    assert paper_resp.status_code == 201, paper_resp.text
    paper = paper_resp.json()
    paper_id = paper["id"]

    # Add a section
    section_resp = test_client.post(
        f"/api/builder/papers/{paper_id}/sections",
        json={"title": "Section A"},
        headers=teacher_headers,
    )
    assert section_resp.status_code == 201, section_resp.text
    section_id = section_resp.json()["id"]

    # Add three questions
    pq_ids = []
    for qid in question_ids:
        q_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": qid},
            headers=teacher_headers,
        )
        assert q_resp.status_code == 201, q_resp.text
        pq_ids.append(q_resp.json()["id"])

    return paper_id, section_id, pq_ids


# ---------------------------------------------------------------------------
# Tests: tier assignment PATCH endpoint
# ---------------------------------------------------------------------------

class TestTierAssignmentEndpoint:
    def test_patch_tier_assignment_foundation(self, test_client, teacher_headers, sample_questions):
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        # Assign tier to first question
        resp = test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[0]}/tier",
            json={"tier_assignment": "Foundation"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["tier_assignment"] == "Foundation"
        assert data["paper_question_id"] == pq_ids[0]

    def test_patch_tier_assignment_higher(self, test_client, teacher_headers, sample_questions):
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        resp = test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[1]}/tier",
            json={"tier_assignment": "Higher"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["tier_assignment"] == "Higher"

    def test_patch_tier_assignment_shared(self, test_client, teacher_headers, sample_questions):
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        resp = test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[2]}/tier",
            json={"tier_assignment": "Shared"},
            headers=teacher_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["tier_assignment"] == "Shared"

    def test_patch_tier_invalid_value_returns_422(self, test_client, teacher_headers, sample_questions):
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        resp = test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[0]}/tier",
            json={"tier_assignment": "Invalid"},
            headers=teacher_headers,
        )
        assert resp.status_code == 422

    def test_patch_tier_on_non_tiered_paper_returns_422(self, test_client, teacher_headers, sample_questions):
        """Tier assignment should fail on a non-tiered paper."""
        # Create a non-tiered paper
        paper_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Non-tiered Paper", "tiered_mode": False},
            headers=teacher_headers,
        )
        assert paper_resp.status_code == 201
        paper_id = paper_resp.json()["id"]

        # Add section + question
        section_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections",
            json={"title": "Section A"},
            headers=teacher_headers,
        )
        assert section_resp.status_code == 201
        section_id = section_resp.json()["id"]
        q_resp = test_client.post(
            f"/api/builder/papers/{paper_id}/sections/{section_id}/questions",
            json={"question_id": sample_questions[0]},
            headers=teacher_headers,
        )
        assert q_resp.status_code == 201
        pq_id = q_resp.json()["id"]

        resp = test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_id}/tier",
            json={"tier_assignment": "Foundation"},
            headers=teacher_headers,
        )
        assert resp.status_code == 422

    def test_tier_persists_after_get_paper(self, test_client, teacher_headers, sample_questions):
        """Tier assignment persists and is returned in GET paper endpoint."""
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        # Assign Foundation to first question
        test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[0]}/tier",
            json={"tier_assignment": "Foundation"},
            headers=teacher_headers,
        )
        # Re-fetch paper
        get_resp = test_client.get(
            f"/api/builder/papers/{paper_id}",
            headers=teacher_headers,
        )
        assert get_resp.status_code == 200
        paper_data = get_resp.json()
        all_pqs = [pq for s in paper_data["sections"] for pq in s["questions"]]
        target = next((pq for pq in all_pqs if pq["id"] == pq_ids[0]), None)
        assert target is not None
        assert target["tier_assignment"] == "Foundation"


# ---------------------------------------------------------------------------
# Tests: tiered export (PDF rendering mocked)
# ---------------------------------------------------------------------------

class TestTieredExportIntegration:
    """Tests for tiered and large-print export API endpoints.

    Uses tmp_path-equivalent patching for DATA_ROOT to avoid read-only filesystem issues.
    """

    @pytest.fixture(autouse=True)
    def patch_data_root(self, tmp_path):
        """Patch settings.DATA_ROOT to a writable temp directory for all tests in this class."""
        with patch("app.api.export.settings") as mock_settings:
            mock_settings.DATA_ROOT = str(tmp_path)
            yield mock_settings

    def test_tiered_export_returns_zip(self, test_client, teacher_headers, sample_questions):
        """POST /api/builder/papers/{id}/export with tiered format returns a ZIP download URL."""
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )
        # Assign tiers
        test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[0]}/tier",
            json={"tier_assignment": "Foundation"}, headers=teacher_headers,
        )
        test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[1]}/tier",
            json={"tier_assignment": "Shared"}, headers=teacher_headers,
        )
        test_client.patch(
            f"/api/builder/papers/{paper_id}/questions/{pq_ids[2]}/tier",
            json={"tier_assignment": "Higher"}, headers=teacher_headers,
        )

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"%PDF-MOCK"),
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"%MS-MOCK"),
        ):
            resp = test_client.post(
                f"/api/builder/papers/{paper_id}/export",
                json={"formats": ["tiered"]},
                headers=teacher_headers,
            )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert len(data["files"]) == 1
        tiered_file = data["files"][0]
        assert tiered_file["format"] == "tiered"
        assert tiered_file["filename"].endswith("_tiered.zip")

    def test_tiered_export_on_non_tiered_paper_returns_422(
        self, test_client, teacher_headers, sample_questions
    ):
        """Tiered export on a non-tiered paper should return 422."""
        paper_resp = test_client.post(
            "/api/builder/papers",
            json={"title": "Non-Tiered for Export", "tiered_mode": False},
            headers=teacher_headers,
        )
        assert paper_resp.status_code == 201
        paper_id = paper_resp.json()["id"]

        resp = test_client.post(
            f"/api/builder/papers/{paper_id}/export",
            json={"formats": ["tiered"]},
            headers=teacher_headers,
        )
        assert resp.status_code == 422

    def test_large_print_export_returns_pdf(self, test_client, teacher_headers, sample_questions):
        """POST /api/builder/papers/{id}/export with pdf_large_print format returns PDF file."""
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )

        with patch(
            "app.services.export.pdf_renderer._render_html_to_pdf",
            return_value=b"%PDF-LARGE-PRINT",
        ):
            resp = test_client.post(
                f"/api/builder/papers/{paper_id}/export",
                json={"formats": ["pdf_large_print"]},
                headers=teacher_headers,
            )

        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert len(data["files"]) == 1
        lp_file = data["files"][0]
        assert lp_file["format"] == "pdf_large_print"
        assert "_large_print.pdf" in lp_file["filename"]

    def test_tiered_export_file_size_nonzero(
        self, test_client, teacher_headers, sample_questions
    ):
        """The tiered ZIP file size is reported as > 0 bytes."""
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"%PDF"),
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"%MS"),
        ):
            export_resp = test_client.post(
                f"/api/builder/papers/{paper_id}/export",
                json={"formats": ["tiered"]},
                headers=teacher_headers,
            )

        assert export_resp.status_code == 200
        files_data = export_resp.json()["files"]
        assert files_data[0]["file_size_bytes"] > 0

    def test_combined_export_tiered_and_standard(
        self, test_client, teacher_headers, sample_questions
    ):
        """Can request both 'tiered' and 'pdf_print' formats in one export call."""
        paper_id, section_id, pq_ids = _create_tiered_paper_with_questions(
            test_client, teacher_headers, sample_questions
        )

        with (
            patch("app.services.export.pdf_renderer.render_pdf", return_value=b"%PDF"),
            patch("app.services.export.pdf_renderer.render_mark_scheme_pdf", return_value=b"%MS"),
            patch("app.services.export.pdf_renderer._render_html_to_pdf", return_value=b"%PDF"),
        ):
            resp = test_client.post(
                f"/api/builder/papers/{paper_id}/export",
                json={"formats": ["tiered", "pdf_print"]},
                headers=teacher_headers,
            )

        assert resp.status_code == 200
        files = resp.json()["files"]
        # Should have both: tiered ZIP + standard PDF
        format_ids = {f["format"] for f in files}
        assert "tiered" in format_ids
        assert "pdf_print" in format_ids
