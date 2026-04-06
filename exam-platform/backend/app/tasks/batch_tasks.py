"""
app/tasks/batch_tasks.py — Celery tasks for batch paper generation.

Tasks:
  run_batch_variants(paper_build_id, num_variants, randomise_scope, seed, created_by)
      Mode A: generate N randomised-order variants of a paper.

  run_batch_different_papers(num_papers, marks_per_paper, board, subject, topic,
                              qualification_level, created_by)
      Mode B: generate N distinct papers from the question pool.

Both tasks update the in-memory task store so the API can poll for status.
In production, the Celery result backend (Redis) stores task results.

Timeout: 5 minutes per batch job (NFR-009: 5 variants in < 60 s is the target).
"""

from __future__ import annotations

import logging
from typing import Optional

from celery import Task

from app.database import SessionLocal
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


class _BatchBaseTask(Task):
    """Base task class with database session management."""

    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        logger.error("Batch task %s failed: %s", task_id, exc)
        from app.services.paper_builder.batch_generator import _TASK_STORE
        if task_id in _TASK_STORE:
            _TASK_STORE[task_id]["status"] = "failed"
            _TASK_STORE[task_id]["error"] = str(exc)


@celery_app.task(
    bind=True,
    base=_BatchBaseTask,
    name="app.tasks.batch_tasks.run_batch_variants",
    time_limit=300,   # 5 minutes hard limit
    soft_time_limit=240,  # 4 minutes soft limit (raises SoftTimeLimitExceeded)
    max_retries=0,    # Batch jobs do not retry automatically
)
def run_batch_variants(
    self: Task,
    paper_build_id: int,
    num_variants: int,
    randomise_scope: str,
    seed: Optional[int],
    created_by: Optional[int],
    task_store_key: Optional[str] = None,
) -> dict:
    """Celery task: generate N randomised-order variants of a paper.

    Args:
        paper_build_id:  ID of the original PaperBuild to variant-ify.
        num_variants:    Number of variants to create (max 10).
        randomise_scope: "within_sections" or "across_paper".
        seed:            Optional random seed.
        created_by:      User ID for ownership of generated papers.
        task_store_key:  If provided, update _TASK_STORE under this key.

    Returns:
        dict with paper_ids of created variants.
    """
    from app.services.paper_builder.batch_generator import (
        _run_variant_generation_sync,
        _TASK_STORE,
    )

    key = task_store_key or self.request.id

    db = SessionLocal()
    try:
        if key in _TASK_STORE:
            _TASK_STORE[key]["status"] = "running"

        papers = _run_variant_generation_sync(
            db=db,
            paper_build_id=paper_build_id,
            num_variants=num_variants,
            randomise_scope=randomise_scope,
            seed=seed,
            created_by=created_by,
        )
        paper_ids = [p.id for p in papers]

        if key in _TASK_STORE:
            _TASK_STORE[key].update({
                "status": "complete",
                "progress": 100,
                "papers_generated": len(papers),
                "paper_ids": paper_ids,
            })

        logger.info(
            "run_batch_variants completed: paper_build_id=%d variants=%d created=%d",
            paper_build_id, num_variants, len(papers),
        )
        return {"paper_ids": paper_ids, "count": len(papers)}

    except Exception as exc:
        logger.error("run_batch_variants task failed: %s", exc, exc_info=True)
        if key in _TASK_STORE:
            _TASK_STORE[key].update({
                "status": "failed",
                "error": str(exc),
            })
        raise
    finally:
        db.close()


@celery_app.task(
    bind=True,
    base=_BatchBaseTask,
    name="app.tasks.batch_tasks.run_batch_different_papers",
    time_limit=300,
    soft_time_limit=240,
    max_retries=0,
)
def run_batch_different_papers(
    self: Task,
    num_papers: int,
    marks_per_paper: int,
    board: Optional[str],
    subject: Optional[str],
    topic: Optional[str],
    qualification_level: Optional[str],
    created_by: Optional[int],
    task_store_key: Optional[str] = None,
) -> dict:
    """Celery task: generate N distinct papers from the question pool.

    Args:
        num_papers:         Number of distinct papers to generate (max 5).
        marks_per_paper:    Target total marks per paper.
        board:              Optional filter by exam board.
        subject:            Optional filter by subject.
        topic:              Optional filter by topic.
        qualification_level: Optional filter by qualification level.
        created_by:         User ID for ownership.
        task_store_key:     If provided, update _TASK_STORE under this key.

    Returns:
        dict with paper_ids of created papers.
    """
    from app.services.paper_builder.batch_generator import (
        _run_different_papers_sync,
        _TASK_STORE,
    )

    key = task_store_key or self.request.id

    db = SessionLocal()
    try:
        if key in _TASK_STORE:
            _TASK_STORE[key]["status"] = "running"

        papers = _run_different_papers_sync(
            db=db,
            num_papers=num_papers,
            marks_per_paper=marks_per_paper,
            board=board,
            subject=subject,
            topic=topic,
            qualification_level=qualification_level,
            created_by=created_by,
        )
        paper_ids = [p.id for p in papers]

        if key in _TASK_STORE:
            _TASK_STORE[key].update({
                "status": "complete",
                "progress": 100,
                "papers_generated": len(papers),
                "paper_ids": paper_ids,
            })

        logger.info(
            "run_batch_different_papers completed: num_papers=%d created=%d",
            num_papers, len(papers),
        )
        return {"paper_ids": paper_ids, "count": len(papers)}

    except Exception as exc:
        logger.error("run_batch_different_papers task failed: %s", exc, exc_info=True)
        if key in _TASK_STORE:
            _TASK_STORE[key].update({
                "status": "failed",
                "error": str(exc),
            })
        raise
    finally:
        db.close()
