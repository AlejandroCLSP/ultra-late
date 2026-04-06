# Debug Audit Specification — 2026-04-04

**Project**: UK Exam Platform  
**Scope**: Full-stack audit (backend FastAPI + frontend React/TypeScript)  
**Auditor persona**: analyzer  
**Status**: Issues identified — NO fixes applied  

---

## Audit Methodology

Systematic scan of:
- All backend API routers and their service dependencies
- All frontend pages, their import/export patterns, and URL parameter handling
- Frontend service layer vs backend endpoint alignment
- Celery task registration and inclusion list
- Session token lifecycle (expiry enforcement)
- Critical config discrepancies (storage path defaults)
- Role comparison logic
- Type alignment between frontend types and backend Pydantic schemas

---

## Findings

### CRITICAL — C1: BuilderPage does not read URL parameter `paperId`

**File**: `frontend/src/pages/BuilderPage.tsx`  
**Lines**: 15–28

`BuilderPage` accepts `paperId` as a prop but is mounted in React Router routes `/builder` and `/builder/:paperId` **without passing the prop**. The component never calls `useParams()`, so `paperId` is always `undefined` at runtime. Navigating to `/builder/42` renders the builder with **no paper loaded** — silently fails.

- Root cause: Phase 7 page was written expecting prop-passing; Phase 8 wired it to React Router but did not update the component to call `useParams`.
- Observable symptom: `/builder/:paperId` URL loads an empty builder with no paper, no error. `loadPaper` is never called.

**Severity**: Critical — core paper-editing flow is broken for direct URL access and redirects from DraftsPage.

---

### CRITICAL — C2: `update_paper` in `paper_builder.py` — dead result variable, double DB fetch

**File**: `backend/app/api/paper_builder.py`  
**Lines**: 183–186

```python
updated = builder_service.update_paper_metadata(
    db, paper_id, **payload.model_dump(exclude_none=True)
)
return _paper_to_response(builder_service.get_paper(db, paper_id))
```

`updated` is assigned and immediately discarded. `get_paper` is then called a second time. If `update_paper_metadata` raises an error partway, the error is swallowed only if `get_paper` then succeeds — masking the failure. More critically, if `update_paper_metadata` returns `None` (e.g., paper not found during update), no 404 is raised and the stale `get_paper` result is returned, giving the caller the impression the update succeeded.

**Severity**: Critical — can silently return stale data after a failed update.

---

### CRITICAL — C3: Celery `extraction_tasks` module not registered in `celery_app.include`

**File**: `backend/app/tasks/celery_app.py`  
**Line**: 21

```python
include=["app.tasks.crawl_tasks", "app.tasks.batch_tasks"],
```

`app.tasks.extraction_tasks` is absent from the `include` list. Celery workers will not autodiscover `run_extraction_pipeline`, `extract_text`, `detect_boundaries`, `extract_images_task`, `extract_equations_task`, or `extract_tables_task`. Any `.delay()` or `.apply_async()` call to these tasks will fail with `NotRegistered` at runtime.

**Severity**: Critical — the entire PDF extraction pipeline is silently unroutable via Celery.

---

### CRITICAL — C4: Session token expiry not enforced

**File**: `backend/app/services/auth/auth_service.py`  
**Lines**: 145–167

`validate_session` checks only `UserSession.is_active`. The `UserSession` model has an `expires_at` column (nullable `DateTime`) but `validate_session` never checks it. Tokens set with an `expires_at` in the past are still accepted as valid.

```python
session = (
    db.query(UserSession)
    .filter(UserSession.token == token, UserSession.is_active.is_(True))
    .first()
)
```

No `expires_at` check is present. This means once issued, tokens are effectively immortal until explicitly logged out.

**Severity**: Critical — security vulnerability; stale tokens remain permanently valid.

---

### HIGH — H1: `DraftsPage` export mismatch — `export default` vs named import at call sites

**File**: `frontend/src/pages/DraftsPage.tsx`  
**Line**: 334

```
export default DraftsPage;
```

