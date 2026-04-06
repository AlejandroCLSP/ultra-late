"""
services/paper_builder/version_service.py — Version history for exam papers.

Every save of a PaperBuild creates a PaperVersion snapshot (full JSON of the
paper state).  This module manages snapshot creation, listing, retrieval,
diffing, and restore.

Functions:
  create_version(db, paper_build_id, label, trigger)
      -> PaperVersion with JSON snapshot of full PaperBuild state
  list_versions(db, paper_build_id)
      -> list of PaperVersion, reverse-chronological
  get_version(db, version_id)
      -> PaperVersion or None
  restore_version(db, paper_build_id, version_id)
      -> snapshot current state first, then apply restored version, return new PaperVersion
  diff_versions(db, version_id_a, version_id_b)
      -> VersionDiffResponse with added/removed/reordered questions

Triggers:
  "auto"               — auto-save (every 5 min idle or 10 changes)
  "manual"             — user pressed Save / Save As
  "export"             — PDF export triggered
  "final"              — paper marked as Final
  "restore_checkpoint" — snapshot taken just before a restore
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.paper_build import (
    PaperBuild,
    PaperQuestion,
    PaperSection,
    PaperVersion,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_snapshot(db: Session, paper_build_id: int) -> dict:
    """Build a JSON-serialisable snapshot of the current paper state.

    Reads directly from the DB to capture the live state.
    """
    from app.services.paper_builder.builder_service import get_paper  # avoid circular

    paper = get_paper(db, paper_build_id)
    if paper is None:
        return {}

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
            "question_type_descriptor": section.question_type_descriptor,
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
        "tier": paper.tier,
        "tiered_mode": paper.tiered_mode,
        "total_marks": paper.total_marks,
        "duration_minutes": paper.duration_minutes,
        "instructions": paper.instructions,
        "watermark_text": paper.watermark_text,
        "cover_page_config": paper.cover_page_config,
        "status": paper.status,
        "sections": sections_data,
    }


def _next_version_number(db: Session, paper_build_id: int) -> int:
    """Return the next sequential version number for this paper."""
    stmt = (
        select(PaperVersion)
        .where(PaperVersion.paper_build_id == paper_build_id)
        .order_by(PaperVersion.version_number.desc())
    )
    latest = db.execute(stmt).scalars().first()
    return (latest.version_number + 1) if latest else 1


def _save_version_record(
    db: Session,
    paper_build_id: int,
    label: Optional[str],
    trigger: Optional[str],
    created_by: Optional[int] = None,
) -> PaperVersion:
    """Low-level: build a snapshot and persist a PaperVersion row."""
    snapshot = _build_snapshot(db, paper_build_id)
    next_num = _next_version_number(db, paper_build_id)

    # Embed trigger in snapshot metadata for reference
    snapshot["_trigger"] = trigger

    version = PaperVersion(
        paper_build_id=paper_build_id,
        version_number=next_num,
        version_label=label,
        snapshot=snapshot,
        created_by=created_by,
    )
    db.add(version)
    db.commit()
    db.refresh(version)

    # Expose trigger as an attribute (not in the ORM model, stored in snapshot)
    version.trigger = trigger  # runtime-only attribute for response serialisation

    logger.info(
        "Saved version %d for paper %d trigger=%r label=%r",
        next_num, paper_build_id, trigger, label,
    )
    return version


def _query_versions(db: Session, paper_build_id: int) -> list[PaperVersion]:
    """Query all versions for a paper, ordered newest-first."""
    stmt = (
        select(PaperVersion)
        .where(PaperVersion.paper_build_id == paper_build_id)
        .order_by(PaperVersion.version_number.desc())
    )
    return list(db.execute(stmt).scalars().all())


def _apply_snapshot(db: Session, paper_build_id: int, snapshot: dict) -> None:
    """Apply a snapshot dict to a paper, replacing its sections and questions.

    This is a destructive operation on PaperSection / PaperQuestion rows;
    it's always preceded by saving a restore_checkpoint version.
    """
    paper = db.get(PaperBuild, paper_build_id)
    if paper is None:
        logger.warning("_apply_snapshot: paper %d not found", paper_build_id)
        return

    # Delete existing sections (cascades to questions)
    existing_sections = db.execute(
        select(PaperSection).where(PaperSection.paper_build_id == paper_build_id)
    ).scalars().all()
    for sec in existing_sections:
        db.delete(sec)
    db.flush()

    # Restore metadata from snapshot
    paper.title = snapshot.get("title", paper.title)
    paper.subject = snapshot.get("subject", paper.subject)
    paper.board_attribution = snapshot.get("board_attribution", paper.board_attribution)
    paper.qualification_level = snapshot.get("qualification_level", paper.qualification_level)
    paper.total_marks = snapshot.get("total_marks", paper.total_marks)
    paper.duration_minutes = snapshot.get("duration_minutes", paper.duration_minutes)
    paper.instructions = snapshot.get("instructions", paper.instructions)
    paper.watermark_text = snapshot.get("watermark_text", paper.watermark_text)
    paper.cover_page_config = snapshot.get("cover_page_config", paper.cover_page_config)

    # Recreate sections and questions
    for sec_data in snapshot.get("sections", []):
        new_section = PaperSection(
            paper_build_id=paper_build_id,
            title=sec_data.get("title", "Section A"),
            instructions=sec_data.get("instructions"),
            question_type_descriptor=sec_data.get("question_type_descriptor"),
            order_index=sec_data.get("order_index", 0),
            marks=sec_data.get("marks", 0),
        )
        db.add(new_section)
        db.flush()

        for q_data in sec_data.get("questions", []):
            new_pq = PaperQuestion(
                paper_section_id=new_section.id,
                question_id=q_data["question_id"],
                order_index=q_data.get("order_index", 0),
                custom_marks=q_data.get("custom_marks"),
                tier_assignment=q_data.get("tier_assignment"),
                answer_space_override=q_data.get("answer_space_override"),
            )
            db.add(new_pq)

    db.commit()
    logger.info("Applied snapshot to paper %d", paper_build_id)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def create_version(
    db: Session,
    paper_build_id: int,
    label: Optional[str] = None,
    trigger: Optional[str] = "manual",
    created_by: Optional[int] = None,
) -> PaperVersion:
    """Create a version snapshot of the current paper state.

    Args:
        db:             SQLAlchemy session.
        paper_build_id: ID of the PaperBuild to snapshot.
        label:          Human-readable label (e.g. "v1 - First Draft").
        trigger:        Why this version was created:
                        "auto" | "manual" | "export" | "final" | "restore_checkpoint"
        created_by:     User ID who triggered the save.

    Returns:
        The newly created PaperVersion ORM record.
    """
    return _save_version_record(
        db,
        paper_build_id=paper_build_id,
        label=label,
        trigger=trigger,
        created_by=created_by,
    )


def list_versions(db: Session, paper_build_id: int) -> list[PaperVersion]:
    """Return all versions for a paper, newest-first.

    Each PaperVersion has .snapshot containing the full paper state.
    """
    return _query_versions(db, paper_build_id)


def get_version(db: Session, version_id: int) -> Optional[PaperVersion]:
    """Return a specific PaperVersion, or None if not found."""
    return db.get(PaperVersion, version_id)


def restore_version(
    db: Session,
    paper_build_id: int,
    version_id: int,
) -> Optional[PaperVersion]:
    """Restore a paper to a previous version.

    Steps:
      1. Save a 'restore_checkpoint' snapshot of the current state.
      2. Apply the target version's snapshot to the paper.
      3. Return the restore_checkpoint PaperVersion (allows undo).

    Returns:
        The restore_checkpoint PaperVersion, or None if target version not found.
    """
    target = get_version(db, version_id)
    if target is None:
        logger.warning("restore_version: version %d not found", version_id)
        return None

    if target.snapshot is None:
        logger.warning("restore_version: version %d has no snapshot", version_id)
        return None

    # Step 1: Save checkpoint of the current state
    checkpoint = _save_version_record(
        db,
        paper_build_id=paper_build_id,
        label=f"Auto-checkpoint before restore to v{target.version_number}",
        trigger="restore_checkpoint",
    )

    # Step 2: Apply the old snapshot
    _apply_snapshot(db, paper_build_id, target.snapshot)

    return checkpoint


# ---------------------------------------------------------------------------
# Diff service
# ---------------------------------------------------------------------------

def diff_versions(
    db: Session,
    version_id_a: int,
    version_id_b: int,
) -> Optional[Any]:
    """Compare two version snapshots and return a VersionDiffResponse.

    Returns None if either version is not found.
    """
    from app.schemas.paper_build import VersionDiffItem, VersionDiffResponse

    ver_a = get_version(db, version_id_a)
    ver_b = get_version(db, version_id_b)

    if ver_a is None or ver_b is None:
        return None

    snap_a = ver_a.snapshot or {}
    snap_b = ver_b.snapshot or {}

    # Build ordered question lists from both snapshots
    questions_a = _extract_ordered_questions(snap_a)
    questions_b = _extract_ordered_questions(snap_b)

    ids_a = {q["question_id"] for q in questions_a}
    ids_b = {q["question_id"] for q in questions_b}

    added_ids = ids_b - ids_a
    removed_ids = ids_a - ids_b

    # Build position maps
    pos_a = {q["question_id"]: q["global_position"] for q in questions_a}
    pos_b = {q["question_id"]: q["global_position"] for q in questions_b}

    # Reordered: in both A and B but at a different position
    common_ids = ids_a & ids_b
    reordered_ids = {qid for qid in common_ids if pos_a[qid] != pos_b.get(qid)}

    added = [
        VersionDiffItem(
            question_id=qid,
            change_type="added",
            to_position=pos_b.get(qid),
        )
        for qid in sorted(added_ids)
    ]
    removed = [
        VersionDiffItem(
            question_id=qid,
            change_type="removed",
            from_position=pos_a.get(qid),
        )
        for qid in sorted(removed_ids)
    ]
    reordered = [
        VersionDiffItem(
            question_id=qid,
            change_type="reordered",
            from_position=pos_a.get(qid),
            to_position=pos_b.get(qid),
        )
        for qid in sorted(reordered_ids)
    ]

    # Metadata changes: compare top-level keys (excluding sections)
    metadata_changes: dict[str, Any] = {}
    meta_keys = {
        "title", "subject", "board_attribution", "qualification_level",
        "total_marks", "duration_minutes", "instructions", "watermark_text",
        "status",
    }
    for key in meta_keys:
        val_a = snap_a.get(key)
        val_b = snap_b.get(key)
        if val_a != val_b:
            metadata_changes[key] = {"from": val_a, "to": val_b}

    return VersionDiffResponse(
        version_a_id=version_id_a,
        version_b_id=version_id_b,
        added=added,
        removed=removed,
        reordered=reordered,
        metadata_changes=metadata_changes,
    )


def _extract_ordered_questions(snapshot: dict) -> list[dict]:
    """Return a flat list of {question_id, global_position} from a snapshot."""
    result = []
    position = 0
    for section in snapshot.get("sections", []):
        for q in section.get("questions", []):
            result.append({
                "question_id": q["question_id"],
                "global_position": position,
            })
            position += 1
    return result
