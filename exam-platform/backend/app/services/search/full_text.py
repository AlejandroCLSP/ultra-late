"""
app/services/search/full_text.py — FTS5 full-text search index for questions.

Creates a SQLite FTS5 virtual table indexing key question fields.
Provides functions to search and rebuild the index.

FTS5 virtual table: questions_fts
Indexed fields:
  - question_stem
  - mcq_options_text (flattened MCQ options)
  - topic_tags_text (JSON array flattened)
  - subject
  - exam_board
  - question_id (INTEGER, stored but not indexed — used for joining)

Performance: SQLite FTS5 provides sub-100ms search on millions of rows
without additional infrastructure. See research/R-006-fts5-scale.md.

Phase 6: Used by GET /api/questions?q= for full-text search.
Phase 7+: May integrate Meilisearch if 10M+ records needed (R-006).

Usage:
    ensure_fts_table(engine)   — create FTS5 table if not exists
    index_question(question)    — add/update a question in the index
    search_questions(query, db) — returns list of matching question IDs
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# FTS5 virtual table name
FTS_TABLE = "questions_fts"


# ---------------------------------------------------------------------------
# Table management
# ---------------------------------------------------------------------------


def ensure_fts_table(engine: Engine) -> None:
    """Create the FTS5 virtual table if it does not already exist.

    This is idempotent — safe to call on every startup.

    Args:
        engine: SQLAlchemy engine connected to the SQLite database.
    """
    create_sql = f"""
        CREATE VIRTUAL TABLE IF NOT EXISTS {FTS_TABLE}
        USING fts5(
            question_id UNINDEXED,
            question_stem,
            mcq_options_text,
            topic_tags_text,
            subject,
            exam_board
        );
    """
    with engine.connect() as conn:
        conn.execute(text(create_sql))
        conn.commit()
    logger.info("FTS5 table '%s' ready.", FTS_TABLE)


def drop_fts_table(engine: Engine) -> None:
    """Drop the FTS5 virtual table (for testing / rebuild)."""
    with engine.connect() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {FTS_TABLE}"))
        conn.commit()


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------


def _flatten_mcq_options(mcq_options: list[dict] | None) -> str:
    """Flatten MCQ options list to a single searchable string."""
    if not mcq_options:
        return ""
    parts = []
    for option in mcq_options:
        if isinstance(option, dict):
            parts.append(option.get("text", ""))
    return " ".join(parts)


def _flatten_topic_tags(topic_tags: list[str] | None) -> str:
    """Flatten topic_tags list to a space-separated string."""
    if not topic_tags:
        return ""
    return " ".join(tag for tag in topic_tags if tag)


def index_question(question, db: Session) -> None:
    """Add or update a question in the FTS5 index.

    Uses an INSERT OR REPLACE pattern (DELETE + INSERT) since FTS5 virtual
    tables don't support UPDATE with content tables in all SQLite versions.

    Args:
        question: Question ORM object.
        db: Active SQLAlchemy session.
    """
    # Remove existing entry if any
    db.execute(
        text(f"DELETE FROM {FTS_TABLE} WHERE question_id = :qid"),
        {"qid": question.id},
    )

    # Prepare indexed text
    stem = question.question_stem or ""
    mcq_text = _flatten_mcq_options(question.mcq_options)
    tags_text = _flatten_topic_tags(question.topic_tags)
    subject = question.subject or ""
    board = question.exam_board or ""

    db.execute(
        text(
            f"INSERT INTO {FTS_TABLE} "
            "(question_id, question_stem, mcq_options_text, topic_tags_text, subject, exam_board) "
            "VALUES (:qid, :stem, :mcq, :tags, :subject, :board)"
        ),
        {
            "qid": question.id,
            "stem": stem,
            "mcq": mcq_text,
            "tags": tags_text,
            "subject": subject,
            "board": board,
        },
    )


def bulk_index_questions(questions: list, db: Session) -> int:
    """Rebuild the FTS5 index for a list of questions.

    Returns the number of questions indexed.
    """
    count = 0
    for question in questions:
        index_question(question, db)
        count += 1
    db.commit()
    logger.info("FTS5: indexed %d questions.", count)
    return count


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def search_questions(query: str, db: Session) -> list[int]:
    """Search the FTS5 index and return matching question IDs, ranked by relevance.

    Uses FTS5's built-in BM25 ranking for relevance ordering.

    Args:
        query: User search query string.
        db: Active SQLAlchemy session (must be connected to SQLite with FTS5).

    Returns:
        Ordered list of question IDs, best match first.
        Returns empty list if FTS table doesn't exist or query fails.
    """
    if not query or not query.strip():
        return []

    # Sanitise query: FTS5 special characters must be escaped
    # Simple approach: strip special chars, use MATCH with quoted phrase
    sanitised = _sanitise_fts_query(query.strip())
    if not sanitised:
        return []

    try:
        rows = db.execute(
            text(
                f"SELECT question_id FROM {FTS_TABLE} "
                f"WHERE {FTS_TABLE} MATCH :query "
                f"ORDER BY rank"
            ),
            {"query": sanitised},
        ).fetchall()
        return [int(row[0]) for row in rows]
    except Exception as exc:
        # FTS table may not exist yet (e.g., fresh DB without ensure_fts_table())
        # Fall back to empty list and log a warning
        logger.warning("FTS5 search failed: %s. Falling back to no FTS results.", exc)
        return []


def _sanitise_fts_query(query: str) -> str:
    """Prepare a user query string for FTS5 MATCH.

    Strategy:
    - Remove FTS5 special operators to avoid syntax errors.
    - Split into individual terms for broad matching.
    - Each term becomes a prefix match (term*) for better recall.

    Returns:
        FTS5-safe query string, or empty string if nothing usable.
    """
    # Strip FTS5 operators: AND, OR, NOT, *, ", (, )
    # We replace them with spaces to avoid injection
    special = set('*"():-\\')
    cleaned = "".join(c if c not in special else " " for c in query)

    # Split into tokens, filter blanks
    tokens = [t.strip() for t in cleaned.split() if t.strip()]
    if not tokens:
        return ""

    # Each token as a prefix match: term* matches 'terminology', 'termite', etc.
    return " OR ".join(f'"{token}"*' for token in tokens)
