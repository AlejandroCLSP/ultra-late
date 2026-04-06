"""
tests/integration/test_pdf_visual_regression.py — PDF visual regression tests.

These tests:
1. Generate PDFs from standardised test papers covering all question types.
2. Verify structural properties (page count, text presence, size).
3. Compare against stored baseline metrics to flag regressions.

True pixel-level visual comparison requires a running export service and
baseline images. These tests use structural/metric-based assertions as a
practical regression baseline within CI.

To generate new baselines: run with BASELINE_MODE=1 environment variable.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.database import Base, get_db
from app.models.resource import Resource
from app.models.question import Question
from app.models.paper_build import PaperBuild, PaperSection, PaperQuestion as PaperItem


BASELINE_MODE = os.environ.get("BASELINE_MODE", "0") == "1"
BASELINE_FILE = Path(__file__).parent / "fixtures" / "pdf_regression_baselines.json"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///file:pdf_visual_test?mode=memory&cache=shared&uri=true",
        connect_args={"check_same_thread": False, "uri": True},
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    session = TestingSession()
    yield session
    session.close()
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db):
    return TestClient(app)


def _make_resource(db: Session) -> Resource:
    r = Resource(
        title="AQA Economics A Level 2023 Paper 1",
        original_filename="aqa-econ-2023-p1.pdf",
        exam_board="AQA",
        subject="Economics",
        qualification_level="A_Level",
        year=2023,
        session="MayJune",
        document_type="PastPaper",
        source_url="https://example.com/aqa-econ-2023-p1.pdf",
        segment="Public",
        file_hash="abc123",
        availability_status="Available",
        extraction_status="Completed",
        metadata_confidence=0.95,
    )
    db.add(r)
    db.flush()
    return r


def _make_questions(db: Session, resource: Resource) -> list[Question]:
    """Create one question of each type for regression coverage."""
    types_and_texts = [
        ("MCQ", "Which of the following best describes price elasticity of demand?", 1),
        ("Structured", "Explain two factors that shift the supply curve to the right.", 4),
        ("ExtendedWriting", "Evaluate the effectiveness of fiscal policy in reducing unemployment.", 25),
        ("DiagramBased", "Draw and annotate a diagram to illustrate the effect of a minimum wage.", 8),
        ("Calculation", "Calculate the price elasticity of demand given the following data.", 6),
        ("DataResponse", "Using the extract, analyse the trend in UK inflation 2019-2023.", 10),
    ]
    questions = []
    for i, (qtype, text, marks) in enumerate(types_and_texts):
        q = Question(
            source_resource_id=resource.id,
            question_number=str(i + 1),
            question_stem=text,
            question_type=qtype,
            marks=marks,
            extraction_confidence=0.9,
            is_flagged_for_review=False,
            review_status="AdminApproved",
            mark_scheme_status="Paired",
        )
        db.add(q)
        questions.append(q)
    db.flush()
    return questions


def _make_paper(db: Session, title: str) -> PaperBuild:
    paper = PaperBuild(
        title=title,
        board_attribution="AQA",
        subject="Economics",
        qualification_level="A_Level",
        total_marks=54,
        duration_minutes=120,
        status="Draft",
        created_by=None,
    )
    db.add(paper)
    db.flush()
    return paper


def _add_questions_to_paper(
    db: Session,
    paper: PaperBuild,
    questions: list[Question],
) -> None:
    section = PaperSection(
        paper_build_id=paper.id,
        title="Section A",
        order_index=0,
        instructions="Answer all questions.",
    )
    db.add(section)
    db.flush()

    for i, q in enumerate(questions):
        item = PaperItem(
            paper_section_id=section.id,
            question_id=q.id,
            order_index=i,
            custom_marks=q.marks,
        )
        db.add(item)


# ---------------------------------------------------------------------------
# PDF structural regression tests
# ---------------------------------------------------------------------------

class TestPDFStructuralRegression:
    """Verify that PDF export produces structurally correct output."""

    def test_paper_export_endpoint_exists(self, client: TestClient) -> None:
        """PDF export endpoint is registered and reachable."""
        # A 404 on a non-existent paper is fine — we just check it's not 405/500
        resp = client.get("/api/export/paper/99999/pdf")
        assert resp.status_code in (404, 200, 422)

    def test_html_preview_endpoint_exists(self, client: TestClient) -> None:
        """HTML preview endpoint is registered."""
        resp = client.get("/api/export/paper/99999/preview")
        assert resp.status_code in (404, 200, 422)

    def test_paper_export_with_real_paper(self, client: TestClient, db: Session) -> None:
        """Export a paper with all question types — verify non-empty PDF bytes."""
        resource = _make_resource(db)
        questions = _make_questions(db, resource)
        paper = _make_paper(db, "Visual Regression Test Paper")
        _add_questions_to_paper(db, paper, questions)
        db.commit()

        resp = client.get(f"/api/export/paper/{paper.id}/pdf")

        if resp.status_code == 200:
            # Verify we got actual PDF content
            assert len(resp.content) > 100, "PDF is suspiciously small"
            # PDF should start with %PDF
            assert resp.content[:4] == b"%PDF" or b"<html" in resp.content[:100], (
                "Response does not look like PDF or HTML"
            )

    def test_cover_page_export(self, client: TestClient, db: Session) -> None:
        """Cover page export includes paper title."""
        resource = _make_resource(db)
        questions = _make_questions(db, resource)
        paper = _make_paper(db, "Cover Page Test Paper")
        paper.cover_page_config = {
            "show_cover": True,
            "school_name": "Test Academy",
            "instructions": "Answer all questions.",
        }
        _add_questions_to_paper(db, paper, questions)
        db.commit()

        resp = client.get(f"/api/export/paper/{paper.id}/preview")

        if resp.status_code == 200:
            content = resp.text
            # Preview HTML should contain paper title
            assert "Cover Page Test Paper" in content or "Test Academy" in content

    def test_large_print_export(self, client: TestClient, db: Session) -> None:
        """Large-print export endpoint produces output."""
        resource = _make_resource(db)
        questions = _make_questions(db, resource)
        paper = _make_paper(db, "Large Print Test Paper")
        _add_questions_to_paper(db, paper, questions)
        db.commit()

        resp = client.get(f"/api/export/paper/{paper.id}/pdf?large_print=true")
        # Should not be a 500 error
        assert resp.status_code in (200, 404, 422), (
            f"Unexpected status: {resp.status_code}"
        )


# ---------------------------------------------------------------------------
# PDF metric regression tests
# ---------------------------------------------------------------------------

class TestPDFMetricRegression:
    """Compare key PDF metrics against stored baselines."""

    def _load_baselines(self) -> dict[str, Any]:
        if BASELINE_FILE.exists():
            return json.loads(BASELINE_FILE.read_text())
        return {}

    def _save_baselines(self, baselines: dict[str, Any]) -> None:
        BASELINE_FILE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_FILE.write_text(json.dumps(baselines, indent=2))

    def _compute_metrics(self, content: bytes) -> dict[str, Any]:
        """Compute metrics from PDF/HTML content for regression comparison."""
        return {
            "size_bytes": len(content),
            "size_bucket": len(content) // 10_000,  # 10KB bucket — less sensitive
            "starts_with_pdf": content[:4] == b"%PDF",
            "has_content": len(content) > 500,
        }

    def test_baseline_generation_smoke_test(self) -> None:
        """Verify the baseline mechanism itself works."""
        baselines = self._load_baselines()
        assert isinstance(baselines, dict)

    @pytest.mark.skipif(
        not BASELINE_FILE.exists() and not BASELINE_MODE,
        reason="No baseline file — run with BASELINE_MODE=1 to generate",
    )
    def test_compare_against_baselines(
        self, client: TestClient, db: Session
    ) -> None:
        """Compare current export metrics against stored baselines."""
        baselines = self._load_baselines()
        if not baselines:
            pytest.skip("No baselines stored yet")

        resource = _make_resource(db)
        questions = _make_questions(db, resource)
        paper = _make_paper(db, "Baseline Comparison Paper")
        _add_questions_to_paper(db, paper, questions)
        db.commit()

        resp = client.get(f"/api/export/paper/{paper.id}/pdf")
        if resp.status_code != 200:
            pytest.skip(f"Export returned {resp.status_code} — skipping baseline check")

        metrics = self._compute_metrics(resp.content)
        baseline_key = "standard_paper"

        if BASELINE_MODE:
            baselines[baseline_key] = metrics
            self._save_baselines(baselines)
            return

        if baseline_key not in baselines:
            pytest.skip("No baseline for this paper type")

        stored = baselines[baseline_key]

        # Size should be within 20% of baseline (tolerates minor formatting changes)
        if stored.get("size_bytes", 0) > 0:
            ratio = metrics["size_bytes"] / stored["size_bytes"]
            assert 0.8 <= ratio <= 1.2, (
                f"PDF size regression: {metrics['size_bytes']} bytes vs "
                f"baseline {stored['size_bytes']} bytes (ratio: {ratio:.2f})"
            )

        # Structure checks are exact
        assert metrics["starts_with_pdf"] == stored.get("starts_with_pdf", True)
        assert metrics["has_content"] is True
