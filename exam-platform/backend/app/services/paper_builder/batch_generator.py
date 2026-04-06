"""
services/paper_builder/batch_generator.py — Batch paper generation.

Mode A — Randomised variants:
  generate_variants(db, paper_build_id, num_variants, randomise_scope, seed, created_by)
    -> task_id (str).  Generates N copies with randomised question order within sections.
    Max N = 10.

Mode B — Distinct papers:
  generate_different_papers(db, num_papers, marks_per_paper, board, subject, ...)
    -> task_id (str).  Generates N distinct papers from the question pool.
    Max N = 5.

Both functions return a task_id immediately. The actual generation runs synchronously
in this implementation (Celery integration is in batch_tasks.py). The task_id is used
to look up the result via get_batch_task_status().

Output: each batch variant is a PaperBuild record named "Paper Title — Variant A/B/..."
        with questions in randomised order within each section.
"""

from __future__ import annotations

import logging
import random
import string
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.services.paper_builder import builder_service

logger = logging.getLogger(__name__)

# In-memory store for task statuses (production would use Redis/Celery result backend)
_TASK_STORE: dict[str, dict] = {}

# Maximum limits per architectural rules
_MAX_VARIANTS = 10
_MAX_DIFFERENT_PAPERS = 5

# Alphabetic labels for variants A–J
_VARIANT_LABELS = list(string.ascii_uppercase[:10])  # A, B, C, ... J


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class _InsufficientQuestionsWarning(Exception):
    """Raised when the question pool cannot supply enough questions."""


# ---------------------------------------------------------------------------
# Mode A helpers
# ---------------------------------------------------------------------------

def _randomise_section_questions(
    question_ids: list[int],
    seed: Optional[int] = None,
) -> list[int]:
    """Return question_ids in a randomised order.

    Args:
        question_ids: Ordered list of question IDs from the original section.
        seed:         Random seed for reproducibility. None for true randomness.

    Returns:
        New list with same IDs in (potentially) different order.
    """
    if not question_ids:
        return []
    if len(question_ids) == 1:
        return list(question_ids)

    rng = random.Random(seed)
    shuffled = list(question_ids)
    rng.shuffle(shuffled)
    return shuffled


def _create_variant_from_paper(
    paper: Any,
    variant_label: str,
    seed: Optional[int] = None,
) -> dict:
    """Build a variant dict from a paper, with randomised question order.

    Returns a dict (not a PaperBuild) with the new section/question layout
    so it can be used by the sync runner to create the actual DB records.
    """
    variant_title = f"{paper.title} — Variant {variant_label}"

    variant_sections = []
    for section in sorted(paper.sections, key=lambda s: s.order_index):
        original_ids = [pq.question_id for pq in sorted(section.questions, key=lambda q: q.order_index)]

        # Use a derived seed per section so sections don't all have the same order
        section_seed = None if seed is None else (seed + hash(section.title)) & 0xFFFFFF

        randomised_ids = _randomise_section_questions(original_ids, seed=section_seed)

        variant_sections.append({
            "title": section.title,
            "instructions": section.instructions,
            "question_type_descriptor": section.question_type_descriptor,
            "order_index": section.order_index,
            "marks": section.marks,
            "questions": [
                {
                    "question_id": qid,
                    "order_index": i,
                    "custom_marks": None,
                    "tier_assignment": None,
                    "answer_space_override": None,
                }
                for i, qid in enumerate(randomised_ids)
            ],
        })

    return {
        "title": variant_title,
        "subject": paper.subject,
        "board_attribution": paper.board_attribution,
        "qualification_level": paper.qualification_level,
        "tier": paper.tier,
        "tiered_mode": paper.tiered_mode,
        "total_marks": paper.total_marks,
        "duration_minutes": paper.duration_minutes,
        "instructions": paper.instructions,
        "watermark_text": paper.watermark_text,
        "cover_page_config": paper.cover_page_config,
        "reference_supplement_id": paper.reference_supplement_id,
        "created_by": paper.created_by,
        "sections": variant_sections,
    }


