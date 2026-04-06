"""
tests/integration/test_batch_performance.py — Performance tests for batch generation.

NFR-009: Generate 5 batch variants from a paper with 30 questions in < 60 seconds.

These tests exercise the full synchronous variant generation path without Celery.
They use an in-memory SQLite database seeded with 30 questions.
"""

from __future__ import annotations

import time
from typing import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base
# Import ALL models so SQLAlchemy foreign key references resolve before create_all
import app.models.crawl_log  # noqa: F401
import app.models.examiner_insight  # noqa: F401
import app.models.question_group  # noqa: F401
import app.models.reference_document  # noqa: F401
import app.models.specification  # noqa: F401
import app.models.user  # noqa: F401
import app.models.collection  # noqa: F401
import app.models.export_record  # noqa: F401
import app.models.resource  # noqa: F401 (must be before question)
import app.models.question  # noqa: F401
from app.models.paper_build import PaperBuild, PaperQuestion, PaperSection, PaperVersion
from app.models.question import Question
from app.models.resource import Resource


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def perf_db() -> Generator[Session, None, None]:
    """Create an in-memory SQLite DB with all required tables."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)
    db = TestSession()

    yield db

    db.close()


def _seed_paper_with_questions(db: Session, num_questions: int = 30) -> PaperBuild:
    """Create a PaperBuild with num_questions questions in one section."""
    # Create a stub Resource to satisfy source_resource_id FK
    resource = Resource(
        exam_board="AQA",
        document_type="PastPaper",
        source_url="https://example.com/perf_test.pdf",
        availability_status="Available",
        extraction_status="Completed",
    )
    db.add(resource)
    db.flush()

    # Create question rows
    questions = []
    for i in range(1, num_questions + 1):
        q = Question(
            source_resource_id=resource.id,
            question_stem=f"Question {i}: What is {i} + {i}?",
            marks=2,
            has_mark_scheme=True,
            mark_scheme_status="Paired",
            extraction_confidence=0.9,
        )
        db.add(q)
        questions.append(q)
    db.flush()

    # Create the paper
    paper = PaperBuild(
        title="Performance Test Paper",
        total_marks=num_questions * 2,
        status="Draft",
    )
    db.add(paper)
    db.flush()

    # Create one section
    section = PaperSection(
        paper_build_id=paper.id,
        title="Section A",
        order_index=0,
        marks=num_questions * 2,
    )
    db.add(section)
    db.flush()

    # Add all questions
    for i, q in enumerate(questions):
        pq = PaperQuestion(
            paper_section_id=section.id,
            question_id=q.id,
            order_index=i,
        )
        db.add(pq)

    db.commit()
    return paper


# ---------------------------------------------------------------------------
# Performance tests
# ---------------------------------------------------------------------------

class TestBatchVariantPerformance:
    def test_5_variants_within_60_seconds(self, perf_db):
        """NFR-009: Generate 5 randomised variants from a 30-question paper in < 60 s."""
        from app.services.paper_builder.batch_generator import _run_variant_generation_sync

        paper = _seed_paper_with_questions(perf_db, num_questions=30)

        start = time.perf_counter()
        results = _run_variant_generation_sync(
            db=perf_db,
            paper_build_id=paper.id,
            num_variants=5,
            randomise_scope="within_sections",
            seed=42,
            created_by=None,
        )
        elapsed = time.perf_counter() - start

        assert len(results) == 5, f"Expected 5 variants, got {len(results)}"
        assert elapsed < 60, (
            f"Batch generation took {elapsed:.2f}s — exceeds 60 s NFR-009 limit"
        )

    def test_5_variants_correct_question_count(self, perf_db):
        """Each variant should have the same question count as the original."""
        from app.services.paper_builder.batch_generator import _run_variant_generation_sync
        from sqlalchemy import select

        paper = _seed_paper_with_questions(perf_db, num_questions=30)

        results = _run_variant_generation_sync(
            db=perf_db,
            paper_build_id=paper.id,
            num_variants=3,
            randomise_scope="within_sections",
            seed=10,
            created_by=None,
        )

        for variant in results:
            # Count questions in this variant
            pqs = perf_db.execute(
                select(PaperQuestion)
                .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
                .where(PaperSection.paper_build_id == variant.id)
            ).scalars().all()
            assert len(pqs) == 30, (
                f"Variant {variant.id} has {len(pqs)} questions, expected 30"
            )

    def test_variants_have_different_question_orders(self, perf_db):
        """Randomised variants should have different question orders (with high probability)."""
        from app.services.paper_builder.batch_generator import _run_variant_generation_sync
        from sqlalchemy import select

        paper = _seed_paper_with_questions(perf_db, num_questions=20)

        results = _run_variant_generation_sync(
            db=perf_db,
            paper_build_id=paper.id,
            num_variants=3,
            randomise_scope="within_sections",
            seed=None,  # true randomness
            created_by=None,
        )

        # Collect question orders per variant
        orders = []
        for variant in results:
            pqs = perf_db.execute(
                select(PaperQuestion)
                .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
                .where(PaperSection.paper_build_id == variant.id)
                .order_by(PaperQuestion.order_index)
            ).scalars().all()
            orders.append(tuple(pq.question_id for pq in pqs))

        # At least 2 of the 3 variants should differ
        unique_orders = len(set(orders))
        assert unique_orders >= 2, (
            f"All {len(orders)} variants have the same question order — randomisation may not be working"
        )

    def test_generate_variants_api_returns_task_id_quickly(self, perf_db):
        """generate_variants() should return a task_id quickly (< 5 s overhead)."""
        from app.services.paper_builder.batch_generator import generate_variants

        paper = _seed_paper_with_questions(perf_db, num_questions=10)

        start = time.perf_counter()
        task_id = generate_variants(
            db=perf_db,
            paper_build_id=paper.id,
            num_variants=2,
            randomise_scope="within_sections",
            seed=1,
            created_by=None,
        )
        elapsed = time.perf_counter() - start

        assert task_id, "Expected non-empty task_id"
        # Sync execution; should finish well under 5 s for 2 variants of 10 questions
        assert elapsed < 5, f"generate_variants took {elapsed:.2f}s for a small paper"


class TestBatchDifferentPapersPerformance:
    def test_2_distinct_papers_within_30_seconds(self, perf_db):
        """Generate 2 distinct papers from a pool of 60 questions in < 30 s."""
        from app.services.paper_builder.batch_generator import _run_different_papers_sync

        # Seed a resource + 60 questions (Mode B draws from question pool)
        resource = Resource(
            exam_board="AQA",
            document_type="PastPaper",
            source_url="https://example.com/pool_test.pdf",
            availability_status="Available",
            extraction_status="Completed",
        )
        perf_db.add(resource)
        perf_db.flush()

        for i in range(1, 61):
            q = Question(
                source_resource_id=resource.id,
                question_stem=f"Pool Q{i}: Solve for x when x = {i}.",
                marks=5,
                has_mark_scheme=True,
                mark_scheme_status="Paired",
                extraction_confidence=0.9,
            )
            perf_db.add(q)
        perf_db.commit()

        from unittest.mock import patch
        questions_in_db = perf_db.execute(
            __import__("sqlalchemy", fromlist=["select"]).select(Question)
        ).scalars().all()

        start = time.perf_counter()
        with patch(
            "app.services.paper_builder.batch_generator._query_question_pool",
            return_value=questions_in_db,
        ):
            results = _run_different_papers_sync(
                db=perf_db,
                num_papers=2,
                marks_per_paper=30,
                board=None, subject=None, topic=None,
                qualification_level=None, created_by=None,
            )
        elapsed = time.perf_counter() - start

        assert len(results) == 2, f"Expected 2 papers, got {len(results)}"
        assert elapsed < 30, f"Mode B generation took {elapsed:.2f}s — exceeded 30 s"
