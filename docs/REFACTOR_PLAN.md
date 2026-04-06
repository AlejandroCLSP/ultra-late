# Structural Refactoring Plan — Exam Platform

> QA-guided codebase rehabilitation plan.
> Goal: smaller, reliable, well-audited, maintainable codebase.
> Created: 2026-04-06

---

## Diagnosis

The codebase was built in 15 sequential "phases" — each phase adding features 
without revisiting previous ones. This leaves:

- **Stale comments** referencing phase numbers and "TODO: add auth in Phase 14"
- **Dead code** that was scaffolded but never completed (spec mapping stage in pipeline)
- **Accumulated inefficiency** (6+ redundant API calls per builder action)
- **Silent failures** (bare `except Exception: pass` blocks hiding real bugs)
- **Architectural drift** (business logic leaking into API endpoints)

The test suite exists (unit + integration + e2e) which is the system's biggest 
asset. The plan preserves tests and uses them as safety nets throughout.

---

## Priority Order

```
TIER 1 — Fix bugs that affect users RIGHT NOW
TIER 2 — Remove dead code and silent failures (reliability)  
TIER 3 — Structural improvements (maintainability)
TIER 4 — Codebase reduction (consolidation)
```

---

## TIER 1: User-Facing Bugs

### 1.1 Fix builderStore: eliminate redundant full-paper reloads

**Files:** `frontend/src/store/builderStore.ts`
**Impact:** Every builder action fires 2 API calls instead of 1. Sluggish UX, race conditions.

**Approach:** Each mutation API endpoint should return enough data for a local update.
Check what `paperBuilderService.addSection()` etc. return. If they return the 
created/updated object, use that to update local state without a full reload.

If API endpoints return minimal data, update them to return the affected 
section/question. This is a small backend change (return the new object) 
that unlocks client-side optimistic updates.

**Steps:**
1. Audit each `paperBuilderService` method — does it return the new object?
2. For those that don't, update the FastAPI endpoint to return it
3. In builderStore, replace `const fresh = await getPaper()` pattern with:
   - For create operations: append returned object to local state
   - For delete operations: filter from local state by ID
   - For reorder: apply new order_index values locally
4. Keep `refresh()` (renamed from `save()`) for explicit user-triggered sync

**Test:** After each action, verify only 1 network request fires (not 2).
See `frontend/src/__tests__/paper-builder/` for existing tests to extend.

---

### 1.2 Fix addQuestion: make duplicate warning actually block

**File:** `frontend/src/store/builderStore.ts` lines 262-285

**Current behavior:** Duplicate check fires, warning is stored, question is 
added anyway. The warning has no effect.

**Fix:** Add a `force?: boolean` parameter:
```ts
addQuestion: async (sectionId, data, force = false) => {
  const warning = await checkDuplicate(data.question_id);
  if (warning.is_duplicate && !force) {
    set({ duplicateWarning: warning });
    return; // ← block here
  }
  // proceed to add
}
```

The `DuplicateWarning` component should then offer "Add anyway" which calls 
`addQuestion(sectionId, data, true)`.

---

### 1.3 Fix questions.py: silent exception swallowing

**File:** `backend/app/api/questions.py` lines 241-263

**Fix:** Replace `except Exception: pass` with logged warnings:
```python
except Exception:
    logger.warning(
        "Usage tracking filter failed (skipping filter)", exc_info=True
    )
```

This surfaces real bugs in logs without breaking the endpoint for users.

---

## TIER 2: Dead Code and Silent Failures

### 2.1 Remove dead spec mapping stage from pipeline

**File:** `backend/app/services/extraction/pipeline.py`

**Remove:**
- `_run_spec_mapping_stage()` function (lines 111-166) — never actually maps anything
- Stage 10 invocation in `run_extraction()` (lines 369-377)
- Remove `spec_mappings_attempted` and `spec_mappings_auto_approved` from 
  `PipelineResult` ONLY IF the Celery task layer doesn't use them

**Verify first:** Check `app/tasks/extraction_tasks.py` — if it reads 
`result.spec_mappings_attempted` to log stats, keep the fields but set 
them to 0 at the Celery layer, not in the dead stage.

**Savings:** ~55 lines of misleading code removed.

---

### 2.2 Clean up stale Phase N comments

**Files:** All `app/api/*.py`, `app/services/**/*.py`

Run this to find them:
```bash
grep -rn "Phase [0-9]" backend/app/ --include="*.py"
```

**Rules:**
- Remove "Phase N endpoints" section headers
- Replace "TODO: add auth in Phase 14" with `# AUDIT: auth enforced via require_role([...])`  
  if auth IS implemented, or raise the issue in KNOWN_ISSUES.md if it's not
- Keep comments that explain WHY a decision was made, not WHEN it was added

---

### 2.3 Remove misleading isDirty + save() from builderStore

**After** fixing 1.1 (optimistic updates), address this:

