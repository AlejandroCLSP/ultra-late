# Debug Audit Fix Tasks -- 2026-04-04

**Project**: UK Exam Platform
**Source**: `spec/20260404-debug-audit/spec.md` + `spec/20260404-debug-audit/plan.md`
**Status**: Completed (2026-04-04)
**Total tasks**: 16 (4 Critical, 6 High, 6 Medium)

---

## Task Index

| Task | Severity | Summary | File(s) | Parallel |
|------|----------|---------|---------|----------|
| T001 | Critical | Fix BuilderPage to read `paperId` from URL via `useParams` | `frontend/src/pages/BuilderPage.tsx` | [x] |
| T002 | Critical | Fix `update_paper` endpoint to use and validate the update result | `backend/app/api/paper_builder.py` | [x] |
| T003 | Critical | Register `extraction_tasks` module in Celery include list | `backend/app/tasks/celery_app.py` | [x] |
| T004 | Critical | Enforce `expires_at` in session token validation | `backend/app/services/auth/auth_service.py` | [x] |
| T005 | High | Standardise page exports: add named exports alongside defaults | `frontend/src/pages/BuilderPage.tsx`, `DraftsPage.tsx`, `HeatmapPage.tsx` | [x] |
| T006 | High | Replace hardcoded `/exam-platform-data` with `settings.DATA_ROOT` | `backend/app/services/storage_service.py` | [x] |
| T007 | High | Add authentication guard to `/admin/coverage-heatmap` endpoint | `backend/app/api/admin.py` | [x] |
| T008 | High | Replace fragile inline role string comparison with set-based check | `backend/app/api/paper_builder.py` | [x] |
| T009 | High | Fix logout to deactivate the caller's specific session token | `backend/app/api/auth.py` | [x] |
| T010 | High | Fix `spec_mappings` review count in admin dashboard | `backend/app/api/admin.py` | [x] |
| T011 | Medium | Verify Celery beat schedule task names match registered names | `backend/app/tasks/celery_app.py`, `crawl_tasks.py` | [x] |
| T012 | Medium | Constrain `BatchStatusResponse.status` to a Literal type | `backend/app/schemas/paper_build.py` | [x] |
| T013 | Medium | Wire `onAction` callback in global keyboard shortcut handler | `frontend/src/App.tsx` | [x] |
| T014 | Medium | Read `?paper_id` URL query param in HeatmapPage | `frontend/src/pages/HeatmapPage.tsx` | [x] |
| T015 | Medium | Remove dead `_DuplicateCheckRequest` class | `backend/app/api/paper_builder.py` | [x] |
| T016 | Medium | Fix admin dashboard double-counting of review queue metrics | `backend/app/api/admin.py` | [x] |

---

## Phase 1 -- Critical Fixes

These tasks must be completed first. They address app-breaking and security-critical defects.

---

### T001: Fix BuilderPage to read `paperId` from URL via `useParams`

**Severity**: Critical (C1)
**File**: `frontend/src/pages/BuilderPage.tsx`
**Lines affected**: 11, 15--28, 57

**Problem**: `BuilderPage` accepts `paperId` as a React prop but is mounted at `/builder/:paperId` via React Router with no props passed (`<BuilderPage />` in App.tsx). The component never calls `useParams()`, so `paperId` is always `undefined`. Navigating to `/builder/42` renders an empty builder with no paper loaded and no error.

**Fix steps**:
1. Add `useParams` to the `react-router-dom` import:
   ```tsx
   import { useParams } from "react-router-dom";
   ```
2. Inside the component body (line 20), read the URL param:
   ```tsx
   const { paperId: paperIdParam } = useParams<{ paperId: string }>();
   const resolvedPaperId = paperIdParam ? Number(paperIdParam) : paperId;
   ```
   This preserves backward compatibility with the prop while preferring the URL param.
3. Update the `useEffect` to use `resolvedPaperId`:
   ```tsx
   useEffect(() => {
     if (resolvedPaperId) {
       loadPaper(resolvedPaperId);
     }
   }, [resolvedPaperId, loadPaper]);
   ```

