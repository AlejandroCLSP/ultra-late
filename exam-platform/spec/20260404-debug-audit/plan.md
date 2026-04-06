# Debug Plan — 2026-04-04

**Project**: UK Exam Platform  
**Companion spec**: `spec/20260404-debug-audit/spec.md`  
**Total issues**: 4 Critical, 5 High, 6 Medium (M5 confirmed safe)  
**Strategy**: Fix Criticals first (app-breaking), then Highs (data integrity + security), then Mediums (polish + latent risk)

---

## Execution Order

Issues are sequenced by blast radius and inter-dependency. Each task is independently executable unless noted.

---

### Phase 1 — Critical Fixes (execute first, unblocks QA)

---

#### TASK-C1: Fix `BuilderPage` URL parameter reading

**Issue**: C1  
**File**: `frontend/src/pages/BuilderPage.tsx`

**What to investigate**:
1. Confirm `useParams` is not called anywhere in the file.
2. Confirm `App.tsx` mounts `<BuilderPage />` at `/builder/:paperId` with no props.
3. Confirm `DraftsPage` uses `window.location.href = /builder/${paper.id}` — this redirect would hit the broken route.

**What the fix needs to do**:
- Import `useParams` from `react-router-dom`.
- Read `paperId` from the URL param: `const { paperId } = useParams<{ paperId: string }>()`.
- Convert to number: `const paperIdNum = paperId ? Number(paperId) : undefined`.
- Use `paperIdNum` instead of the prop (or remove the prop entirely if no longer needed externally).
- Ensure `useEffect` dependency array uses `paperIdNum`.

**Test to verify**: Navigate to `/builder/1` directly in browser — paper should load. Navigate to `/builder` — empty builder renders (no error).

---

#### TASK-C2: Fix `update_paper` endpoint — check and use `updated` return value

**Issue**: C2  
**File**: `backend/app/api/paper_builder.py` lines 183–186

**What to investigate**:
1. Read `builder_service.update_paper_metadata` signature — confirm it returns the updated paper or `None`.
2. Check whether `None` is possible (e.g., paper deleted between the 404 check and the update call).

**What the fix needs to do**:
- Check the return value of `update_paper_metadata`.
- If it can return `None`, raise a 404.
- Return `_paper_to_response(updated)` instead of calling `get_paper` again.
- Remove the duplicate `get_paper` call.

**Test to verify**: PUT to `/api/builder/papers/{id}` with valid payload returns updated paper. Simulate a deleted-paper edge case if possible.

---

#### TASK-C3: Register `extraction_tasks` in Celery `include` list

**Issue**: C3  
**File**: `backend/app/tasks/celery_app.py` line 21

**What to investigate**:
1. Read `extraction_tasks.py` — confirm task function names and registered `name=` strings.
2. Confirm no circular import issues would arise from adding `"app.tasks.extraction_tasks"` to the include list.

**What the fix needs to do**:
- Add `"app.tasks.extraction_tasks"` to the `include` list:
  ```python
  include=["app.tasks.crawl_tasks", "app.tasks.batch_tasks", "app.tasks.extraction_tasks"],
  ```
- Restart the Celery worker and verify all extraction tasks appear in `celery inspect registered`.

**Test to verify**: Run `celery -A app.tasks.celery_app inspect registered` — confirm `extraction.run_pipeline` and all stage tasks are listed.

---

#### TASK-C4: Enforce session token `expires_at` in `validate_session`

**Issue**: C4  
**File**: `backend/app/services/auth/auth_service.py` lines 145–167

**What to investigate**:
1. Confirm `UserSession.expires_at` is a nullable `DateTime` column in the ORM model.
2. Check whether `login()` sets `expires_at` when creating sessions — if not, all existing sessions have `expires_at=None`.
3. Decide on the expiry policy: if `expires_at` is `None`, treat as "no expiry" (backward compatible) OR require it to always be set.