def _run_variant_generation_sync(
    db: Session,
    paper_build_id: int,
    num_variants: int,
    randomise_scope: str,
    seed: Optional[int],
    created_by: Optional[int],
) -> list[Any]:
    """Synchronously generate N variant PaperBuild records.

    Returns list of created PaperBuild records.
    """
    original_paper = builder_service.get_paper(db, paper_build_id)
    if original_paper is None:
        logger.error("Batch variant generation: paper %d not found", paper_build_id)
        return []

    created_papers: list[Any] = []
    for i in range(num_variants):
        label = _VARIANT_LABELS[i] if i < len(_VARIANT_LABELS) else str(i + 1)
        # Each variant gets a different seed derived from the base seed
        variant_seed = None if seed is None else seed + i

        variant_dict = _create_variant_from_paper(
            original_paper, variant_label=label, seed=variant_seed
        )

        # Create the PaperBuild
        new_paper = builder_service.create_paper(
            db,
            title=variant_dict["title"],
            subject=variant_dict["subject"],
            board_attribution=variant_dict["board_attribution"],
            qualification_level=variant_dict["qualification_level"],
            tier=variant_dict.get("tier"),
            tiered_mode=variant_dict.get("tiered_mode", False),
            duration_minutes=variant_dict.get("duration_minutes"),
            instructions=variant_dict.get("instructions"),
            watermark_text=variant_dict.get("watermark_text"),
            cover_page_config=variant_dict.get("cover_page_config"),
            reference_supplement_id=variant_dict.get("reference_supplement_id"),
            created_by=created_by,
        )

        # Recreate sections with randomised question order
        for sec_data in variant_dict["sections"]:
            new_section = builder_service.add_section(
                db,
                new_paper.id,
                title=sec_data["title"],
                instructions=sec_data.get("instructions"),
                question_type_descriptor=sec_data.get("question_type_descriptor"),
                order_index=sec_data["order_index"],
            )
            if new_section is None:
                continue

            for q_data in sec_data["questions"]:
                try:
                    builder_service.add_question(
                        db,
                        paper_id=new_paper.id,
                        section_id=new_section.id,
                        question_id=q_data["question_id"],
                        custom_marks=q_data.get("custom_marks"),
                        tier_assignment=q_data.get("tier_assignment"),
                        answer_space_override=q_data.get("answer_space_override"),
                        skip_group_check=True,  # don't apply group integrity in batch
                    )
                except Exception as exc:
                    logger.warning(
                        "Batch variant: could not add question %d to paper %d: %s",
                        q_data["question_id"], new_paper.id, exc,
                    )

        logger.info(
            "Created variant %s for original paper %d => new paper %d",
            label, paper_build_id, new_paper.id,
        )
        created_papers.append(new_paper)

    return created_papers


# ---------------------------------------------------------------------------
# Mode A public entry point
# ---------------------------------------------------------------------------

def generate_variants(
    db: Session,
    paper_build_id: int,
    num_variants: int,
    randomise_scope: str = "within_sections",
    seed: Optional[int] = None,
    created_by: Optional[int] = None,
) -> str:
    """Start batch variant generation (Mode A).

    Caps at _MAX_VARIANTS. Runs synchronously for now (Celery task in batch_tasks.py).

    Returns:
        task_id (str) for polling via get_batch_task_status().
    """
    num_variants = min(num_variants, _MAX_VARIANTS)
    task_id = str(uuid.uuid4())

    _TASK_STORE[task_id] = {
        "task_id": task_id,
        "status": "running",
        "progress": 0,
        "papers_generated": 0,
        "total_requested": num_variants,
        "paper_ids": [],
        "error": None,
    }

    try:
        papers = _run_variant_generation_sync(
            db=db,
            paper_build_id=paper_build_id,
            num_variants=num_variants,
            randomise_scope=randomise_scope,
            seed=seed,
            created_by=created_by,
        )
        paper_ids = [p.id for p in papers]
        _TASK_STORE[task_id].update({
            "status": "complete",
            "progress": 100,
            "papers_generated": len(papers),
            "paper_ids": paper_ids,
        })
    except Exception as exc:
        logger.error("Batch variant generation task %s failed: %s", task_id, exc)
        _TASK_STORE[task_id].update({
            "status": "failed",
            "error": str(exc),
        })

    return task_id


# ---------------------------------------------------------------------------
# Mode B helpers
# ---------------------------------------------------------------------------

def _query_question_pool(
    db: Session,
    board: Optional[str] = None,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    qualification_level: Optional[str] = None,
) -> list[Any]:
    """Query the question bank for questions matching the filter criteria."""
    from app.models.question import Question  # avoid circular import

    stmt = select(Question)
    if board:
        stmt = stmt.where(Question.exam_board == board)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    if topic:
        stmt = stmt.where(Question.topic_tag == topic)
    if qualification_level:
        stmt = stmt.where(Question.qualification_level == qualification_level)

    try:
        return list(db.execute(stmt).scalars().all())
    except Exception as exc:
        logger.warning("_query_question_pool: query failed: %s", exc)
        return []