**Verification**:
- Navigate to `/builder/1` directly in browser -- paper with id 1 loads.
- Navigate to `/builder` -- empty builder renders with no error.
- Click a paper on DraftsPage that redirects to `/builder/{id}` -- paper loads correctly.
- Run `tsc --noEmit` -- no type errors.

---

### T002: Fix `update_paper` endpoint -- check and use `updated` return value [P]

**Severity**: Critical (C2)
**File**: `backend/app/api/paper_builder.py`
**Lines affected**: 183--186

**Problem**: The `updated` variable from `builder_service.update_paper_metadata()` is assigned but immediately discarded. A second `get_paper()` call is made instead, which can return stale data if the update failed silently. If `update_paper_metadata` returns `None` (paper deleted between checks), no 404 is raised.

**Fix steps**:
1. Replace lines 183--186 with:
   ```python
   updated = builder_service.update_paper_metadata(
       db, paper_id, **payload.model_dump(exclude_none=True)
   )
   if updated is None:
       raise HTTPException(status_code=404, detail=f"Paper {paper_id} could not be updated.")
   return _paper_to_response(updated)
   ```
2. Remove the redundant `builder_service.get_paper(db, paper_id)` call on the return line.

**Verification**:
- `PUT /api/builder/papers/{id}` with valid payload returns updated data reflecting the change.
- `PUT /api/builder/papers/{nonexistent_id}` returns 404.
- Confirm no double DB query in logs for a single update request.

---

### T003: Register `extraction_tasks` module in Celery include list [P]

**Severity**: Critical (C3)
**File**: `backend/app/tasks/celery_app.py`
**Line affected**: 20

**Problem**: `app.tasks.extraction_tasks` is absent from the Celery `include` list. All extraction tasks (`extraction.run_pipeline`, `extraction.extract_text`, `extraction.detect_boundaries`, `extraction.extract_images`, `extraction.extract_equations`, `extraction.extract_tables`) are unregistered. Any `.delay()` or `.apply_async()` call to these tasks fails with `NotRegistered` at runtime.

**Fix steps**:
1. On line 20, add `"app.tasks.extraction_tasks"` to the include list:
   ```python
   include=[
       "app.tasks.crawl_tasks",
       "app.tasks.batch_tasks",
       "app.tasks.extraction_tasks",
   ],
   ```

**Verification**:
- Start Celery worker: `celery -A app.tasks.celery_app worker --loglevel=info`
- Run: `celery -A app.tasks.celery_app inspect registered`
- Confirm `extraction.run_pipeline`, `extraction.extract_text`, `extraction.detect_boundaries`, `extraction.extract_images`, `extraction.extract_equations`, and `extraction.extract_tables` all appear in the registered task list.

---

### T004: Enforce `expires_at` in session token validation [P]

**Severity**: Critical (C4)
**File**: `backend/app/services/auth/auth_service.py`
**Lines affected**: 130--134, 145--167

**Problem**: `validate_session` checks only `UserSession.is_active` but never checks `UserSession.expires_at`. Tokens with `expires_at` in the past are accepted as valid. Additionally, `login()` creates sessions without setting `expires_at`, so all tokens are effectively immortal.

**Fix steps**:
1. In `login()` (around line 132), set `expires_at` when creating the session:
   ```python
   from datetime import datetime, timedelta, timezone

   session = UserSession(
       user_id=user.id,
       token=token,
       expires_at=datetime.now(timezone.utc) + timedelta(days=30),
   )
   ```
2. In `validate_session()` (after line 159, where `session is not None` is confirmed), add an expiry check:
   ```python
   from datetime import datetime, timezone

   if session.expires_at is not None and session.expires_at < datetime.now(timezone.utc):
       session.is_active = False
       db.commit()
       return None
   ```
   Note: also deactivates the expired session as a cleanup side effect.
3. Ensure `datetime` and `timezone` imports are at the top of the file.

**Verification**:
- Create a session with `expires_at` set to 1 minute in the past. Call `validate_session` with its token -- returns `None`.
- Create a session with `expires_at = None` (legacy). Call `validate_session` -- returns the user (backward compatible).
- Create a session with `expires_at` 30 days in the future. Call `validate_session` -- returns the user.
- Login via `/api/auth/login` and inspect the DB row -- `expires_at` is set to ~30 days from now.

