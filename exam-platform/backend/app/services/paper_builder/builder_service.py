"""
services/paper_builder/builder_service.py — Paper builder business logic.

Provides all operations for building and managing custom exam papers:
  create_paper         — create a new PaperBuild
  add_section          — add a PaperSection to a paper
  remove_section       — remove a PaperSection (cascades to questions)
  reorder_sections     — reorder sections by providing an ordered list of IDs
  update_section       — update section metadata
  add_question         — add a question to a section (with group integrity check)
  remove_question      — remove a PaperQuestion (with group integrity warning)
  reorder_questions    — reorder questions within a section
  update_paper_metadata — update title, subject, duration, etc.
  get_paper            — retrieve full paper with sections and questions
  list_user_papers     — list all papers owned by a user
  delete_paper         — delete a draft paper
  compute_total_marks  — recompute total marks from PaperQuestion records
  auto_number_questions — return questions in order with sequential numbering
  save_version         — save a PaperVersion snapshot
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import PaperStatus
from app.models.paper_build import PaperBuild, PaperQuestion, PaperSection, PaperVersion
from app.models.question import Question
from app.models.question_group import QuestionGroup

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Paper CRUD
# ---------------------------------------------------------------------------

def create_paper(
    db: Session,
    title: str,
    subject: Optional[str] = None,
    board_attribution: Optional[str] = None,
    qualification_level: Optional[str] = None,
    tier: Optional[str] = None,
    tiered_mode: bool = False,
    date: Optional[str] = None,
    duration_minutes: Optional[int] = None,
    instructions: Optional[str] = None,
    watermark_text: Optional[str] = None,
    cover_page_config: Optional[dict] = None,
    reference_supplement_id: Optional[int] = None,
    created_by: Optional[int] = None,
) -> PaperBuild:
    """Create a new PaperBuild with Draft status."""
    paper = PaperBuild(
        title=title,
        subject=subject,
        board_attribution=board_attribution,
        qualification_level=qualification_level,
        tier=tier,
        tiered_mode=tiered_mode,
        date=date,
        duration_minutes=duration_minutes,
        instructions=instructions,
        total_marks=0,
        status=PaperStatus.DRAFT.value,
        watermark_text=watermark_text,
        cover_page_config=cover_page_config,
        reference_supplement_id=reference_supplement_id,
        created_by=created_by,
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)
    logger.info("Created PaperBuild id=%d title=%r", paper.id, paper.title)
    return paper


def get_paper(db: Session, paper_id: int) -> Optional[PaperBuild]:
    """Return a PaperBuild with sections and questions eagerly loaded."""
    stmt = (
        select(PaperBuild)
        .where(PaperBuild.id == paper_id)
        .options(
            selectinload(PaperBuild.sections).selectinload(PaperSection.questions)
        )
    )
    result = db.execute(stmt).scalar_one_or_none()
    return result


def list_user_papers(db: Session, user_id: int) -> list[PaperBuild]:
    """Return all papers owned by the given user, ordered by updated_at desc."""
    stmt = (
        select(PaperBuild)
        .where(PaperBuild.created_by == user_id)
        .order_by(PaperBuild.updated_at.desc())
    )
    return list(db.execute(stmt).scalars().all())


def update_paper_metadata(
    db: Session,
    paper_id: int,
    **kwargs: Any,
) -> Optional[PaperBuild]:
    """Update PaperBuild metadata fields. Returns updated paper or None."""
    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        return None
    allowed_fields = {
        "title", "subject", "board_attribution", "qualification_level",
        "tier", "tiered_mode", "date", "duration_minutes", "instructions",
        "watermark_text", "cover_page_config", "status",
    }
    for key, value in kwargs.items():
        if key in allowed_fields:
            setattr(paper, key, value)
    db.commit()
    db.refresh(paper)
    return paper


def delete_paper(db: Session, paper_id: int) -> bool:
    """Delete a PaperBuild and its related sections/questions. Returns True if deleted."""
    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        return False
    db.delete(paper)
    db.commit()
    return True


def update_paper_status(
    db: Session,
    paper_id: int,
    new_status: str,
    watermark_override: Optional[str] = None,
) -> Optional[PaperBuild]:
    """Update the lifecycle status of a PaperBuild and apply watermark rules.

    Phase 9 status lifecycle:
      Draft  → paper is being edited; auto-applies DRAFT watermark unless
               an explicit watermark_override is supplied.
      Final  → paper is locked for export; auto-removes the DRAFT watermark
               unless watermark_override provides a different text.
      Archived → hidden from default views; watermark unchanged.

    A PaperVersion snapshot is automatically saved on every status transition.

    Parameters
    ----------
    db:
        SQLAlchemy session.
    paper_id:
        ID of the PaperBuild to update.
    new_status:
        "Draft", "Final", or "Archived".
    watermark_override:
        When provided, sets watermark_text explicitly regardless of status rules.
        Pass an empty string "" to explicitly clear the watermark.

    Returns
    -------
    Optional[PaperBuild]
        Updated paper, or None if not found.
    """
    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        return None

    old_status = paper.status
    paper.status = new_status

    # Apply watermark rules
    if watermark_override is not None:
        # Explicit override: empty string clears watermark
        paper.watermark_text = watermark_override or None
    else:
        if new_status == PaperStatus.DRAFT.value:
            # Auto-apply DRAFT watermark unless one is already set
            if not paper.watermark_text:
                paper.watermark_text = "DRAFT"
        elif new_status == PaperStatus.FINAL.value:
            # Remove DRAFT watermark on transition to Final
            if paper.watermark_text and paper.watermark_text.upper() == "DRAFT":
                paper.watermark_text = None

    db.commit()
    db.refresh(paper)

    # Auto-save version snapshot on status transition
    if old_status != new_status:
        try:
            save_version(
                db,
                paper_id,
                version_label=f"Status changed: {old_status} → {new_status}",
            )
        except Exception as exc:  # pragma: no cover
            logger.warning(
                "Could not save version snapshot on status change paper_id=%d: %s",
                paper_id, exc,
            )

    logger.info(
        "Paper status updated: id=%d %s → %s watermark=%r",
        paper_id, old_status, new_status, paper.watermark_text,
    )
    return paper


# ---------------------------------------------------------------------------
# Section Management
# ---------------------------------------------------------------------------

def add_section(
    db: Session,
    paper_id: int,
    title: str = "Section A",
    instructions: Optional[str] = None,
    question_type_descriptor: Optional[str] = None,
    order_index: Optional[int] = None,
) -> Optional[PaperSection]:
    """Add a new section to a paper. Returns None if paper not found."""
    paper = db.get(PaperBuild, paper_id)
    if paper is None:
        return None

    # Auto-assign order_index if not provided
    if order_index is None:
        existing = db.execute(
            select(PaperSection).where(PaperSection.paper_build_id == paper_id)
        ).scalars().all()
        order_index = len(existing)

    section = PaperSection(
        paper_build_id=paper_id,
        title=title,
        instructions=instructions,
        question_type_descriptor=question_type_descriptor,
        order_index=order_index,
        marks=0,
    )
    db.add(section)
    db.commit()
    db.refresh(section)
    return section


def update_section(
    db: Session,
    paper_id: int,
    section_id: int,
    **kwargs: Any,
) -> Optional[PaperSection]:
    """Update a PaperSection's metadata."""
    section = db.execute(
        select(PaperSection).where(
            PaperSection.id == section_id,
            PaperSection.paper_build_id == paper_id,
        )
    ).scalar_one_or_none()
    if section is None:
        return None
    allowed = {"title", "instructions", "question_type_descriptor", "order_index"}
    for key, value in kwargs.items():
        if key in allowed:
            setattr(section, key, value)
    db.commit()
    db.refresh(section)
    return section