def _select_questions_for_paper(
    pool: list[Any],
    marks_target: int,
    used_question_ids: set[int],
) -> list[Any]:
    """Greedily select questions from pool to reach marks_target.

    Questions in used_question_ids are excluded. The used set is updated
    in-place with the selected IDs.

    Args:
        pool:             All available questions (unfiltered).
        marks_target:     Target total marks for this paper.
        used_question_ids: Question IDs already used in previous papers.

    Returns:
        List of Question ORM objects selected for this paper.

    Raises:
        _InsufficientQuestionsWarning: when pool is exhausted before reaching target.
    """
    available = [q for q in pool if q.id not in used_question_ids]
    if not available:
        raise _InsufficientQuestionsWarning(
            f"No questions available after excluding {len(used_question_ids)} used IDs."
        )

    # Shuffle for variety
    random.shuffle(available)

    selected: list[Any] = []
    total = 0
    for q in available:
        marks = q.marks or 0
        if total < marks_target:
            selected.append(q)
            total += marks
            used_question_ids.add(q.id)

    if total < marks_target:
        raise _InsufficientQuestionsWarning(
            f"Pool exhausted: reached {total} marks, needed {marks_target}. "
            f"Selected {len(selected)} questions from {len(available)} available."
        )

    return selected


def _run_different_papers_sync(
    db: Session,
    num_papers: int,
    marks_per_paper: int,
    board: Optional[str],
    subject: Optional[str],
    topic: Optional[str],
    qualification_level: Optional[str],
    created_by: Optional[int],
) -> list[Any]:
    """Synchronously generate N distinct PaperBuild records from the question pool.

    Returns list of created PaperBuild records (may be fewer than num_papers
    if the pool is insufficient, with a warning logged).
    """
    pool = _query_question_pool(db, board=board, subject=subject, topic=topic,
                                qualification_level=qualification_level)

    created_papers: list[Any] = []
    used_question_ids: set[int] = set()

    for i in range(num_papers):
        paper_num = i + 1
        title = f"Generated Paper {paper_num}"

        try:
            selected_questions = _select_questions_for_paper(
                pool=pool,
                marks_target=marks_per_paper,
                used_question_ids=used_question_ids,
            )
        except _InsufficientQuestionsWarning as w:
            logger.warning(
                "Mode B batch: paper %d/%d — insufficient questions: %s",
                paper_num, num_papers, w,
            )
            break

        actual_marks = sum(q.marks or 0 for q in selected_questions)

        # Create the PaperBuild
        new_paper = builder_service.create_paper(
            db,
            title=title,
            subject=subject,
            board_attribution=board,
            qualification_level=qualification_level,
            created_by=created_by,
        )

        # Add a single section with all questions
        new_section = builder_service.add_section(
            db,
            new_paper.id,
            title="Section A",
            order_index=0,
        )
        if new_section is None:
            logger.warning("Mode B batch: could not add section to paper %d", new_paper.id)
            continue

        for order, q in enumerate(selected_questions):
            try:
                builder_service.add_question(
                    db,
                    paper_id=new_paper.id,
                    section_id=new_section.id,
                    question_id=q.id,
                    skip_group_check=True,
                )
            except Exception as exc:
                logger.warning(
                    "Mode B batch: could not add question %d to paper %d: %s",
                    q.id, new_paper.id, exc,
                )

        logger.info(
            "Mode B: created paper %d/%d — paper_id=%d questions=%d marks=%d",
            paper_num, num_papers, new_paper.id, len(selected_questions), actual_marks,
        )
        created_papers.append(new_paper)

    return created_papers


# ---------------------------------------------------------------------------
# Mode B public entry point
# ---------------------------------------------------------------------------

def generate_different_papers(
    db: Session,
    num_papers: int,
    marks_per_paper: int,
    board: Optional[str] = None,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    qualification_level: Optional[str] = None,
    created_by: Optional[int] = None,
) -> str:
    """Start batch distinct-paper generation (Mode B).

    Caps at _MAX_DIFFERENT_PAPERS. Runs synchronously.

    Returns:
        task_id (str) for polling.
    """
    num_papers = min(num_papers, _MAX_DIFFERENT_PAPERS)
    task_id = str(uuid.uuid4())

    _TASK_STORE[task_id] = {
        "task_id": task_id,
        "status": "running",
        "progress": 0,
        "papers_generated": 0,
        "total_requested": num_papers,
        "paper_ids": [],
        "error": None,
    }

    try:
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
        _TASK_STORE[task_id].update({
            "status": "complete",
            "progress": 100,
            "papers_generated": len(papers),
            "paper_ids": paper_ids,
        })
    except Exception as exc:
        logger.error("Mode B batch task %s failed: %s", task_id, exc)
        _TASK_STORE[task_id].update({
            "status": "failed",
            "error": str(exc),
        })

    return task_id


# ---------------------------------------------------------------------------
# Task status lookup
# ---------------------------------------------------------------------------

def get_batch_task_status(task_id: str) -> Optional[dict]:
    """Return the status dict for a batch task, or None if not found."""
    return _TASK_STORE.get(task_id)