`App.tsx` line 39 correctly uses `import DraftsPage from "./pages/DraftsPage"` (default import) — this is **consistent** and not broken. However, the pattern diverges from all other pages (`CataloguePage`, `CollectionsPage`, `FavouritesPage`, `QuestionBrowserPage`, `ResourceDetailPage`, `LoginPage`, `RegisterPage`, `AdminPage`) which all use **named exports**. `BuilderPage` and `HeatmapPage` also use `export default`. This inconsistency was the root cause of the previously encountered white-screen bug (now resolved for `BuilderPage`) and remains a latent risk for future refactors — any developer adding another import of `DraftsPage` using the `{ DraftsPage }` named-import pattern will get `undefined` silently.

**Severity**: High — inconsistency creates ongoing white-screen risk on any future refactor.

---

### HIGH — H2: `storage_service.py` uses hardcoded `/exam-platform-data` as default, not `settings.DATA_ROOT`

**File**: `backend/app/services/storage_service.py`  
**Line**: 32

```python
DEFAULT_DATA_ROOT = "/exam-platform-data"
```

`config.py` defines `DATA_ROOT` defaulting to `~/exam-platform-data` (home directory). `storage_service.py` hardcodes an absolute root-level path `/exam-platform-data` (not the home-directory path) as its `DEFAULT_DATA_ROOT`. When `extraction_tasks.py` calls `get_pdf_path(resource)` without passing `data_root`, it uses the hardcoded value rather than the configured value. On a developer machine, `/exam-platform-data` may not exist, causing all PDF read/write operations to silently fail with `FileNotFoundError`.

**Severity**: High — PDF storage operations will fail on any machine where `/exam-platform-data` is not mounted.

---

### HIGH — H3: `fetchBankHeatmap` calls `/admin/coverage-heatmap` but the route is under the `/admin` router prefix — correct, but unauthenticated

**File**: `frontend/src/services/heatmap.ts`  
**Line**: 47

```ts
return api.get<HeatmapResponse>(`/admin/coverage-heatmap?${params.toString()}`);
```

Backend: `admin.py` registers the route at `/coverage-heatmap` under `router` with prefix `/admin`, resolving to `/api/admin/coverage-heatmap`. The URL is correct. However, the endpoint has **no authentication dependency** — it has no `Depends(get_current_user)` or `Depends(require_role(...))` at all, making bank-wide spec coverage data publicly accessible without a session token. This is inconsistent with the role model.

**Severity**: High — data exposure without authentication.

---

### HIGH — H4: `_assert_owner_or_admin` compares `.role` (str) against `.ADMINISTRATOR.value` (str) — fragile

**File**: `backend/app/api/paper_builder.py`  
**Lines**: 954–962

```python
if current_user.role == UserRole.ADMINISTRATOR.value:
    return
```

`current_user.role` is stored as a plain `str` in the DB (`"Administrator"`). Comparing to `UserRole.ADMINISTRATOR.value` (`"Administrator"`) works today, but is brittle. If the enum value changes, or if the DB contains a legacy value, the admin bypass silently fails — administrators are denied access to their own system. The existing `rbac.py` uses `_user_satisfies_role` which handles this correctly via set membership; `paper_builder.py` reimplements the check inline with a fragile string comparison.

**Severity**: High — inconsistent role enforcement pattern; silent failure risk.

---

### HIGH — H5: `logout` endpoint does not use the actual request token — deactivates the **most recent** session instead

**File**: `backend/app/api/auth.py`  
**Lines**: 191–200

```python
session = (
    db.query(UserSession)
    .filter_by(user_id=current_user.id, is_active=True)
    .order_by(UserSession.created_at.desc())
    .first()
)
```

The token used in the current request (which `get_current_user` already validated) is not extracted and targeted directly. Instead, the endpoint queries for the **most recently created active session** for the user. If the user has multiple active sessions (e.g., logged in on two devices), the wrong session may be deactivated.

**Severity**: High — incorrect session invalidation; logout may not invalidate the caller's session.

---

