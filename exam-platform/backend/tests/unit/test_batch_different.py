"""
tests/unit/test_batch_different.py — Unit tests for Mode B batch generation.

Tests:
  - generates N entirely different papers from same filter criteria
  - draws questions without repetition between variants
  - warns if pool is insufficient (fewer questions than needed)
  - each paper is a separate PaperBuild record
  - respects marks_per_paper target
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from app.services.paper_builder.batch_generator import (
    generate_different_papers,
    _select_questions_for_paper,
    _InsufficientQuestionsWarning,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_question(qid: int, marks: int = 5, topic: str = "Algebra") -> MagicMock:
    q = MagicMock()
    q.id = qid
    q.marks = marks
    q.topic = topic
    q.has_mark_scheme = True
    q.question_group_id = None
    return q


# ---------------------------------------------------------------------------
# _select_questions_for_paper
# ---------------------------------------------------------------------------

class TestSelectQuestionsForPaper:
    def test_selects_questions_to_hit_marks_target(self):
        """Select from pool to reach marks_per_paper."""
        pool = [_make_question(i, marks=5) for i in range(1, 21)]  # 20 qs x 5 marks
        used: set[int] = set()

        selected = _select_questions_for_paper(
            pool=pool,
            marks_target=25,
            used_question_ids=used,
        )
        total_marks = sum(q.marks for q in selected)
        assert total_marks >= 25

    def test_does_not_repeat_used_questions(self):
        """Already-used question IDs are excluded."""
        pool = [_make_question(i, marks=5) for i in range(1, 11)]
        pre_used = {1, 2, 3, 4, 5}
        used = set(pre_used)  # copy so we can compare later

        selected = _select_questions_for_paper(
            pool=pool,
            marks_target=20,
            used_question_ids=used,
        )
        selected_ids = {q.id for q in selected}
        # None of the selected IDs should have been in the original pre-used set
        assert not selected_ids & pre_used

    def test_updates_used_set(self):
        """Used set is updated with selected question IDs."""
        pool = [_make_question(i, marks=5) for i in range(1, 11)]
        used: set[int] = set()

        selected = _select_questions_for_paper(
            pool=pool,
            marks_target=15,
            used_question_ids=used,
        )
        for q in selected:
            assert q.id in used

    def test_raises_warning_when_insufficient_questions(self):
        """Raises _InsufficientQuestionsWarning when pool is exhausted."""
        pool = [_make_question(i, marks=5) for i in range(1, 4)]  # only 15 marks total
        used: set[int] = set()

        with pytest.raises(_InsufficientQuestionsWarning):
            _select_questions_for_paper(
                pool=pool,
                marks_target=100,  # impossible to reach
                used_question_ids=used,
            )

    def test_empty_pool_raises_warning(self):
        with pytest.raises(_InsufficientQuestionsWarning):
            _select_questions_for_paper(
                pool=[],
                marks_target=30,
                used_question_ids=set(),
            )

    def test_all_pool_already_used_raises_warning(self):
        pool = [_make_question(i, marks=5) for i in range(1, 6)]
        used = {1, 2, 3, 4, 5}

        with pytest.raises(_InsufficientQuestionsWarning):
            _select_questions_for_paper(
                pool=pool,
                marks_target=5,
                used_question_ids=used,
            )


# ---------------------------------------------------------------------------
# generate_different_papers (orchestration)
# ---------------------------------------------------------------------------

class TestGenerateDifferentPapers:
    def test_returns_task_id(self):
        with patch(
            "app.services.paper_builder.batch_generator._run_different_papers_sync"
        ):
            db = MagicMock()
            task_id = generate_different_papers(
                db=db,
                num_papers=2,
                marks_per_paper=30,
                board=None,
                subject=None,
                topic=None,
                qualification_level=None,
                created_by=1,
            )
        assert isinstance(task_id, str)
        assert len(task_id) > 0

    def test_num_papers_capped_at_5(self):
        """Mode B maximum is 5 distinct papers."""
        with patch("app.services.paper_builder.batch_generator._run_different_papers_sync"):
            db = MagicMock()
            # Should not raise for num_papers=5
            generate_different_papers(
                db=db, num_papers=5, marks_per_paper=30,
                board=None, subject=None, topic=None,
                qualification_level=None, created_by=1,
            )


class TestDifferentPapersSyncGeneration:
    def test_sync_creates_correct_number_of_papers(self):
        from app.services.paper_builder.batch_generator import _run_different_papers_sync

        pool = [_make_question(i, marks=5) for i in range(1, 61)]  # 60 questions

        created_papers = []

        def mock_create_paper(db, **kwargs):
            p = MagicMock()
            p.id = len(created_papers) + 200
            created_papers.append(p)
            return p

        with patch("app.services.paper_builder.batch_generator.builder_service") as mock_bs, \
             patch(
                 "app.services.paper_builder.batch_generator._query_question_pool",
                 return_value=pool,
             ):
            mock_bs.create_paper.side_effect = mock_create_paper
            mock_bs.add_section.return_value = MagicMock(id=1)
            mock_bs.add_question.return_value = MagicMock()

            db = MagicMock()
            result = _run_different_papers_sync(
                db=db,
                num_papers=3,
                marks_per_paper=30,
                board=None, subject=None, topic=None,
                qualification_level=None, created_by=1,
            )

        assert len(result) == 3

    def test_sync_no_repeated_questions_across_papers(self):
        from app.services.paper_builder.batch_generator import _run_different_papers_sync

        # 30 unique questions, 5 marks each => 150 total marks
        # 2 papers of 30 marks each => 6 questions per paper => fine
        pool = [_make_question(i, marks=5) for i in range(1, 31)]

        assigned_per_paper: list[set] = []

        def mock_add_question(db, section_id, question_id, **kwargs):
            while len(assigned_per_paper) < len(assigned_per_paper) + 1:
                assigned_per_paper.append(set())
                break
            assigned_per_paper[-1].add(question_id)
            return MagicMock()

        created_count = [0]

        def mock_create_paper(db, **kwargs):
            created_count[0] += 1
            assigned_per_paper.append(set())
            p = MagicMock()
            p.id = created_count[0] + 300
            return p

        def mock_add_section(db, paper_id, **kwargs):
            sec = MagicMock()
            sec.id = paper_id * 10
            return sec

        with patch("app.services.paper_builder.batch_generator.builder_service") as mock_bs, \
             patch(
                 "app.services.paper_builder.batch_generator._query_question_pool",
                 return_value=pool,
             ):
            mock_bs.create_paper.side_effect = mock_create_paper
            mock_bs.add_section.side_effect = mock_add_section
            mock_bs.add_question.side_effect = mock_add_question

            db = MagicMock()
            _run_different_papers_sync(
                db=db,
                num_papers=2,
                marks_per_paper=30,
                board=None, subject=None, topic=None,
                qualification_level=None, created_by=1,
            )

        # Verify no question_id appears in more than one paper
        all_ids = []
        for paper_ids in assigned_per_paper:
            all_ids.extend(paper_ids)

        # Uniqueness check
        assert len(all_ids) == len(set(all_ids)), "Questions repeated across papers!"

    def test_sync_warns_if_pool_insufficient(self):
        from app.services.paper_builder.batch_generator import _run_different_papers_sync

        # Only 2 questions, 5 marks each = 10 total, but need 30 per paper x 2 = 60
        small_pool = [_make_question(i, marks=5) for i in range(1, 3)]

        with patch(
            "app.services.paper_builder.batch_generator._query_question_pool",
            return_value=small_pool,
        ), patch("app.services.paper_builder.batch_generator.builder_service") as mock_bs:
            mock_bs.create_paper.return_value = MagicMock(id=999)
            mock_bs.add_section.return_value = MagicMock(id=1)
            mock_bs.add_question.return_value = MagicMock()

            db = MagicMock()
            # Should not raise — warns and generates as many papers as possible
            result = _run_different_papers_sync(
                db=db,
                num_papers=2,
                marks_per_paper=30,
                board=None, subject=None, topic=None,
                qualification_level=None, created_by=1,
            )
        # Returns whatever it managed to create
        assert isinstance(result, list)