**What the fix needs to do**:
- In `validate_session`, after confirming `session is not None`, add an expiry check:
  ```python
  from datetime import datetime, timezone
  if session.expires_at is not None and session.expires_at < datetime.now(timezone.utc):
      return None
  ```
- In `login()`, set `expires_at` to a reasonable TTL (e.g., 30 days) when creating `UserSession`.
- Optionally: add a background cleanup task or GC for expired sessions.

**Test to verify**: Create a session with `expires_at` in the past — `validate_session` must return `None`. Session with `expires_at=None` must still be accepted (backward compat). Session with future `expires_at` must be accepted.

---

### Phase 2 — High Severity Fixes

---

#### TASK-H1: Standardise page export patterns — add named exports for `DraftsPage`, `BuilderPage`, `HeatmapPage`

**Issue**: H1  
**Files**:  
- `frontend/src/pages/DraftsPage.tsx` line 334  
- `frontend/src/pages/BuilderPage.tsx` line 57  
- `frontend/src/pages/HeatmapPage.tsx` (end of file)

**What to investigate**:
1. Confirm all three pages currently use `export default`.
2. Confirm `App.tsx` imports all three as default imports.

**What the fix needs to do**:
- For each of the three files, add a named export alongside the default:
  ```ts
  export { DraftsPage };       // or BuilderPage / HeatmapPage
  export default DraftsPage;
  ```
- This keeps the existing default import in `App.tsx` working while also providing safe named imports for future use.
- Do NOT change `App.tsx` imports.

**Test to verify**: Build passes (`tsc --noEmit`). No import errors. App renders as before.

---

#### TASK-H2: Fix `storage_service.py` — use `settings.DATA_ROOT` as default, not hardcoded path

**Issue**: H2  
**File**: `backend/app/services/storage_service.py` line 32

**What to investigate**:
1. Identify all functions that use `DEFAULT_DATA_ROOT` as a default parameter.
2. Check whether any call sites explicitly pass `data_root` — those are unaffected.
3. Check `extraction_tasks.py` — it calls `get_pdf_path(resource)` without `data_root`, so it relies on the default.

**What the fix needs to do**:
- Change `DEFAULT_DATA_ROOT` to read from settings at module load time:
  ```python
  from app.config import get_settings as _get_settings
  DEFAULT_DATA_ROOT: str = _get_settings().DATA_ROOT
  ```
- Alternatively, use `None` as the sentinel and resolve inside each function:
  ```python
  def get_pdf_path(resource, data_root: str | None = None) -> str:
      if data_root is None:
          data_root = get_settings().DATA_ROOT
      ...
  ```
- The second approach is safer (avoids module-level import order issues with `get_settings`).

**Test to verify**: Set `DATA_ROOT` in `.env` to a custom path. Call `get_pdf_path(resource)` without `data_root`. Confirm the custom path is used. Confirm `/exam-platform-data` is not used unless explicitly passed.

---

#### TASK-H3: Add authentication to `/api/admin/coverage-heatmap`

**Issue**: H3  
**File**: `backend/app/api/admin.py` lines 943–967

**What to investigate**:
1. Confirm the endpoint has no `Depends(get_current_user)` or `Depends(require_role(...))`.
2. Review whether other admin endpoints have auth — confirm pattern to follow.

**What the fix needs to do**:
- Add `current_user: User = Depends(require_role([UserRole.ADMINISTRATOR]))` as a parameter to `bank_coverage_heatmap`.
- Import `require_role` and `UserRole` if not already present.
- If the intent is to allow all authenticated users (not just admins), use `get_current_user` instead.

**Test to verify**: Unauthenticated request to `/api/admin/coverage-heatmap?board=AQA&subject=Economics&level=A_Level` returns 401. Authenticated admin request returns 200.

---

#### TASK-H4: Replace inline role string comparison in `_assert_owner_or_admin` with `rbac` helper