### HIGH — H6: `admin/dashboard` endpoint — `spec_mappings` review queue counts questions with `PENDING_REVIEW` status, not actual spec mapping review records

**File**: `backend/app/api/admin.py`  
**Lines**: 1830–1832

```python
spec_mapping_review_count = db.query(Question).filter(
    Question.review_status == ReviewStatus.PENDING_REVIEW.value
).count()
```

The `spec_mappings` count in the dashboard is querying the `Question` table for `PENDING_REVIEW` questions — but this is the same filter used for `question_review_count` (line 1826–1828), which filters on `extraction_confidence < 0.7`. The two counts are measuring overlapping but not identical things, and neither is actually counting spec mapping review records (which would require a `SpecificationPoint` or mapping join table query). The admin dashboard will show misleading counts.

**Severity**: High — misleading admin dashboard data; operators may miss backlogs.

---

### MEDIUM — M1: `celery_app.py` beat schedule references `app.tasks.crawl_tasks.run_board_crawl` — task name must match `@task(name=...)` decorator

**File**: `backend/app/tasks/celery_app.py`  
**Lines**: 38–57

Beat schedule entries reference `"app.tasks.crawl_tasks.run_board_crawl"`. This must match the Celery task `name=` parameter exactly. If `crawl_tasks.py` uses a different registered name, the beat schedule will fail silently. This should be verified.

**Severity**: Medium — beat schedule may silently not fire.

---

### MEDIUM — M2: `BatchStatus` frontend type vs `BatchStatusResponse` backend schema — field type mismatch on `progress`

**File**: `frontend/src/types/paper_build.ts` line 268  
**File**: `backend/app/schemas/paper_build.py` line 307

Backend: `progress: int` (0–100)  
Frontend: `progress: number`

This is not a breaking mismatch (TypeScript `number` accepts integers), but the backend schema comment says `0–100` while the frontend has no validation constraint. If a buggy task returns `progress > 100`, the frontend will silently render it. More significantly, `BatchStatus.status` on the frontend is typed as `'pending' | 'running' | 'complete' | 'failed'` but `BatchStatusResponse.status` on the backend is typed as plain `str` with no enum constraint. A typo in backend task code (e.g., `"completed"`) would be accepted by the backend but silently mismatched against the frontend's union type.

**Severity**: Medium — type contract not enforced; status string divergence would be invisible.

---

### MEDIUM — M3: `useKeyboardShortcuts` returns `openHelp` but `AppContent` does not use it — `onAction` callback does nothing

**File**: `frontend/src/App.tsx`  
**Lines**: 132–135

```tsx
const { isHelpOpen, closeHelp } = useKeyboardShortcuts({
  context: "global",
  onAction: () => {},
});
```

`onAction` is an empty no-op. The hook fires keyboard shortcuts and calls `onAction` with the action string, but in the global context the callback does nothing. Any keyboard shortcut registered in `"global"` context (other than `SHOW_HELP`) will silently fire and be ignored. This is likely intentional for the root layout, but if any global shortcut is added (e.g., `Ctrl+K` search), it will appear to do nothing from the app root.

**Severity**: Medium — silent shortcut no-ops; potential feature regression.

---

### MEDIUM — M4: `HeatmapPage` receives `initialPaperId` as a prop but is mounted in React Router with no prop — URL query param `?paper_id=N` never read

**File**: `frontend/src/pages/HeatmapPage.tsx`  
**Lines**: 190–200  
**File**: `frontend/src/App.tsx`  
**Line**: 229

```tsx
<HeatmapPage />
```

`HeatmapPage` documents "Route: /heatmap?paper_id=N (paper-specific)" but is mounted with no props. `initialPaperId` will always be `undefined`. The `useSearchParams` hook is not used. Users who navigate to `/heatmap?paper_id=5` will see the form pre-filled with nothing instead of the paper ID.

**Severity**: Medium — documented feature does not work; paper-specific heatmap from URL is silently broken.

---

### MEDIUM — M5: `AuthTokenResponse` frontend type expects `token` field, but logout endpoint uses `message`-based response with no token returned