---

## Phase 2 -- High Severity Fixes

These tasks address security holes, data integrity issues, and latent white-screen risks. They can be executed after (or in parallel with the [P]-marked) Critical fixes.

---

### T005: Standardise page exports -- add named exports alongside defaults

**Severity**: High (H1)
**Files**:
- `frontend/src/pages/BuilderPage.tsx` (line 58)
- `frontend/src/pages/DraftsPage.tsx` (line 334)
- `frontend/src/pages/HeatmapPage.tsx` (line 338)

**Problem**: These three pages use `export default` while all other pages use named exports. This inconsistency is a latent white-screen risk: any developer importing with `{ DraftsPage }` (named import syntax) gets `undefined` silently.

**Dependency**: T001 must be completed first (modifies BuilderPage.tsx).

**Fix steps**:
1. In `BuilderPage.tsx`, replace:
   ```tsx
   export default BuilderPage;
   ```
   with:
   ```tsx
   export { BuilderPage };
   export default BuilderPage;
   ```
2. In `DraftsPage.tsx`, replace:
   ```tsx
   export default DraftsPage;
   ```
   with:
   ```tsx
   export { DraftsPage };
   export default DraftsPage;
   ```
3. In `HeatmapPage.tsx`, replace:
   ```tsx
   export default HeatmapPage;
   ```
   with:
   ```tsx
   export { HeatmapPage };
   export default HeatmapPage;
   ```
4. Do NOT change `App.tsx` imports -- the existing default imports continue to work.

**Verification**:
- `tsc --noEmit` passes with no errors.
- Both `import DraftsPage from "./pages/DraftsPage"` and `import { DraftsPage } from "./pages/DraftsPage"` resolve correctly.
- App renders all three pages as before.

---

### T006: Replace hardcoded `/exam-platform-data` with `settings.DATA_ROOT` [P]

**Severity**: High (H2)
**File**: `backend/app/services/storage_service.py`
**Line affected**: 32

**Problem**: `DEFAULT_DATA_ROOT` is hardcoded to the absolute path `/exam-platform-data` (root-level), while `config.py` defines `DATA_ROOT` defaulting to `~/exam-platform-data` (home directory). Functions that rely on `DEFAULT_DATA_ROOT` (e.g., `get_pdf_path`, `store_pdf`) fail with `FileNotFoundError` on any machine where `/exam-platform-data` is not mounted.

**Fix steps**:
1. Replace line 32:
   ```python
   DEFAULT_DATA_ROOT = "/exam-platform-data"
   ```
   with a lazy-resolution approach using `None` as sentinel:
   ```python
   DEFAULT_DATA_ROOT: str | None = None  # Resolved from settings at call time
   ```
2. In each function that uses `DEFAULT_DATA_ROOT` as a default parameter (`store_pdf`, `get_pdf_path`, `archive_old_version`, `get_storage_stats`), change the default from `DEFAULT_DATA_ROOT` to `None` and resolve inside the function body:
   ```python
   def get_pdf_path(resource: "Resource", data_root: str | None = None) -> str:
       if data_root is None:
           from app.config import get_settings
           data_root = get_settings().DATA_ROOT
       ...
   ```
3. Apply the same pattern to `store_pdf`, `archive_old_version`, and `get_storage_stats`.

**Verification**:
- Set `DATA_ROOT=~/my-custom-path` in `.env`. Call `get_pdf_path(resource)` without passing `data_root`. Confirm it uses `~/my-custom-path`.
- Unset `DATA_ROOT`. Call `get_pdf_path(resource)`. Confirm it uses the settings default (`~/exam-platform-data`), not `/exam-platform-data`.
- Existing call sites that pass `data_root` explicitly are unaffected.

---

### T007: Add authentication guard to `/admin/coverage-heatmap` endpoint [P]

**Severity**: High (H3)
**File**: `backend/app/api/admin.py`
**Lines affected**: 948--953

**Problem**: The `/admin/coverage-heatmap` endpoint has no authentication dependency (`Depends(get_current_user)` or `Depends(require_role(...))`). Bank-wide spec coverage data is publicly accessible without a session token. The entire admin router currently has no auth guards.