- `isDirty` is set to `true` everywhere but doesn't drive any behavior
- `save()` just reloads the paper

**Options:**
1. Remove `isDirty` entirely if we adopt fully-immediate-persistence
2. Wire `isDirty` → `useAutoSave` hook if we want deferred saves

Decide on one model and document it in `ARCHITECTURE.md`.

---

## TIER 3: Structural Improvements

### 3.1 Extract question filter logic from API endpoint to service

**File:** `backend/app/api/questions.py` → new `backend/app/services/search/question_filter.py`

The `list_questions` endpoint currently contains ~60 lines of query-building 
logic. This should be a service function `build_question_query(db, params)`.

**Benefits:**
- Service is unit-testable without spinning up FastAPI
- Endpoint becomes 5 lines (validate → delegate → paginate → serialize)
- Filter logic can be reused by other endpoints if needed

**Steps:**
1. Create `app/services/search/question_filter.py`
2. Move filter logic into `build_question_query(db: Session, params: QuestionFilterParams)`
3. The endpoint calls it and applies pagination
4. Existing tests in `tests/unit/test_metadata_extraction.py` etc. guide test writing

---

### 3.2 Fix confusing collection router naming in main.py

**File:** `backend/app/main.py` lines 109-124

```python
# Current — confusing:
from app.api.collections import router as collections_router
from app.api.collections import collections_router as col_crud_router

# Fix — name them at definition in collections.py:
favourites_router = APIRouter(prefix="/favourites", ...)
collections_router = APIRouter(prefix="/collections", ...)

# Then in main.py:
from app.api.collections import favourites_router, collections_router
```

---

### 3.3 Pipeline: move imports to module top level

**File:** `backend/app/services/extraction/pipeline.py`

Replace `from app.services.extraction.xxx import xxx` inside try blocks with 
module-level imports. If a dependency is truly optional (e.g. requires GPU), 
document that at module level with a clear `try/except ImportError`.

This makes the file's dependency graph visible to IDE tools, type checkers, 
and future developers.

---

## TIER 4: Codebase Reduction

### 4.1 Consolidate Alembic migrations

**Current:** 15+ migration files going back to phase1

**Problem:** A fresh install runs all 15. The earliest ones create tables that 
are then modified by later ones — multiple round-trips to the same table.

**Approach:** Create a squash migration that represents the current DB schema:
1. Generate schema from current models: `alembic revision --autogenerate -m "squash_to_current"`  
2. Verify it produces the same schema as running all 15 in sequence
3. Mark all old migrations as "already applied" by inserting them into 
   `alembic_version` during a one-time upgrade script

**Do NOT delete old migrations** until all existing deployments have upgraded.

**Savings:** Faster fresh installs, simpler history.

---

### 4.2 Collapse over-split service files

Some services are split into many files where one would suffice:

- `app/services/search/` has `full_text.py` and `catalogue_search.py` — 
  evaluate merging into `question_search.py`
- `app/services/export/` has 10+ files — this is appropriate given complexity
- `app/services/crawler/` has 9 files — appropriate, keep as is

**Rule:** A service file should be split when it exceeds ~300 lines OR when 
two distinct, independently-testable concerns are present. Split for 
organisational clarity, not arbitrarily.

---

## Audit Comment Template

After making any significant fix, leave this at the changed site:

```python
# FIXED(2026-04-XX): [what was wrong, why it was fixed this way]
# AUDIT: [what the invariant is now that makes this correct]
```

---

## What Success Looks Like

| Metric | Before | Target |
|---|---|---|
| API calls per builder action | 2 (mutation + reload) | 1 |
| Silent `except: pass` blocks | ≥4 | 0 |
| Dead code in extraction pipeline | ~55 lines | 0 |
| Stale phase comments | ~50+ | 0 |
| Question filter logic in API endpoint | ~60 lines | 0 (moved to service) |
| Test coverage for service layer | Unknown | ≥80% |

---

## Implementation Order (Suggested)

1. [x] Create audit documents (this session)
2. [ ] TIER 1.3 — Fix silent exception swallowing (30 min, zero risk)
3. [ ] TIER 2.1 — Remove dead spec mapping stage (1 hour, run tests after)
4. [ ] TIER 2.2 — Strip stale Phase N comments (1-2 hours, cosmetic)
5. [ ] TIER 3.1 — Extract question filter to service (2-3 hours, needs new tests)
6. [ ] TIER 1.1 — Fix builderStore reloads (half-day, highest UX impact)
7. [ ] TIER 1.2 — Fix duplicate warning blocking (1 hour)
8. [ ] TIER 2.3 — Remove isDirty + fix save() (depends on 1.1 design)
9. [ ] TIER 3.2 — Fix collection router naming (30 min)
10. [ ] TIER 3.3 — Move pipeline imports to top level (1-2 hours)
11. [ ] TIER 4.1 — Squash migrations (half-day, do on fresh env first)
