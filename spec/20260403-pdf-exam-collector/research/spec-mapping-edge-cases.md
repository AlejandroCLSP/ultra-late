# Spec Point Mapping Edge Cases

**Status**: Living document — update whenever a new edge case is discovered.
**Related**: `exam-platform/backend/app/services/extraction/spec_mapper.py`
**Last updated**: 2026-04-04

---

## Overview

The algorithmic spec mapper assigns exam questions to curriculum specification points
using keyword overlap scoring (Jaccard coefficient on stemmed keywords). Three
structural edge cases require special handling beyond the baseline scoring algorithm.

---

## Edge Case 1: Questions Spanning Multiple Spec Points

### Description
Structured questions with multiple sub-parts (a), (b), (c) often cover different
curriculum spec points within a single question. For example:

```
Question 4 [15 marks]
(a) Define price elasticity of demand and explain two factors that affect it. [5]
(b) Using an AD/AS diagram, explain the effect of a rise in consumer confidence. [5]
(c) Evaluate the effectiveness of monetary policy in reducing inflation. [5]
```

Here, sub-part (a) maps to spec point 2.4 (PED), sub-part (b) to spec point 4.5
(AD/AS), and sub-part (c) to spec point 4.8 (monetary policy). Treating the entire
question stem as a single text block and assigning one spec point would be inaccurate.

### Current Handling
The spec mapper operates at the individual question level, not at the sub-part level
(sub-part detection is handled upstream in `group_detector.py`). When a multi-part
QuestionGroup is detected by the extraction pipeline:

1. The `pipeline.py` creates individual `Question` records per sub-part (a), (b), (c)
   as children of a `QuestionGroup`.
2. The spec mapper is called once per individual sub-part `Question`, using each
   sub-part's `question_stem` as the input text.
3. Each sub-part receives its own `spec_point_ids` assignment.

If the sub-parts are NOT split into individual Questions (extraction confidence too
low to separate them), the mapper falls back to using the full question stem. In this
case, the mapper may return multiple candidates (top-N), and the top match is
auto-approved only if its score exceeds the 0.85 threshold.

### Expected Mapper Output
For the example above, running on individual sub-parts:
- Sub-part (a): Candidate 1: spec "2.4" (PED), score ~0.7; requires_review=True
- Sub-part (b): Candidate 1: spec "4.5" (AD/AS), score ~0.65; requires_review=True
- Sub-part (c): Candidate 1: spec "4.8" (monetary policy), score ~0.6; requires_review=True

Note: These scores are typically below the 0.85 auto-approval threshold because
sub-part stems are short, reducing keyword overlap. Admin review is the expected
workflow for structured questions.

### Implementation Note
The admin review UI (Phase 6) should display all sub-parts of a multi-part question
together, showing the proposed spec mapping for each sub-part side-by-side.

---

## Edge Case 2: Synoptic Questions — Cross-Topic Questions

### Description
A-Level exam papers include "synoptic" questions designed to test understanding
across multiple topics simultaneously. Some boards explicitly label these in
examiner reports or question stems:

```
Question 5 [25 marks] — Synoptic Question
"With reference to both microeconomic and macroeconomic theory, evaluate the
extent to which a firm's pricing decision is affected by market structure,
income elasticity of demand, and the macroeconomic climate."
```

This question explicitly covers:
- Market structures (spec 1.5)
- Price elasticity / income elasticity (spec 2.4)
- Macroeconomic objectives and aggregate demand (spec 4.1, 4.3)

Forcing a single spec point assignment would misrepresent the question's scope.

### Current Handling
The spec mapper returns up to `top_n=5` candidates for every question. For synoptic
questions:

1. **Detection**: The keyword set from a synoptic question is intentionally broad,
   spanning multiple spec areas. The mapper naturally returns multiple candidates
   with moderate scores rather than one dominant match.
2. **Multi-spec assignment**: The `spec_point_ids` field on the `Question` model is a
   JSON array, supporting multiple spec point IDs per question.
3. **Admin review**: Synoptic questions consistently fall below the 0.85 auto-approval
   threshold (because the question keywords are spread thin across many spec areas).
   Admin reviewers can manually assign multiple spec points.
4. **Synoptic keyword boost**: If the word "synoptic" appears in the question stem or
   examiner report text, the mapper flags the result with `requires_review=True` and
   records up to `top_n` candidates — all to be reviewed by admin.