**File**: `frontend/src/types/user.ts`  
**Lines**: 17–22  
**File**: `frontend/src/services/auth.ts`  
**Line**: 15

The `logout` service method returns `Promise<{ message: string }>` — correct for the backend. However `authStore.ts` line 79 calls `await authService.logout()` and discards the result, then clears local state. This is correct. No bug here — this is noted as confirmed-safe.

---

### MEDIUM — M6: `paper_builder.py` imports `_DuplicateCheckRequest` class with no `question_id` body (dead code left inline)

**File**: `backend/app/api/paper_builder.py`  
**Lines**: 485–487

```python
class _DuplicateCheckRequest:
    """Request body for duplicate check (defined inline to avoid schema file bloat)."""
    question_id: int
```

This class is a plain Python class (not a Pydantic `BaseModel`) with a type annotation but no constructor. It is never used — `DuplicateCheckRequest` (the actual Pydantic model at line 493) is used instead. `_DuplicateCheckRequest` is dead code that will be silently ignored, but creates confusion and could cause issues if someone mistakenly uses it as a FastAPI body type.

**Severity**: Medium — dead class creates confusion; not a runtime error but a maintainability trap.

---

### MEDIUM — M7: `admin/dashboard` — `question_review_count` and `spec_mapping_review_count` query the same table with different filters, but the admin frontend treats them as distinct metrics

**File**: `backend/app/api/admin.py`  
**Lines**: 1822–1832  
**File**: `frontend/src/pages/AdminPage.tsx`  
**Lines**: 39–47

`resource_review_count` uses `metadata_confidence < 0.7` (not the `ReviewStatus` enum). `question_review_count` uses `extraction_confidence < 0.7`. `spec_mapping_review_count` uses `ReviewStatus.PENDING_REVIEW`. These are inconsistent filtering strategies. Questions can have low extraction confidence AND `PENDING_REVIEW` status, causing them to be counted in both `question_review_count` and `spec_mapping_review_count`, inflating dashboard numbers.

**Severity**: Medium — double-counting in admin dashboard.

---

## Summary Table

| ID | Severity | Area | Description |
|----|----------|------|-------------|
| C1 | Critical | Frontend | `BuilderPage` never calls `useParams()` — URL `:paperId` is never read |
| C2 | Critical | Backend | `update_paper` discards `updated` result, silently returns stale data on failure |
| C3 | Critical | Backend | `extraction_tasks` not in Celery `include` list — all extraction tasks unregistered |
| C4 | Critical | Backend | Session token `expires_at` never checked — tokens are immortal |
| H1 | High | Frontend | `DraftsPage`/`BuilderPage`/`HeatmapPage` use `export default` vs named exports — latent white-screen risk |
| H2 | High | Backend | `storage_service.py` hardcodes `/exam-platform-data` instead of `settings.DATA_ROOT` |
| H3 | High | Backend | `/admin/coverage-heatmap` has no authentication dependency |
| H4 | High | Backend | `_assert_owner_or_admin` uses fragile inline string comparison instead of `rbac` helper |
| H5 | High | Backend | `logout` deactivates most-recent session instead of the caller's token |
| H6 | High | Backend | `spec_mappings` dashboard count queries wrong table/filter |
| M1 | Medium | Backend | Celery beat schedule task names may not match registered `name=` on task decorators |
| M2 | Medium | Frontend/Backend | `BatchStatus.status` is untyped str on backend; union type on frontend — silent mismatch risk |
| M3 | Medium | Frontend | Global `onAction` in `AppContent` is a no-op — all global shortcuts except `SHOW_HELP` silently ignored |
| M4 | Medium | Frontend | `HeatmapPage` prop `initialPaperId` never populated from URL query param |
| M5 | Medium | — | Confirmed safe — noted for completeness |
| M6 | Medium | Backend | Dead class `_DuplicateCheckRequest` in `paper_builder.py` |
| M7 | Medium | Backend | Admin dashboard double-counts questions across review queue metrics |
