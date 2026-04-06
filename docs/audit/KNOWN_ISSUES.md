# Known Issues — Exam Platform

> Track bugs and reliability issues here. Mark fixed with date.
> Last updated: 2026-04-06

---

## CRITICAL — Fix before shipping

### [BUG-001] builderStore: full paper reload after every mutation
**File:** `frontend/src/store/builderStore.ts`
**Lines:** addSection (211-213), updateSection (218-220), removeSection (226-231),
          addQuestion (277-285), removeQuestion (290-299), reorderQuestions (305-314)

**Problem:** Every mutation calls `paperBuilderService.getPaper(currentPaper.id)` 
to reload the full paper. This means:
- Adding a question = 2 API calls (addQuestion + getPaper)
- Each section/question mutation fires a full-paper fetch
- Race conditions possible: if two mutations fire fast, second reload can 
  overwrite optimistic state from first

**Impact:** Sluggish UI, unnecessary server load, potential data races.

**Fix:** Use optimistic updates. Mutate local state immediately. Only reload 
on explicit user save or on error recovery.

```ts
// WRONG (current):
await paperBuilderService.addQuestion(paperId, sectionId, data);
const fresh = await paperBuilderService.getPaper(currentPaper.id); // ← redundant
set({ currentPaper: fresh });

// RIGHT:
const response = await paperBuilderService.addQuestion(paperId, sectionId, data);
// response from POST should return the updated paper question
// apply locally: update the relevant section in currentPaper
set(state => ({
  currentPaper: applyQuestionAdd(state.currentPaper!, response),
}));
```

---

### [BUG-002] addQuestion: duplicate warning shown but question always added
**File:** `frontend/src/store/builderStore.ts`
**Lines:** 266-284

**Problem:** `checkDuplicate` is called and if `warning.is_duplicate` is true, 
`duplicateWarning` is set in state — but the question is ALWAYS added regardless. 
The comment says "caller can decide to 'add anyway' by calling addQuestion with a flag" 
but no such flag parameter exists on `addQuestion`.

**Impact:** Teachers see a duplicate warning but the duplicate is added anyway. 
The warning is decorative, not functional.

**Fix:** Either:
(a) Return early when `is_duplicate` and require explicit confirmation, OR
(b) Accept a `force: boolean` parameter and only skip when `force=true`

---

### [BUG-003] questions.py: silent exception swallowing in filter logic
**File:** `backend/app/api/questions.py`
**Lines:** 241-249 (not_used_months filter), 252-263 (student_id filter)

**Problem:**
```python
try:
    used_ids = get_question_ids_used_recently(...)
    if used_ids:
        query = query.filter(Question.id.notin_(used_ids))
except Exception:
    pass  # ← hides real bugs
```

If `get_question_ids_used_recently` raises due to a schema bug, bad query, 
or missing column, the error is swallowed silently. The filter is skipped 
and users see MORE questions than expected, with no indication something broke.

**Fix:**
```python
except Exception:
    logger.warning("Usage filter unavailable: %s", exc_info=True)
    # Optionally: raise HTTPException(500, "Filter service unavailable")
```

---

## MEDIUM — Address in refactor

### [DEBT-001] Dead code: _run_spec_mapping_stage in pipeline.py
**File:** `backend/app/services/extraction/pipeline.py`
**Lines:** 111-166

**Problem:** This function imports `SpecMapper` but never calls it. It only 
checks `if q_dict.get("spec_point_ids")` (which is always False at pipeline 
time since spec_point_ids are assigned by the Celery task layer). It returns 
`(0, 0)` on every call. The real spec mapping is in the Celery task layer.

**Fix:** Delete this function. Remove Stage 10 call at line 370-376.

---

### [DEBT-002] builderStore.save() does nothing but reload
**File:** `frontend/src/store/builderStore.ts`
**Lines:** 165-186

**Problem:** `save()` doesn't save anything. It just calls `getPaper()` to 
reload. All mutations are already persisted immediately via the API. The `save` 
concept is misleading — there's nothing to "save" since changes go to the 
server on every action.

**Fix:** Either:
(a) Remove `save()` entirely and rename to `refresh()`, OR
(b) Implement a real draft/commit flow where mutations are batched locally 
    and `save()` commits them server-side

---

### [DEBT-003] isDirty flag is set everywhere but drives nothing
**File:** `frontend/src/store/builderStore.ts`

**Problem:** `isDirty: true` is set on every mutation but nothing reads it to 
trigger a save. The `useAutoSave` hook exists but it's unclear if it uses this 
flag. Dead state = confusion.

**Fix:** Either wire `isDirty` to the auto-save hook (if that's the intent), 
or remove `isDirty` from the store entirely.

---

### [DEBT-004] Stale "Phase N" comments throughout backend
**Files:** `app/api/admin.py`, `app/api/questions.py`, `app/main.py`, 
          many service files

**Problem:** Comments like "Phase 14 TODO: add authentication" are stale 
(auth is implemented). "Phase 3 endpoints" labels add noise without value.

**Fix:** Sweep and remove all Phase N labels. Auth TODOs should become 
`# AUDIT: auth enforced via require_role([...])` if the auth IS implemented.

---

### [DEBT-005] main.py: confusing dual collection router naming
**File:** `backend/app/main.py`
**Lines:** 109-124

**Problem:**
```python
from app.api.collections import router as collections_router        # named the same
from app.api.collections import collections_router as col_crud_router # shadowing
```
Two routers from the same file with confusing aliases. Hard to know what 
each covers without jumping to collections.py.

**Fix:** Name routers clearly at their definition site:
```python
from app.api.collections import favourites_router, collections_router
```

---

## LOW — Quality of life

### [QOL-001] Lazy imports in extraction pipeline stages
**File:** `backend/app/services/extraction/pipeline.py`

Each stage imports its dependency inside a try block. While this isolates 
import errors, it makes the module's dependency graph invisible to static 
analysis and IDE navigation.

**Fix:** Move to top-level imports with graceful fallback at call-site only 
if the module is optional (e.g. OCR dependencies).

---

### [QOL-002] builderStore.reorderSections does optimistic update then reloads
**File:** `frontend/src/store/builderStore.ts`
**Lines:** 238-255

The function does an optimistic update (correct) but then also calls `getPaper` 
indirectly. The optimistic update is overwritten by the reload. Pick one pattern.

---

### [QOL-003] App.tsx admin routes don't use nested routing
**File:** `frontend/src/App.tsx`
**Lines:** 323-334

Both `/admin` and `/admin/*` render `<AdminPage />`. AdminPage internally 
manages its own sub-routing. This works but means the URL doesn't reflect 
the admin sub-page. Acceptable for now, but note if deep-linking is needed.