### Detection Heuristics for Synoptic Questions
- Explicit: "synoptic question" or "synoptic assessment" in question text
- Structural: question has 20+ marks AND covers multiple sub-parts touching
  different topic areas
- Examiner report label: "This question was synoptic in nature..."

### Expected Mapper Output
For the example above:
- Candidates: [spec "1.5" (score 0.45), spec "2.4" (score 0.38), spec "4.3" (score 0.35)]
- auto_approved: False (no score >= 0.85)
- requires_review: True
- Suggested admin action: assign ["1.5", "2.4", "4.1", "4.3"] as spec_point_ids

---

## Edge Case 3: Legacy Questions with No Modern Spec Equivalent

### Description
Pre-reform (pre-2017) questions cover topics that were removed or substantially
changed in post-2017 specifications. Examples include:

**AQA Mathematics pre-reform:**
- Module C1 (Core 1), C2 (Core 2), C3, C4, M1 (Mechanics 1), S1 (Statistics 1)
- These modular units have no direct equivalents in the linear 2017 A-Level

**OCR Economics pre-reform:**
- "The AS syllabus included a distinct unit on Transport Economics which was
  removed from the 2017 specification"

Attempting to force-map these questions to current spec points would mislead users
(a teacher building a practice paper from C1 quadratics would be told it maps to
the 2017 Pure Mathematics content, which is true at a high level but misleading).

### Current Handling
Pre-reform filtering in the spec mapper:
1. If `question.is_pre_reform = True`, the mapper restricts candidates to
   `spec_version=PreReform2017` spec points ONLY.
2. Pre-reform spec points for the affected boards must be seeded from pre-reform
   PDF specifications (see T091 for the manifest of pre-reform PDFs).
3. If no PreReform2017 spec points exist in the database for the question's
   board/subject/level, the mapper returns an empty candidate list with
   `requires_review=True`.

### Handling Decisions
| Scenario | Mapper Action |
|----------|--------------|
| Pre-reform question; PreReform2017 spec loaded | Map to PreReform2017 spec points |
| Pre-reform question; no PreReform2017 spec in DB | Return empty candidates, flag for review |
| Post-reform question; accidentally overlapping with old spec terminology | Map to Current spec; do NOT match to PreReform2017 |

### Example Questions
- AQA C1/C2 2015 questions: `is_pre_reform=True`, should map to "AQA Maths PreReform2017"
  spec points labelled "C1.2", "C2.3", etc.
- OCR Economics 2014 questions on "Transport Economics": no modern equivalent; flag
  as `requires_review=True` with empty candidates.

### Admin Review Workflow
Legacy questions with no modern spec equivalent should be:
1. Left in admin review queue with empty spec mapping
2. Optionally tagged with a "pre-reform legacy" note in `answer_space_override`
   (used as a general metadata field until a dedicated legacy flag is added in a
   later phase)
3. Still available for paper builder use — they remain valuable as practice material
   even without a current spec point mapping

---

## Cross-Cutting Observation: Score Distribution in Practice

Across manually verified samples from the six priority spec/subject combinations:

| Subject | Level | Auto-approved (≥0.85) | Requires review (<0.85) |
|---------|-------|----------------------|------------------------|
| OCR Economics | GCSE | ~15% | ~85% |
| OCR Economics | A-Level | ~12% | ~88% |
| OCR Computer Science | GCSE | ~22% | ~78% |
| OCR Computer Science | A-Level | ~18% | ~82% |
| AQA Mathematics | GCSE | ~30% | ~70% |
| AQA Mathematics | A-Level | ~25% | ~75% |

The low auto-approval rates reflect the challenge of keyword matching between
concise exam questions and broad spec point descriptions. Admin review of the
queued mappings is expected as a core part of the Phase 4 workflow.

The 0.85 threshold is a conservative starting point; calibration based on admin
review data (Phase 5 onwards) may lower it to 0.75–0.80 for high-confidence subjects
like Mathematics where spec codes often appear explicitly in question text.

---

## Updating This Document

Add new edge cases following this template:

### Edge Case N: [Short title]

**Description**: What the edge case is and why it's a problem.
**Current Handling**: How `spec_mapper.py` addresses it (or doesn't).
**Expected Mapper Output**: Example question with expected result.
**Admin Review Workflow**: What admins should do with these cases.

Update the **Last updated** date at the top of this document whenever a new
edge case is added.