**Fix steps**:
1. Add the required imports at the top of `admin.py` (if not already present):
   ```python
   from app.services.auth.rbac import get_current_user, require_role
   from app.models import UserRole
   from app.models.user import User
   ```
2. Add an authentication dependency to the `bank_coverage_heatmap` function signature:
   ```python
   def bank_coverage_heatmap(
       board: str = Query(..., description="ExamBoard value, e.g. 'AQA'"),
       subject: str = Query(..., description="Subject name, e.g. 'Economics'"),
       level: str = Query(..., description="QualificationLevel value, e.g. 'A_Level'"),
       current_user: User = Depends(require_role([UserRole.ADMINISTRATOR])),
       db: Session = Depends(get_db),
   ) -> HeatmapResponse:
   ```

**Verification**:
- Unauthenticated `GET /api/admin/coverage-heatmap?board=AQA&subject=Economics&level=A_Level` returns 401.
- Authenticated request with non-admin role returns 403.
- Authenticated admin request returns 200 with heatmap data.

---

### T008: Replace fragile inline role string comparison with set-based check [P]

**Severity**: High (H4)
**File**: `backend/app/api/paper_builder.py`
**Lines affected**: 954--957

**Problem**: `_assert_owner_or_admin` compares `current_user.role == UserRole.ADMINISTRATOR.value` using direct string equality. This is brittle -- if the enum value changes or the DB contains a legacy value, the admin bypass silently fails. The canonical pattern in `rbac.py` uses `_user_satisfies_role` with set membership.

**Fix steps**:
1. Replace the inline comparison in `_assert_owner_or_admin` (line 956):
   ```python
   if current_user.role == UserRole.ADMINISTRATOR.value:
       return
   ```
   with a set-based membership check:
   ```python
   if current_user.role in {UserRole.ADMINISTRATOR.value}:
       return
   ```
   Or, for full alignment with `rbac.py`, import and use the helper:
   ```python
   from app.services.auth.rbac import _user_satisfies_role
   
   def _assert_owner_or_admin(paper, current_user: User) -> None:
       """Raise 403 if the user does not own the paper and is not an admin."""
       if _user_satisfies_role(current_user.role, {UserRole.ADMINISTRATOR.value}):
           return
       if paper.created_by is not None and paper.created_by != current_user.id:
           raise HTTPException(
               status_code=status.HTTP_403_FORBIDDEN,
               detail="You do not have permission to modify this paper.",
           )
   ```

**Verification**:
- Admin user can access and modify any paper (not 403).
- Non-admin, non-owner user gets 403.
- Paper owner gets 200.
- No regression in any paper builder endpoint that calls `_assert_owner_or_admin`.

---

### T009: Fix logout to deactivate the caller's specific session token [P]

**Severity**: High (H5)
**File**: `backend/app/api/auth.py`
**Lines affected**: 179--203

**Problem**: The `do_logout` endpoint queries for the most recently created active session for the user instead of targeting the specific token from the request's `Authorization` header. If the user has multiple active sessions, the wrong session may be deactivated. Notably, the service layer already has a correct `logout(token, db)` function in `auth_service.py` that is imported but not used.

**Fix steps**:
1. The `auth_service.logout(token, db)` function (line 175--188 of `auth_service.py`) already correctly targets a session by token. The API endpoint just needs to extract the token and call it.
2. Replace the inline session deactivation logic in `do_logout` (lines 191--200) with:
   ```python
   from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

   _bearer = HTTPBearer(auto_error=False)

   @router.post(
       "/logout",
       response_model=MessageResponse,
       summary="Logout and invalidate session",
   )
   def do_logout(
       credentials: HTTPAuthorizationCredentials = Depends(_bearer),
       current_user: User = Depends(get_current_user),
       db: Session = Depends(get_db),
   ) -> MessageResponse:
       """Invalidate the current session token."""
       token = credentials.credentials
       logout(token, db)
       logger.info("User id=%s logged out", current_user.id)
       return MessageResponse(message="Logged out successfully.")
   ```
3. Remove the inline `from app.models.user import UserSession` import and the manual session query.

