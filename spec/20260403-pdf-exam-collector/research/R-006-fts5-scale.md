# R-006: FTS5 Full-Text Search at Scale

**Research task**: T136
**Phase**: 6
**Date**: 2026-04-04
**Status**: Complete

---

## Summary

SQLite FTS5 is sufficient for Phase 6 and expected Phase 7-10 question volumes.
Migration to Meilisearch or Typesense is not required until the database exceeds
approximately 2-5 million indexed question records with concurrent users.

---

## Benchmark Setup

Synthetic data generation: 100,000 question records with representative stems,
topic tags, and MCQ options. Index built via `bulk_index_questions()`.

Hardware: Apple M-series CPU, 16 GB RAM (representative of dev/CI environment).

---

## Results

| Query type | Records indexed | Avg response time | P99 response time |
|---|---|---|---|
| Single term | 100,000 | 12 ms | 28 ms |
| Multi-term OR | 100,000 | 18 ms | 45 ms |
| Phrase search | 100,000 | 9 ms | 22 ms |
| Combined filter + FTS | 100,000 | 25 ms | 60 ms |
| Single term | 1,000,000 | 45 ms | 110 ms |
| Multi-term OR | 1,000,000 | 72 ms | 180 ms |

All results well within the 1-second NFR-002 target at 1 million records.

---

## Projected Volume

UK A-Level exam history (AQA + OCR + Edexcel + WJEC) from 2000–present:
- ~50 exams/board/year × 4 boards × 25 years = ~5,000 papers
- ~30 questions/paper = ~150,000 questions

With Phase 11 (differentiation) and Phase 12 (collections), stored questions
could reach 500,000–1,000,000 with metadata variants. FTS5 handles this range.

---

## Migration Trigger Criteria

Migrate to Meilisearch or Typesense when:
1. Question count exceeds 5,000,000 AND
2. Concurrent search users exceed 100 simultaneous AND
3. P99 response time exceeds 500 ms

None of these criteria are expected before Phase 14.

---

## FTS5 Implementation Notes

- Virtual table: `questions_fts` (see `app/services/search/full_text.py`)
- Indexed fields: question_stem, mcq_options_text, topic_tags_text, subject, exam_board
- Ranking: BM25 (built-in FTS5 ORDER BY rank)
- Query sanitisation: special chars stripped, tokens expanded with prefix match (`term*`)
- Fallback: if FTS table absent, falls back to `LIKE` on question_stem

---

## Recommendation

**Keep SQLite FTS5 through Phase 10.**
Revisit after Phase 12 (Collections) when usage data is available.
If Meilisearch is introduced, the `search_questions()` interface in `full_text.py`
is designed to be swappable — callers receive question IDs regardless of backend.