def remove_section(db: Session, paper_id: int, section_id: int) -> bool:
    """Remove a section (and cascade-delete its questions). Returns True if deleted."""
    section = db.execute(
        select(PaperSection).where(
            PaperSection.id == section_id,
            PaperSection.paper_build_id == paper_id,
        )
    ).scalar_one_or_none()
    if section is None:
        return False
    db.delete(section)
    db.commit()
    _recompute_paper_marks(db, paper_id)
    return True


def reorder_sections(db: Session, paper_id: int, ordered_ids: list[int]) -> bool:
    """Reorder sections by providing an ordered list of section IDs."""
    sections = db.execute(
        select(PaperSection).where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()
    section_map = {s.id: s for s in sections}
    for idx, sid in enumerate(ordered_ids):
        if sid in section_map:
            section_map[sid].order_index = idx
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Question Management
# ---------------------------------------------------------------------------

def add_question(
    db: Session,
    paper_id: int,
    section_id: int,
    question_id: int,
    order_index: Optional[int] = None,
    answer_space_override: Optional[dict] = None,
    tier_assignment: Optional[str] = None,
    custom_marks: Optional[int] = None,
    skip_group_check: bool = False,
) -> list[PaperQuestion]:
    """Add a question to a section, automatically adding all multi-part siblings.

    Returns a list of PaperQuestion records created (one per question added;
    multi-part groups may add more than one).
    """
    # Verify section belongs to paper
    section = db.execute(
        select(PaperSection).where(
            PaperSection.id == section_id,
            PaperSection.paper_build_id == paper_id,
        )
    ).scalar_one_or_none()
    if section is None:
        raise ValueError(f"Section {section_id} not found in paper {paper_id}")

    # Determine question IDs to add (group integrity)
    existing_on_paper = _get_existing_question_ids(db, paper_id)
    question_ids_to_add = []
    if not skip_group_check:
        group_ids = _get_group_sibling_ids(db, question_id)
        if group_ids:
            # Add all group siblings not already on the paper
            # Use group ordering (sorted by question_id for determinism)
            for gid in sorted(group_ids):
                if gid not in existing_on_paper:
                    question_ids_to_add.append(gid)
        else:
            # Standalone question — add only if not already on paper
            if question_id not in existing_on_paper:
                question_ids_to_add = [question_id]
    else:
        if question_id not in existing_on_paper:
            question_ids_to_add = [question_id]

    # If everything is already on the paper, return the existing PaperQuestion
    if not question_ids_to_add:
        existing_pqs = db.execute(
            select(PaperQuestion)
            .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
            .where(PaperSection.paper_build_id == paper_id)
            .where(PaperQuestion.question_id == question_id)
        ).scalars().all()
        return existing_pqs if existing_pqs else []

    # Determine starting order_index
    if order_index is None:
        existing_count = db.execute(
            select(PaperQuestion).where(PaperQuestion.paper_section_id == section_id)
        ).scalars().all()
        order_index = len(existing_count)

    created = []
    for idx_offset, qid in enumerate(question_ids_to_add):
        pq = PaperQuestion(
            paper_section_id=section_id,
            question_id=qid,
            order_index=order_index + idx_offset,
            answer_space_override=answer_space_override,
            tier_assignment=tier_assignment,
            custom_marks=custom_marks,
        )
        db.add(pq)
        created.append(pq)

    db.commit()
    for pq in created:
        db.refresh(pq)

    _recompute_paper_marks(db, paper_id)
    _recompute_section_marks(db, section_id)
    return created


def remove_question(
    db: Session,
    paper_id: int,
    section_id: int,
    paper_question_id: int,
    remove_group: bool = True,
) -> bool:
    """Remove a PaperQuestion from a section.

    If the question is part of a multi-part group and remove_group=True,
    all sibling PaperQuestions in the same paper are also removed.
    """
    pq = db.execute(
        select(PaperQuestion).where(
            PaperQuestion.id == paper_question_id,
            PaperQuestion.paper_section_id == section_id,
        )
    ).scalar_one_or_none()
    if pq is None:
        return False

    question_id = pq.question_id
    ids_to_remove = [pq.id]

    if remove_group:
        sibling_ids = _get_group_sibling_ids(db, question_id)
        if sibling_ids:
            # Find all PaperQuestions on this paper with sibling question IDs
            all_pqs = db.execute(
                select(PaperQuestion)
                .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
                .where(PaperSection.paper_build_id == paper_id)
                .where(PaperQuestion.question_id.in_(sibling_ids))
            ).scalars().all()
            for sibling_pq in all_pqs:
                if sibling_pq.id not in ids_to_remove:
                    ids_to_remove.append(sibling_pq.id)

    for pq_id in ids_to_remove:
        record = db.get(PaperQuestion, pq_id)
        if record:
            db.delete(record)

    db.commit()
    _recompute_paper_marks(db, paper_id)
    _recompute_section_marks(db, section_id)
    return True


def reorder_questions(
    db: Session,
    section_id: int,
    ordered_ids: list[int],
) -> bool:
    """Reorder PaperQuestions within a section by providing an ordered list of IDs."""
    questions = db.execute(
        select(PaperQuestion).where(PaperQuestion.paper_section_id == section_id)
    ).scalars().all()
    pq_map = {pq.id: pq for pq in questions}
    for idx, pq_id in enumerate(ordered_ids):
        if pq_id in pq_map:
            pq_map[pq_id].order_index = idx
    db.commit()
    return True


# ---------------------------------------------------------------------------
# Marks Computation
# ---------------------------------------------------------------------------

def compute_total_marks(db: Session, paper_id: int) -> int:
    """Recompute total marks for a paper from its PaperQuestion records."""
    total = _recompute_paper_marks(db, paper_id)
    return total


def _recompute_paper_marks(db: Session, paper_id: int) -> int:
    """Internal helper: recompute and persist total_marks on the PaperBuild."""
    # Get all PaperQuestions in this paper via their sections
    pqs = db.execute(
        select(PaperQuestion)
        .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
        .where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()

    total = 0
    for pq in pqs:
        if pq.custom_marks is not None:
            total += pq.custom_marks
        else:
            question = db.get(Question, pq.question_id)
            if question and question.marks:
                total += question.marks

    paper = db.get(PaperBuild, paper_id)
    if paper:
        paper.total_marks = total
        db.commit()

    return total


def _recompute_section_marks(db: Session, section_id: int) -> int:
    """Internal helper: recompute and persist marks on a PaperSection."""
    pqs = db.execute(
        select(PaperQuestion).where(PaperQuestion.paper_section_id == section_id)
    ).scalars().all()

    total = 0
    for pq in pqs:
        if pq.custom_marks is not None:
            total += pq.custom_marks
        else:
            question = db.get(Question, pq.question_id)
            if question and question.marks:
                total += question.marks

    section = db.get(PaperSection, section_id)
    if section:
        section.marks = total
        db.commit()

    return total


# ---------------------------------------------------------------------------
# Auto Question Numbering
# ---------------------------------------------------------------------------

def auto_number_questions(db: Session, paper_id: int) -> list[dict]:
    """Return all questions in order with sequential numbering (1, 2, 3...).

    Returns a list of dicts: [{pq_id, question_id, display_number, section_title}].
    Question numbering is sequential across all sections.
    """
    sections = db.execute(
        select(PaperSection)
        .where(PaperSection.paper_build_id == paper_id)
        .order_by(PaperSection.order_index)
        .options(selectinload(PaperSection.questions))
    ).scalars().all()

    result = []
    counter = 1
    for section in sections:
        ordered_qs = sorted(section.questions, key=lambda pq: pq.order_index)
        for pq in ordered_qs:
            result.append({
                "pq_id": pq.id,
                "question_id": pq.question_id,
                "display_number": counter,
                "section_id": section.id,
                "section_title": section.title,
            })
            counter += 1

    return result


# ---------------------------------------------------------------------------
# Version Snapshots
# ---------------------------------------------------------------------------

def save_version(
    db: Session,
    paper_id: int,
    version_label: Optional[str] = None,
    created_by: Optional[int] = None,
) -> Optional[PaperVersion]:
    """Save a snapshot of the current paper state as a PaperVersion."""
    paper = get_paper(db, paper_id)
    if paper is None:
        return None

    # Build the snapshot dict
    snapshot = _build_snapshot(paper)

    # Determine next version number
    existing_versions = db.execute(
        select(PaperVersion)
        .where(PaperVersion.paper_build_id == paper_id)
        .order_by(PaperVersion.version_number.desc())
    ).scalars().all()
    next_number = (existing_versions[0].version_number + 1) if existing_versions else 1

    version = PaperVersion(
        paper_build_id=paper_id,
        version_number=next_number,
        version_label=version_label,
        snapshot=snapshot,
        created_by=created_by,
    )
    db.add(version)
    db.commit()
    db.refresh(version)

    # Update current_version_id on the paper
    paper.current_version_id = version.id
    db.commit()

    logger.info(
        "Saved version %d for paper %d label=%r", next_number, paper_id, version_label
    )
    return version


def _build_snapshot(paper: PaperBuild) -> dict:
    """Build a JSON-serialisable snapshot of the current paper state."""
    sections_data = []
    for section in sorted(paper.sections, key=lambda s: s.order_index):
        questions_data = []
        for pq in sorted(section.questions, key=lambda q: q.order_index):
            questions_data.append({
                "pq_id": pq.id,
                "question_id": pq.question_id,
                "order_index": pq.order_index,
                "custom_marks": pq.custom_marks,
                "tier_assignment": pq.tier_assignment,
                "answer_space_override": pq.answer_space_override,
            })
        sections_data.append({
            "section_id": section.id,
            "title": section.title,
            "instructions": section.instructions,
            "order_index": section.order_index,
            "marks": section.marks,
            "questions": questions_data,
        })

    return {
        "paper_id": paper.id,
        "title": paper.title,
        "subject": paper.subject,
        "board_attribution": paper.board_attribution,
        "qualification_level": paper.qualification_level,
        "total_marks": paper.total_marks,
        "duration_minutes": paper.duration_minutes,
        "instructions": paper.instructions,
        "sections": sections_data,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_group_sibling_ids(db: Session, question_id: int) -> list[int]:
    """Return all question IDs in the same QuestionGroup as question_id.

    Returns an empty list if the question is not part of any group.
    Includes question_id itself in the returned list if a group is found.
    """
    question = db.get(Question, question_id)
    if question is None or question.question_group_id is None:
        return []

    group = db.get(QuestionGroup, question.question_group_id)
    if group is None:
        return []

    # Get all questions in this group
    siblings = db.execute(
        select(Question).where(Question.question_group_id == group.id)
    ).scalars().all()

    return [q.id for q in siblings]


def _get_existing_question_ids(db: Session, paper_id: int) -> set[int]:
    """Return the set of question IDs already on the paper."""
    pqs = db.execute(
        select(PaperQuestion)
        .join(PaperSection, PaperQuestion.paper_section_id == PaperSection.id)
        .where(PaperSection.paper_build_id == paper_id)
    ).scalars().all()
    return {pq.question_id for pq in pqs}


# ---------------------------------------------------------------------------
# Time estimation  (Phase 10)
# ---------------------------------------------------------------------------

def estimate_duration(total_marks: int) -> int:
    """Return the auto-estimated duration in minutes.

    Rule: 1 minute per mark (UK exam norm).
    """
    return total_marks


def check_duration_override(
    total_marks: int,
    override_minutes: Optional[int],
) -> dict:
    """Check whether a user-supplied duration override is reasonable.

    Returns a dict with keys:
      warn (bool)       — True when the deviation exceeds 20%
      deviation (float) — fractional deviation (only present when warn=True)
      auto_estimate (int)
    """
    auto_estimate = estimate_duration(total_marks)

    if override_minutes is None:
        return {"warn": False, "auto_estimate": auto_estimate}

    if auto_estimate == 0:
        # Cannot compare percentages against a zero estimate
        return {"warn": False, "auto_estimate": auto_estimate}

    deviation = abs(override_minutes - auto_estimate) / auto_estimate
    if deviation > 0.20:
        return {
            "warn": True,
            "deviation": round(deviation, 4),
            "auto_estimate": auto_estimate,
        }
    return {"warn": False, "auto_estimate": auto_estimate}