**Verification**:
- User with two active sessions logs out using token A. Token A's session is deactivated. Token B's session remains active and valid.
- After logout, re-using the same token returns 401.
- `auth_service.logout` is now the single code path for session invalidation.

---

### T010: Fix `spec_mappings` review count in admin dashboard [P]

**Severity**: High (H6)
**File**: `backend/app/api/admin.py`
**Lines affected**: 1830--1832

**Problem**: `spec_mapping_review_count` queries `Question` with `ReviewStatus.PENDING_REVIEW` status, which overlaps with `question_review_count` (which filters on `extraction_confidence < 0.7`). These are not measuring distinct things, and neither actually counts spec mapping review records.

**Fix steps**:
1. Define what "spec mapping review" means. Based on the data model, a question needing spec mapping review is one where:
   - `spec_point_codes` is empty/null (no spec mapping assigned), AND
   - `extraction_confidence >= 0.7` (not already in the extraction review queue)
2. Replace the `spec_mapping_review_count` query (lines 1830--1832):
   ```python
   from sqlalchemy import or_

   spec_mapping_review_count = db.query(Question).filter(
       Question.extraction_confidence >= 0.7,
       or_(
           Question.review_status == ReviewStatus.PENDING_REVIEW.value,
           Question.spec_point_codes.is_(None),
           Question.spec_point_codes == "",
       )
   ).count()
   ```
   Note: The exact filter depends on the data model for spec mappings. If a `SpecificationMapping` join table exists, use a LEFT JOIN + IS NULL pattern instead.
3. Add a comment explaining the filter rationale to prevent future confusion.

**Verification**:
- Create a question with `extraction_confidence < 0.7` and `PENDING_REVIEW` status. It appears in `question_review_count` only.
- Create a question with `extraction_confidence >= 0.7` and empty `spec_point_codes`. It appears in `spec_mapping_review_count` only.
- No question appears in both counts simultaneously.
- Dashboard displays distinct, non-overlapping numbers.

---

## Phase 3 -- Medium Severity Fixes

These tasks address polish items, type safety improvements, dead code, and latent feature regressions. They can be executed after Phase 1 and Phase 2, or in parallel where marked [P].

---

### T011: Verify Celery beat schedule task names match registered names

**Severity**: Medium (M1)
**Files**:
- `backend/app/tasks/celery_app.py` (lines 36--57)
- `backend/app/tasks/crawl_tasks.py`

**Problem**: Beat schedule entries reference `"app.tasks.crawl_tasks.run_board_crawl"`. If the `@celery_app.task(name=...)` decorator on `run_board_crawl` uses a different name, the beat schedule silently fails.

**Analysis from source**: The `crawl_tasks.py` decorator uses `name="app.tasks.crawl_tasks.run_board_crawl"` (confirmed at line 293). The beat schedule entries at lines 38, 43, 48, 53 of `celery_app.py` reference this exact string. **The names match -- no code change is required.**

**Fix steps**:
1. No code change needed. Names are verified to match.
2. Add a comment in `celery_app.py` above the beat schedule for future maintainers:
   ```python
   # Beat schedule: periodic crawls
   # IMPORTANT: "task" strings must match the name= parameter in @celery_app.task decorators.
   # crawl_tasks.run_board_crawl -> name="app.tasks.crawl_tasks.run_board_crawl"
   ```

**Verification**:
- `celery -A app.tasks.celery_app inspect registered` shows `app.tasks.crawl_tasks.run_board_crawl`.
- Start beat scheduler and confirm tasks fire on schedule without `NotRegistered` errors.

---

### T012: Constrain `BatchStatusResponse.status` to a Literal type [P]

**Severity**: Medium (M2)
**File**: `backend/app/schemas/paper_build.py`
**Line affected**: 307

**Problem**: `BatchStatusResponse.status` is typed as plain `str` with no constraint. The frontend expects `'pending' | 'running' | 'complete' | 'failed'`. A backend typo (e.g., `"completed"`) would be silently accepted by the backend but mismatch the frontend union type.

**Fix steps**:
1. Replace `status: str` on line 307 with a `Literal` constraint:
   ```python
   from typing import Literal

   class BatchStatusResponse(BaseModel):
       """Status of an async batch generation task."""
       task_id: str
       status: Literal["pending", "running", "complete", "failed"]
       progress: int  # 0-100
       papers_generated: int
       total_requested: int
       paper_ids: list[int]
       error: Optional[str] = None
   ```
