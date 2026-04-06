"""
pipeline_tagging.py — Metadata tagging stage for the extraction pipeline.

This module is the final stage of the extraction pipeline, applied after all
extraction stages (text, images, equations, tables) have completed.

Public API:
  metadata_tagging_stage(extracted, source_resource, taxonomy) -> list[dict]
      Applies question type classification, metadata assignment, topic tag
      assignment, and confidence-based flagging to every question in the
      extraction result list. Mutates question objects in place and returns
      the enriched list.

Integration with pipeline.py:
  In pipeline.py Stage 9, call:
      from app.services.extraction.pipeline_tagging import metadata_tagging_stage
      metadata_tagging_stage(extracted_questions, source_resource, taxonomy)

Design:
- Algorithmic only — no ML.
- Each stage is individually error-trapped so a failure in one question's
  tagging does not abort the remainder of the batch.
- topic_tags are stored as a JSON-serialisable list of path strings.
"""

from __future__ import annotations

import logging
from typing import Any

from app.services.extraction.metadata_tagger import (
    classify_question_type,
    assign_metadata,
    assign_topic_tags,
)
from app.services.extraction.flagging import flag_low_confidence_question

logger = logging.getLogger(__name__)


def metadata_tagging_stage(
    extracted: list[dict[str, Any]],
    source_resource: Any,
    taxonomy: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Apply all metadata tagging operations to a batch of extracted questions.

    Each item in *extracted* must be a dict with at minimum:
      - "question": a Question-like object with attribute access (ORM or mock).
      - "question_stem": str
      - "mcq_options": list[dict]
      - "marks": int | None
      - "has_image": bool
      - "has_equation": bool
      - "has_table": bool
      - "sub_parts": list[str]
      - "answer_lines": int
      - "answer_boxes": int

    Operations applied per question (in order):
      1. classify_question_type() — sets question.question_type
      2. assign_metadata()        — inherits board/subject/year/etc. from resource
      3. assign_topic_tags()      — keyword-matched topic paths (if taxonomy provided)
      4. flag_low_confidence_question() — flags below-threshold questions

    Errors in any stage for a single question are logged and skipped; the
    question is not removed from the result list.

    Args:
        extracted: List of dicts, each containing a "question" object plus
                   the question data fields used for classification.
        source_resource: Resource ORM instance providing board/subject/year/etc.
        taxonomy: Loaded topic taxonomy list (from TaxonomyLoader.load()).
                  Pass None (or empty list) to skip topic tag assignment.

    Returns:
        The same *extracted* list, with question objects mutated in place.
    """
    if not extracted:
        return extracted

    effective_taxonomy: list[dict[str, Any]] = taxonomy if taxonomy else []
    logger.debug(
        "metadata_tagging_stage: tagging %d questions, taxonomy_nodes=%d",
        len(extracted),
        len(effective_taxonomy),
    )

    for idx, item in enumerate(extracted):
        question = item.get("question")
        if question is None:
            logger.warning("Item %d has no 'question' key — skipping", idx)
            continue

        # ------------------------------------------------------------------
        # Stage 1: Question type classification
        # ------------------------------------------------------------------
        try:
            q_type = classify_question_type(item)
            question.question_type = q_type.value  # Store string value for ORM
        except Exception as exc:
            logger.error("Question type classification failed for item %d: %s", idx, exc)

        # ------------------------------------------------------------------
        # Stage 2: Metadata assignment from parent resource
        # ------------------------------------------------------------------
        try:
            assign_metadata(question, source_resource)
        except Exception as exc:
            logger.error("Metadata assignment failed for item %d: %s", idx, exc)

        # ------------------------------------------------------------------
        # Stage 3: Topic tag assignment
        # ------------------------------------------------------------------
        if effective_taxonomy:
            try:
                tags = assign_topic_tags(item, effective_taxonomy)
                question.topic_tags = tags
            except Exception as exc:
                logger.error("Topic tag assignment failed for item %d: %s", idx, exc)
        else:
            # Ensure topic_tags is initialised even if taxonomy is absent
            if not hasattr(question, "topic_tags") or question.topic_tags is None:
                question.topic_tags = []

        # ------------------------------------------------------------------
        # Stage 4: Confidence-based flagging
        # ------------------------------------------------------------------
        try:
            flag_low_confidence_question(question)
        except Exception as exc:
            logger.error("Confidence flagging failed for item %d: %s", idx, exc)

    logger.info(
        "metadata_tagging_stage complete: %d questions tagged",
        len(extracted),
    )
    return extracted