**Issue**: H4  
**File**: `backend/app/api/paper_builder.py` lines 954–962

**What to investigate**:
1. Read `rbac.py` — confirm `_user_satisfies_role(user.role, {UserRole.ADMINISTRATOR.value})` is the canonical check.
2. Confirm the current inline check `current_user.role == UserRole.ADMINISTRATOR.value` produces the same result today.

**What the fix needs to do**:
- Replace the inline comparison with a call to `_user_satisfies_role` from `rbac.py`, or use the cleaner pattern:
  ```python
  from app.services.auth.rbac import _user_satisfies_role
  if _user_satisfies_role(current_user.role, {UserRole.ADMINISTRATOR.value}):
      return
  ```
- Alternatively, inline the same set-based check:
  ```python
  if current_user.role in {UserRole.ADMINISTRATOR.value}:
      return
  ```

**Test to verify**: Admin user can access any paper (not 403). Non-admin, non-owner gets 403. Owner gets 200.

---

#### TASK-H5: Fix `logout` to deactivate the caller's specific session token

**Issue**: H5  
**File**: `backend/app/api/auth.py` lines 174–203

**What to investigate**:
1. Confirm `get_current_user` in `rbac.py` does not expose the raw token — it only returns the `User` object.
2. Identify how to extract the token from the request inside `do_logout`.

**What the fix needs to do**:
- Inject `HTTPAuthorizationCredentials` directly in `do_logout`:
  ```python
  from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
  _bearer = HTTPBearer(auto_error=False)
  
  @router.post("/logout", ...)
  def do_logout(
      credentials: HTTPAuthorizationCredentials = Depends(_bearer),
      current_user: User = Depends(get_current_user),
      db: Session = Depends(get_db),
  ):
      token = credentials.credentials
      session = db.query(UserSession).filter_by(token=token).first()
      if session:
          session.is_active = False
          db.commit()
  ```
- This targets the exact token used in the request.

**Test to verify**: User with two active sessions logs out with one token. Only that session is deactivated. The other session remains valid.

---

#### TASK-H6: Fix `spec_mappings` review count in admin dashboard

**Issue**: H6  
**File**: `backend/app/api/admin.py` lines 1830–1832

**What to investigate**:
1. Identify what constitutes a "spec mapping review" in the data model — likely `Question.spec_point_codes` being empty or a pending `SpecificationPoint` mapping.
2. Check if there is a `SpecificationPoint` model with a `review_status` or similar field.
3. Look at the admin frontend's `SpecMappingReviewQueue` component to understand what it actually fetches.

**What the fix needs to do**:
- Replace the incorrect filter with the appropriate query (depends on investigation above).
- If spec mapping review means "questions where spec mapping is pending but extraction confidence is acceptable", define a distinct filter that doesn't overlap with `question_review_count`.

**Test to verify**: Add a question that has low extraction confidence but valid spec mapping. Add a question with pending spec mapping but high extraction confidence. Confirm each appears in exactly one dashboard count.

---

### Phase 3 — Medium Severity Fixes

---

#### TASK-M1: Verify Celery beat schedule task names match registered `name=` values

**Issue**: M1  
**File**: `backend/app/tasks/celery_app.py` lines 36–57  
**File**: `backend/app/tasks/crawl_tasks.py`

**What to investigate**:
1. Read `crawl_tasks.py` — find the `@celery_app.task(name=...)` decorator on `run_board_crawl`.
2. Compare the registered `name` to the string used in `beat_schedule["task"]`.

**What the fix needs to do**:
- If names match: no action.
- If mismatch: update beat schedule `"task"` strings to match the registered names exactly.

---

#### TASK-M2: Constrain `BatchStatusResponse.status` to an enum on the backend

**Issue**: M2  
**File**: `backend/app/schemas/paper_build.py` line 307