2. Verify all backend code that sets `status` uses one of the four allowed values. Check `batch_generator.py` and `batch_tasks.py` for any status string assignments.

**Verification**:
- Attempt to create a `BatchStatusResponse(status="completed", ...)` -- Pydantic raises a `ValidationError`.
- Valid statuses (`"pending"`, `"running"`, `"complete"`, `"failed"`) are accepted.
- Existing batch workflow continues to work without validation errors.

---

### T013: Wire `onAction` callback in global keyboard shortcut handler [P]

**Severity**: Medium (M3)
**File**: `frontend/src/App.tsx`
**Lines affected**: 132--135

**Problem**: `onAction` is an empty no-op (`() => {}`). Any global keyboard shortcut (other than `SHOW_HELP`, which is handled internally by the hook) fires and is silently ignored.

**Fix steps**:
1. Replace the empty `onAction` with a handler that at minimum logs unhandled actions in development:
   ```tsx
   const { isHelpOpen, closeHelp } = useKeyboardShortcuts({
     context: "global",
     onAction: (action: string) => {
       if (import.meta.env.DEV) {
         console.warn(`[KeyboardShortcuts] Unhandled global action: ${action}`);
       }
     },
   });
   ```
2. If specific global actions should be wired (e.g., `SEARCH` -> focus search bar), implement those in the handler as a switch/case or action map.

**Verification**:
- In development mode, press a global shortcut key. Console shows `[KeyboardShortcuts] Unhandled global action: <action_name>`.
- In production build, no console output for unhandled actions.
- `?` key still opens help overlay as before.

---

### T014: Read `?paper_id` URL query param in HeatmapPage [P]

**Severity**: Medium (M4)
**File**: `frontend/src/pages/HeatmapPage.tsx`
**Lines affected**: 190--202

**Problem**: `HeatmapPage` documents "Route: /heatmap?paper_id=N (paper-specific)" but is mounted with no props in `App.tsx` (`<HeatmapPage />`). `initialPaperId` is always `undefined`. The `useSearchParams` hook is not used. Navigating to `/heatmap?paper_id=5` shows an empty form instead of pre-filling the paper ID.

**Fix steps**:
1. Import `useSearchParams` from `react-router-dom`:
   ```tsx
   import { useSearchParams } from "react-router-dom";
   ```
2. Inside the component, read the query param:
   ```tsx
   const [searchParams] = useSearchParams();
   const paperIdFromUrl = searchParams.get("paper_id");
   ```
3. Use it to initialize `paperId` state (around line 200--202):
   ```tsx
   const [paperId, setPaperId] = useState(
     paperIdFromUrl ?? (initialPaperId ? String(initialPaperId) : ""),
   );
   ```

**Verification**:
- Navigate to `/heatmap?paper_id=5`. The paper ID field is pre-filled with `5`.
- Navigate to `/heatmap` (no query param). Paper ID field is empty.
- The prop `initialPaperId` still works if passed directly (backward compatible).

---

### T015: Remove dead `_DuplicateCheckRequest` class [P]

**Severity**: Medium (M6)
**File**: `backend/app/api/paper_builder.py`
**Lines affected**: 485--487

**Problem**: `_DuplicateCheckRequest` is a plain Python class (not a Pydantic `BaseModel`) with a type annotation but no constructor. It is never used -- `DuplicateCheckRequest` (the actual Pydantic model at line 493) is used instead. Dead code that creates confusion.

**Fix steps**:
1. Delete lines 485--487:
   ```python
   class _DuplicateCheckRequest:
       """Request body for duplicate check (defined inline to avoid schema file bloat)."""
       question_id: int
   ```
2. Verify no references to `_DuplicateCheckRequest` remain in the codebase (grep for the name).

**Verification**:
- `grep -r "_DuplicateCheckRequest" backend/` returns no results.
- `POST /api/builder/papers/{id}/check-duplicate` still works using `DuplicateCheckRequest`.
- No import errors on application startup.

---

### T016: Fix admin dashboard double-counting of review queue metrics