**What to investigate**:
1. Check all places in `batch_generator.py` and `batch_tasks.py` where `status` is set as a string — confirm exact string values used.

**What the fix needs to do**:
- Add a `Literal` or `Enum` type constraint to `BatchStatusResponse.status`:
  ```python
  from typing import Literal
  status: Literal["pending", "running", "complete", "failed"]
  ```
- This aligns with the frontend union type `'pending' | 'running' | 'complete' | 'failed'`.

---

#### TASK-M3: Wire `onAction` in `AppContent` global keyboard shortcut handler

**Issue**: M3  
**File**: `frontend/src/App.tsx` lines 132–135

**What to investigate**:
1. Review `KEYBOARD_SHORTCUTS` in `utils/keyboardShortcuts.ts` — list all shortcuts with `context: "global"`.
2. Determine which, if any, global shortcuts should trigger app-level navigation or actions.

**What the fix needs to do**:
- Replace the empty `onAction: () => {}` with a handler that responds to global shortcut actions.
- At minimum, log a warning in development mode for unhandled global actions so future shortcut additions are not silently ignored.

---

#### TASK-M4: Read `?paper_id` URL query param in `HeatmapPage`

**Issue**: M4  
**File**: `frontend/src/pages/HeatmapPage.tsx`  
**File**: `frontend/src/App.tsx` line 229

**What to investigate**:
1. Confirm `useSearchParams` from `react-router-dom` is not currently used.
2. Confirm the route is `/heatmap` (no path param, only query param).

**What the fix needs to do**:
- Inside `HeatmapPage`, use `useSearchParams`:
  ```tsx
  import { useSearchParams } from "react-router-dom";
  const [searchParams] = useSearchParams();
  const initialPaperIdFromUrl = searchParams.get("paper_id");
  ```
- Initialize `paperId` state from the URL param if available:
  ```tsx
  const [paperId, setPaperId] = useState(initialPaperIdFromUrl ?? (initialPaperId ? String(initialPaperId) : ""));
  ```
- If the builder uses `/builder?paper_id=N` links, confirm link format is consistent.

---

#### TASK-M6: Remove dead `_DuplicateCheckRequest` class from `paper_builder.py`

**Issue**: M6  
**File**: `backend/app/api/paper_builder.py` lines 485–487

**What to do**:
- Delete the dead class `_DuplicateCheckRequest`.
- Confirm no references to it remain.

---

#### TASK-M7: Fix admin dashboard double-counting of review queue metrics

**Issue**: M7 (depends on TASK-H6 findings)  
**File**: `backend/app/api/admin.py` lines 1822–1832

**What to do**:
- After TASK-H6 defines what `spec_mappings` review actually means, ensure the three counts (`resource_review_count`, `question_review_count`, `spec_mapping_review_count`) are mutually exclusive filters on distinct resources.
- Add comments to each query explaining the filter rationale.

---

## Verification Checklist (post-fix)

- [ ] C1: Navigate to `/builder/1` — paper loads from URL
- [ ] C2: PUT paper update returns fresh data, not stale
- [ ] C3: Celery worker lists `extraction.run_pipeline` in registered tasks
- [ ] C4: Expired token returns 401
- [ ] H1: `tsc --noEmit` passes, named imports work for all three pages
- [ ] H2: PDF operations use `DATA_ROOT` from config, not `/exam-platform-data`
- [ ] H3: Unauthenticated request to `/api/admin/coverage-heatmap` returns 401
- [ ] H4: Admin can modify any paper; non-owner gets 403
- [ ] H5: Logout deactivates exactly the calling session token
- [ ] H6: Dashboard spec_mappings count is accurate and non-overlapping
- [ ] M1: Beat schedule fires crawl tasks correctly
- [ ] M2: Backend rejects invalid status strings
- [ ] M4: `/heatmap?paper_id=5` pre-fills paper ID in form
- [ ] M6: `_DuplicateCheckRequest` class deleted