**Severity**: Medium (M7)
**File**: `backend/app/api/admin.py`
**Lines affected**: 1822--1832

**Dependency**: T010 must be completed first (they modify the same lines).

**Problem**: `resource_review_count`, `question_review_count`, and `spec_mapping_review_count` use inconsistent filtering strategies. Questions can appear in both `question_review_count` (based on `extraction_confidence < 0.7`) and `spec_mapping_review_count` (based on `ReviewStatus.PENDING_REVIEW`), inflating dashboard totals.

**Fix steps**:
1. After T010 is applied, ensure the three counts are defined with mutually exclusive filters:
   - `resource_review_count`: Resources with `metadata_confidence < 0.7` (unchanged).
   - `question_review_count`: Questions with `extraction_confidence < 0.7` (extraction quality issues).
   - `spec_mapping_review_count`: Questions with `extraction_confidence >= 0.7` AND spec mapping pending (per T010 definition).
2. Add inline comments explaining each filter's purpose:
   ```python
   # Resources needing metadata review (low confidence from crawler)
   resource_review_count = db.query(Resource).filter(
       Resource.metadata_confidence < 0.7
   ).count()

   # Questions needing extraction review (low extraction quality)
   question_review_count = db.query(Question).filter(
       Question.extraction_confidence < 0.7
   ).count()

   # Questions needing spec mapping review (extraction OK, but mapping incomplete)
   spec_mapping_review_count = db.query(Question).filter(
       Question.extraction_confidence >= 0.7,
       or_(
           Question.spec_point_codes.is_(None),
           Question.spec_point_codes == "",
       )
   ).count()
   ```

**Verification**:
- Create test data covering all permutations:
  - Low extraction confidence + no spec mapping -> appears in `question_review_count` only.
  - High extraction confidence + no spec mapping -> appears in `spec_mapping_review_count` only.
  - High extraction confidence + valid spec mapping -> appears in neither review count.
- Dashboard totals do not overlap.

---

## Dependencies Graph

```
T001 ──> T005  (T005 modifies BuilderPage.tsx, which T001 also modifies)
T010 ──> T016  (T016 refines the same dashboard queries as T010)
T011       (depends on T003 being done first -- extraction tasks must be registered to verify beat)

All other tasks are independent and can run in parallel.
```

## Parallel Execution Guide

**Maximum parallelism (Phase 1)**:
- T001 runs alone (frontend, blocks T005)
- T002, T003, T004 can all run in parallel (different backend files)

**Maximum parallelism (Phase 2)**:
- T005 (after T001 completes)
- T006, T007, T008, T009, T010 can all run in parallel (different files/functions)

**Maximum parallelism (Phase 3)**:
- T011 (verify only, after T003)
- T012, T013, T014, T015 can all run in parallel
- T016 (after T010 completes)

## Post-Fix Verification Checklist

- [x] C1 (T001): Navigate to `/builder/1` -- paper loads from URL
- [x] C2 (T002): PUT paper update returns fresh data; failed update returns 404
- [x] C3 (T003): `celery inspect registered` lists all extraction tasks
- [x] C4 (T004): Expired token returns `None` from `validate_session`; new sessions have `expires_at` set
- [x] H1 (T005): `tsc --noEmit` passes; named imports work for all three pages
- [x] H2 (T006): PDF operations use `DATA_ROOT` from config, not `/exam-platform-data`
- [x] H3 (T007): Unauthenticated GET to `/api/admin/coverage-heatmap` returns 401
- [x] H4 (T008): Admin can modify any paper; non-admin non-owner gets 403
- [x] H5 (T009): Logout deactivates exactly the calling session token
- [x] H6 (T010): Dashboard `spec_mappings` count is accurate and non-overlapping
- [x] M1 (T011): Beat schedule task names verified to match registered names
- [x] M2 (T012): Backend rejects invalid batch status strings
- [x] M3 (T013): Unhandled global shortcuts logged in dev mode
- [x] M4 (T014): `/heatmap?paper_id=5` pre-fills paper ID in form
- [x] M6 (T015): `_DuplicateCheckRequest` class deleted; no references remain
- [x] M7 (T016): Dashboard review queue counts are mutually exclusive
